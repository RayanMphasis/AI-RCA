
import json
import pymysql
import time
import os
import logging
import sys
import re

from datetime import datetime, timedelta, timezone
from pathlib import Path
from dotenv import load_dotenv


# --------------------------------------------------
# PROJECT PATHS AND SETTINGS
# --------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_DIR / "backend"
JSON_FILE = Path(__file__).resolve().parent / "parsed_logs.json"

MAX_NTFY_ATTEMPTS = 3
INGESTION_INTERVAL = 300  # 5 minutes
INCIDENT_LINK_WINDOW_HOURS = 24

sys.path.insert(0, str(BACKEND_DIR))


# --------------------------------------------------
# LOGGING
# --------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger("AI-RCA-LogLoader")


# --------------------------------------------------
# LOAD ENVIRONMENT VARIABLES
# --------------------------------------------------

load_dotenv(BACKEND_DIR / ".env")

from services.ntfy_notification_service import send_ntfy_notification

MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_USER = os.getenv("MYSQL_USER")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "ai_rca_v2")

if not MYSQL_USER or MYSQL_PASSWORD is None:
    raise RuntimeError(
        "MySQL credentials are missing. Check backend/.env"
    )


# --------------------------------------------------
# DATABASE CONNECTION
# --------------------------------------------------

connection = pymysql.connect(
    host=MYSQL_HOST,
    port=MYSQL_PORT,
    user=MYSQL_USER,
    password=MYSQL_PASSWORD,
    database=MYSQL_DATABASE,
    charset="utf8mb4",
    autocommit=False
)

cursor = connection.cursor()


# --------------------------------------------------
# SERVICE EXTRACTION
# --------------------------------------------------

KNOWN_SERVICES = [
    "Notification Service",
    "Database Layer",
    "Payment Service",
    "API Gateway",
    "Login Service",
    "Kafka Consumer"
]


def normalize_service_name(service):
    return (
        str(service or "")
        .strip()
        .lower()
        .replace(" ", "-")
    )


def extract_service_name(log, message):
    """
    Prefer structured service metadata.
    Otherwise extract a known service prefix.
    """

    service = log.get("service_name")

    if not service:
        service_data = log.get("service", {})

        if isinstance(service_data, dict):
            service = service_data.get("name")
        elif isinstance(service_data, str):
            service = service_data

    if service and str(service).strip():
        return str(service).strip()

    cleaned_message = re.sub(
        r"^\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}\s+"
        r"(INFO|WARNING|ERROR|CRITICAL)\s+",
        "",
        message,
        flags=re.IGNORECASE
    )

    internal_patterns = [
        "RCA started",
        "Hugging Face RCA",
        "HTTP Request:",
        "Log Loader",
        "AI-RCA",
        "POST /reports/generate/",
        "POST /incidents/",
        "GET /reports",
        "GET /alerts"
    ]

    if any(
        pattern.lower() in cleaned_message.lower()
        for pattern in internal_patterns
    ):
        return "AI-RCA"

    for service_name in KNOWN_SERVICES:
        if cleaned_message.lower().startswith(
            service_name.lower()
        ):
            return service_name

    return "unknown"


# --------------------------------------------------
# SEVERITY EXTRACTION
# --------------------------------------------------

VALID_SEVERITIES = {
    "INFO",
    "WARNING",
    "ERROR",
    "CRITICAL",
    "DEBUG"
}


def extract_severity(log, message):
    """
    Trust the parsed Logstash level first.
    Fall back to the severity prefix in the message.
    """

    level = log.get("level")

    if level:
        normalized_level = str(level).strip().upper()

        if normalized_level in VALID_SEVERITIES:
            return normalized_level

    match = re.search(
        r"\b(CRITICAL|ERROR|WARNING|INFO|DEBUG)\b",
        message,
        flags=re.IGNORECASE
    )

    if match:
        return match.group(1).upper()

    return "INFO"


# --------------------------------------------------
# TIMESTAMP EXTRACTION
# --------------------------------------------------

def extract_timestamp(log):
    """
    Use original event_time first.
    Use Logstash @timestamp as fallback.
    """

    timestamp_value = (
        log.get("event_time")
        or log.get("@timestamp")
    )

    if not timestamp_value:
        return datetime.now(timezone.utc).replace(
            tzinfo=None
        )

    try:
        timestamp_text = str(timestamp_value).strip()
        timestamp_text = timestamp_text.replace(
            "Z",
            "+00:00"
        )

        parsed_timestamp = datetime.fromisoformat(
            timestamp_text
        )

        if parsed_timestamp.tzinfo:
            parsed_timestamp = parsed_timestamp.astimezone(
                timezone.utc
            ).replace(tzinfo=None)

        return parsed_timestamp

    except (ValueError, TypeError):
        logger.warning(
            "Invalid log timestamp '%s'. Using current UTC time.",
            timestamp_value
        )

        return datetime.now(timezone.utc).replace(
            tzinfo=None
        )


# --------------------------------------------------
# METRIC EXTRACTION
# --------------------------------------------------

def extract_number(value):
    if value is None:
        return None

    try:
        return float(value)
    except (ValueError, TypeError):
        return None


# --------------------------------------------------
# AUTOMATIC INCIDENT LINKING
# --------------------------------------------------

def find_matching_active_incident(
    service_name,
    event_timestamp
):
    """
    Find the latest active incident for the same service.

    A log is linked only when:
    - The service matches.
    - The incident was created before the log.
    - The log is within 24 hours of incident creation.
    - The incident is not closed or resolved.
    """

    normalized_service = normalize_service_name(
        service_name
    )

    if not normalized_service:
        return None

    if normalized_service == "unknown":
        return None

    cursor.execute(
        """
        SELECT id
        FROM incidents
        WHERE REPLACE(
            LOWER(TRIM(service_name)),
            ' ',
            '-'
        ) = %s

        AND created_at <= %s

        AND created_at >= DATE_SUB(
            %s,
            INTERVAL %s HOUR
        )

        AND UPPER(
            COALESCE(status, 'OPEN')
        ) NOT IN (
            'CLOSED',
            'RESOLVED',
            'CANCELLED'
        )

        ORDER BY created_at DESC, id DESC
        LIMIT 1
        """,
        (
            normalized_service,
            event_timestamp,
            event_timestamp,
            INCIDENT_LINK_WINDOW_HOURS
        )
    )

    result = cursor.fetchone()

    if result:
        incident_id = result[0]

        logger.info(
            "Matching active incident found: %s | Service: %s",
            incident_id,
            service_name
        )

        return incident_id

    return None


# --------------------------------------------------
# RETRY FAILED NTFY NOTIFICATIONS
# --------------------------------------------------

def retry_failed_notifications():

    try:
        cursor.execute(
            """
            SELECT
                id,
                service_name,
                severity,
                COALESCE(ntfy_attempts, 0)
            FROM alerts
            WHERE ntfy_status = 'FAILED'
              AND COALESCE(ntfy_attempts, 0) < %s
            """,
            (MAX_NTFY_ATTEMPTS,)
        )

        failed_alerts = cursor.fetchall()

        for alert in failed_alerts:

            alert_id, service_name, severity, attempts = alert
            new_attempt = attempts + 1

            cursor.execute(
                """
                UPDATE alerts
                SET ntfy_attempts = %s
                WHERE id = %s
                """,
                (new_attempt, alert_id)
            )

            connection.commit()

            logger.info(
                "Retrying notification for alert ID %s. Attempt %s",
                alert_id,
                new_attempt
            )

            sent = send_ntfy_notification(
                title=f"AI-RCA {severity} Alert - Retry",
                message=(
                    "Retry notification from AI-RCA.\n"
                    f"Alert ID: {alert_id}\n"
                    f"Service: {service_name}\n"
                    f"Severity: {severity}\n"
                    "Please check the AI-RCA dashboard."
                ),
                priority="high"
            )

            if sent:
                cursor.execute(
                    """
                    UPDATE alerts
                    SET ntfy_status = 'SENT',
                        ntfy_error = NULL
                    WHERE id = %s
                    """,
                    (alert_id,)
                )

                logger.info(
                    "Retry successful for alert ID %s",
                    alert_id
                )

            else:
                cursor.execute(
                    """
                    UPDATE alerts
                    SET ntfy_status = 'FAILED',
                        ntfy_error = %s
                    WHERE id = %s
                    """,
                    ("ntfy retry attempt failed.", alert_id)
                )

                logger.warning(
                    "Retry attempt %s failed for alert ID %s",
                    new_attempt,
                    alert_id
                )

            connection.commit()

    except Exception:
        connection.rollback()
        logger.exception("Failed to process ntfy retries")


# --------------------------------------------------
# PROCESS ONE LOG
# --------------------------------------------------

def process_log(log):

    event = log.get("event") or {}

    message = (
        log.get("log_message")
        or event.get("original")
        or log.get("message")
        or ""
    )

    message = str(message).strip()

    if not message:
        return False

    service_name = extract_service_name(log, message)
    severity = extract_severity(log, message)
    event_timestamp = extract_timestamp(log)

    status_code = log.get("status_code")
    latency = extract_number(log.get("latency_ms"))
    cpu_usage = extract_number(log.get("cpu_usage"))
    memory_usage = extract_number(log.get("memory_usage"))

    if status_code is not None:
        try:
            status_code = int(status_code)
        except (ValueError, TypeError):
            status_code = None

    # ----------------------------------------------
    # CHECK DUPLICATE LOGS
    # ----------------------------------------------

    cursor.execute(
        """
        SELECT id
        FROM logs
        WHERE message = %s
          AND service_name = %s
          AND timestamp = %s
        LIMIT 1
        """,
        (
            message,
            service_name,
            event_timestamp
        )
    )

    if cursor.fetchone():
        logger.debug(
            "Duplicate log skipped: %s",
            message[:100]
        )

        return False

    # ----------------------------------------------
    # FIND MATCHING ACTIVE INCIDENT
    # ----------------------------------------------

    incident_id = find_matching_active_incident(
        service_name,
        event_timestamp
    )

    # ----------------------------------------------
    # INSERT LOG INTO MYSQL
    # ----------------------------------------------

    cursor.execute(
        """
        INSERT INTO logs
        (
            incident_id,
            timestamp,
            service_name,
            severity,
            status_code,
            latency_ms,
            cpu_usage,
            memory_usage,
            message
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            incident_id,
            event_timestamp,
            service_name,
            severity,
            status_code,
            latency,
            cpu_usage,
            memory_usage,
            message
        )
    )

    log_id = cursor.lastrowid

    connection.commit()

    logger.info(
        "Inserted log ID %s | Service: %s | Severity: %s | Incident: %s",
        log_id,
        service_name,
        severity,
        incident_id if incident_id else "Not linked"
    )

    # ----------------------------------------------
    # AUTOMATIC ALERT CREATION
    # ----------------------------------------------

    if severity not in ("ERROR", "CRITICAL"):
        return True

    try:
        cursor.execute(
            """
            INSERT INTO alerts
            (
                log_id,
                service_name,
                severity,
                message,
                status,
                email_status,
                teams_status,
                ntfy_status,
                ntfy_attempts,
                created_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
            """,
            (
                log_id,
                service_name,
                severity,
                message,
                "NEW",
                "PENDING",
                "PENDING",
                "PENDING",
                0
            )
        )

        alert_id = cursor.lastrowid
        connection.commit()

        logger.info(
            "Alert created | Alert ID: %s",
            alert_id
        )

        # ------------------------------------------
        # SEND FIRST NTFY NOTIFICATION
        # ------------------------------------------

        cursor.execute(
            """
            UPDATE alerts
            SET ntfy_attempts = 1
            WHERE id = %s
            """,
            (alert_id,)
        )

        connection.commit()

        sent = send_ntfy_notification(
            title=f"AI-RCA {severity} Alert",
            message=(
                "A new application alert has been detected.\n"
                f"Service: {service_name}\n"
                f"Severity: {severity}\n"
                f"Alert ID: {alert_id}\n"
                f"Log ID: {log_id}\n"
                f"Incident ID: {incident_id or 'Not linked'}\n"
                f"Message: {message}\n"
                "Please check the AI-RCA dashboard."
            ),
            priority="high"
        )

        if sent:
            cursor.execute(
                """
                UPDATE alerts
                SET ntfy_status = 'SENT',
                    ntfy_error = NULL
                WHERE id = %s
                """,
                (alert_id,)
            )

            connection.commit()

            logger.info(
                "NTFY notification sent | Alert ID: %s",
                alert_id
            )

        else:
            cursor.execute(
                """
                UPDATE alerts
                SET ntfy_status = 'FAILED',
                    ntfy_error = %s
                WHERE id = %s
                """,
                ("Initial ntfy notification failed.", alert_id)
            )

            connection.commit()

            logger.error(
                "NTFY notification failed | Alert ID: %s",
                alert_id
            )

    except Exception:
        connection.rollback()

        logger.exception(
            "Alert processing failed for log ID %s",
            log_id
        )

    return True


# --------------------------------------------------
# READ AND PROCESS JSON LINES
# --------------------------------------------------

def ingest_logs():

    if not JSON_FILE.exists():
        logger.error(
            "Parsed logs file not found: %s",
            JSON_FILE
        )
        return

    inserted_count = 0
    skipped_count = 0
    failed_count = 0

    with open(
        JSON_FILE,
        "r",
        encoding="utf-8"
    ) as file:

        for line_number, line in enumerate(
            file,
            start=1
        ):

            if not line.strip():
                continue

            try:
                log = json.loads(line)

                if not isinstance(log, dict):
                    logger.warning(
                        "Skipping non-object JSON at line %s",
                        line_number
                    )
                    skipped_count += 1
                    continue

                inserted = process_log(log)

                if inserted:
                    inserted_count += 1
                else:
                    skipped_count += 1

            except json.JSONDecodeError as error:
                logger.error(
                    "Invalid JSON at line %s: %s",
                    line_number,
                    error
                )
                failed_count += 1

            except Exception:
                connection.rollback()

                logger.exception(
                    "Failed processing JSON line %s",
                    line_number
                )

                failed_count += 1

    logger.info(
        "Ingestion cycle completed | Inserted: %s | Skipped: %s | Failed: %s",
        inserted_count,
        skipped_count,
        failed_count
    )


# --------------------------------------------------
# MAIN LOOP - EVERY FIVE MINUTES
# --------------------------------------------------

def main():

    print("AI-RCA Log Loader Started...")
    print("Monitoring:", JSON_FILE)
    print("Checking for new logs every 5 minutes...")

    try:
        while True:

            try:
                logger.info("Starting log ingestion cycle")

                ingest_logs()
                retry_failed_notifications()

            except Exception:
                connection.rollback()

                logger.exception(
                    "Log loader cycle failed"
                )

            print("Next ingestion check in 5 minutes...")

            time.sleep(INGESTION_INTERVAL)

    except KeyboardInterrupt:
        print("\nLog Loader Stopped.")

    finally:
        cursor.close()
        connection.close()

        print("Database connection closed.")


if __name__ == "__main__":
    main()
