
import logging

logger = logging.getLogger(__name__)


def detect_anomaly(log_content):
    """
    Detect anomalies from application logs.

    Supports:
    - A list of log dictionaries
    - A single log dictionary
    - A string containing log messages

    Existing rule: 3 or more ERROR logs indicate an anomaly.
    """

    if not log_content:
        return False

    try:
        error_count = 0
        critical_count = 0

        if isinstance(log_content, str):
            error_count = log_content.upper().count("ERROR")
            critical_count = log_content.upper().count("CRITICAL")

        else:
            if isinstance(log_content, dict):
                logs = [log_content]
            else:
                logs = log_content

            for log in logs:
                if isinstance(log, dict):
                    severity = str(
                        log.get("severity")
                        or log.get("level")
                        or "INFO"
                    ).strip().upper()

                else:
                    severity = str(
                        getattr(log, "severity", "INFO")
                    ).strip().upper()

                if severity == "ERROR":
                    error_count += 1

                elif severity == "CRITICAL":
                    critical_count += 1

        anomaly_detected = (
            error_count >= 3
            or critical_count >= 1
        )

        logger.info(
            "Anomaly detection completed. Errors: %s, Critical: %s, Anomaly: %s",
            error_count,
            critical_count,
            anomaly_detected
        )

        return anomaly_detected

    except Exception:
        logger.exception("Anomaly detection failed.")
        return False
