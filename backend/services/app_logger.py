"""Structured application logger shared by the AI-RCA backend."""

import logging
import re
from pathlib import Path
from datetime import datetime


# --------------------------------------------------
# LOG FILE CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOG_FILE = PROJECT_ROOT / "application.log"

LOG_FILE.parent.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# CUSTOM LOG FORMATTER
# --------------------------------------------------

class MillisecondFormatter(logging.Formatter):
    """Format timestamps with milliseconds for Logstash."""

    def formatTime(self, record, datefmt=None):
        timestamp = datetime.fromtimestamp(record.created)

        return (
            timestamp.strftime("%Y-%m-%d %H:%M:%S,")
            + f"{int(record.msecs):03d}"
        )


# --------------------------------------------------
# DEFAULT LOG CONTEXT
# --------------------------------------------------

class ContextDefaultsFilter(logging.Filter):
    """Ensure every log record contains required context fields."""

    def filter(self, record):

        if not hasattr(record, "service_name"):
            record.service_name = "AI-RCA Backend"

        if not hasattr(record, "event_type"):
            record.event_type = "application"

        if not hasattr(record, "event_name"):
            record.event_name = "GENERAL_EVENT"

        return True


# --------------------------------------------------
# LOGGER SETUP
# --------------------------------------------------

def _configure_logger():

    log = logging.getLogger("AI-RCA")

    log.setLevel(logging.INFO)
    log.propagate = False

    # Prevent duplicate file handlers during reloads.
    existing_handler = any(
        getattr(handler, "_ai_rca_file_handler", False)
        for handler in log.handlers
    )

    if not existing_handler:

        handler = logging.FileHandler(
            LOG_FILE,
            encoding="utf-8"
        )

        handler._ai_rca_file_handler = True
        handler.setLevel(logging.INFO)

        handler.addFilter(ContextDefaultsFilter())

        formatter = MillisecondFormatter(
            "%(asctime)s - %(levelname)s - "
            "[service=%(service_name)s] "
            "[type=%(event_type)s] "
            "[event=%(event_name)s] - %(message)s"
        )

        handler.setFormatter(formatter)

        log.addHandler(handler)

    return log


logger = _configure_logger()


# --------------------------------------------------
# APPLICATION EVENT LOGGER
# --------------------------------------------------

def log_event(
    level,
    event_name,
    message,
    *,
    service_name="AI-RCA Backend",
    event_type="application",
    **details
):
    """Write application events with searchable metadata."""

    severity = str(level).upper()

    log_method = getattr(logger, severity.lower(), None)

    if not callable(log_method):
        log_method = logger.info

    suffix = " | ".join(
        f"{key}={value}"
        for key, value in details.items()
        if value is not None
    )

    full_message = str(message)

    if suffix:
        full_message = f"{full_message} | {suffix}"

    log_method(
        full_message,
        extra={
            "service_name": service_name,
            "event_type": event_type,
            "event_name": str(event_name).upper()
        }
    )


# --------------------------------------------------
# API REQUEST LOGGER
# --------------------------------------------------

def log_api_activity(method, path, status_code, duration_ms):
    """Record detailed, human-readable HTTP API activity."""

    method = str(method).upper()
    path = str(path)
    status_code = int(status_code)

    endpoint_messages = {

        "/": "The application home page was accessed.",

        "/status": (
            "The application health and service status were checked."
        ),

        "/analyze": (
            "A request was made to analyze application logs "
            "and retrieve analysis results."
        ),

        "/incidents": {
            "GET": "The application retrieved all recorded incidents.",
            "POST": "A new incident creation request was received."
        },

        "/incidents/history": (
            "The application retrieved historical incident records."
        ),

        "/summary": (
            "The application retrieved incident summary statistics."
        ),

        "/severity": (
            "The application retrieved incident severity statistics."
        ),

        "/logs": {
            "GET": "The application retrieved stored application logs.",
            "POST": (
                "A new application log was submitted "
                "for processing and storage."
            )
        },

        "/log-summary": (
            "The application retrieved the overall application log summary."
        ),

        "/alerts/database": (
            "The application retrieved alert records from the database."
        ),

        "/recommendations": {
            "GET": "The application retrieved root cause recommendations.",
            "POST": "A new recommendation was submitted for storage."
        },

        "/reports": {
            "GET": "The application retrieved previously generated RCA reports.",
            "POST": "A new RCA report was submitted for storage."
        },

        "/dashboard": (
            "The dashboard retrieved application statistics, incidents, "
            "logs, reports and recommendations."
        ),

        "/analytics/log-frequency": (
            "The application calculated log frequency statistics "
            "for dashboard analytics."
        ),

        "/logs/latest-error": (
            "The application retrieved the latest error log "
            "and requested its root cause analysis."
        ),

        "/anomalies/detect": (
            "The anomaly detection service was requested to identify "
            "unusual patterns in application logs."
        )
    }

    # Identify the endpoint and prepare its description.
    message = endpoint_messages.get(path)

    # Handle endpoints containing dynamic IDs.
    if message is None:

        if re.fullmatch(r"/incidents/\d+/logs", path):

            message = (
                "The application retrieved logs associated "
                "with a specific incident."
            )

        elif re.fullmatch(r"/incidents/\d+/analyze", path):

            message = (
                "Root cause analysis was requested "
                "for a specific incident."
            )

        elif re.fullmatch(r"/alerts/\d+/acknowledge", path):

            message = (
                "A request was received to acknowledge an alert."
            )

        elif re.fullmatch(r"/alerts/\d+/resolve", path):

            message = (
                "A request was received to resolve an alert."
            )

        elif re.fullmatch(r"/reports/generate/\d+", path):

            message = (
                "The application generated an RCA report "
                "for a specific log."
            )

        else:

            message = (
                f"The application received a {method} "
                f"request for the {path} endpoint."
            )

    # Select the correct description for the HTTP method.
    if isinstance(message, dict):

        message = message.get(
            method,
            (
                f"The application processed a {method} "
                f"request for the {path} endpoint."
            )
        )

    # Describe the result using the HTTP status code.
    if status_code >= 500:

        level = "ERROR"

        message += (
            f" The request failed because the server "
            f"returned HTTP {status_code}."
        )

    elif status_code >= 400:

        level = "WARNING"

        message += (
            f" The request was unsuccessful. "
            f"HTTP status: {status_code}."
        )

    else:

        level = "INFO"

        message += (
            f" The request completed successfully "
            f"with HTTP status {status_code}."
        )

    # Write the structured API activity log.
    log_event(
        level,
        "HTTP_REQUEST",
        message,
        service_name="AI-RCA Backend",
        event_type="api_activity",
        method=method,
        path=path,
        status_code=status_code,
        latency_ms=round(float(duration_ms), 2)
    )