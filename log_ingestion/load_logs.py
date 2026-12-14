import json
import pymysql
import time
import os
import logging
import sys
import re

from datetime import datetime, date
from pathlib import Path
from dotenv import load_dotenv


# ==================================================
# CONFIGURATION
# ==================================================

PROJECT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_DIR / "backend"

JSON_FILE = Path(__file__).resolve().parent / "parsed_logs.json"
CHECKPOINT_FILE = Path(__file__).resolve().parent / "load_logs_checkpoint.json"

INGESTION_INTERVAL = 300
INCIDENT_LINK_WINDOW_HOURS = 24

MAX_NTFY_ATTEMPTS = 3
MAX_NTFY_PER_CYCLE = 3
NTFY_DELAY_SECONDS = 3

sys.path.insert(0, str(BACKEND_DIR))


# ==================================================
# LOGGING
# ==================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger("AI-RCA-LogLoader")


# ==================================================
# ENVIRONMENT
# ==================================================

load_dotenv(BACKEND_DIR / ".env")

from services.ntfy_notification_service import send_ntfy_notification


MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_USER = os.getenv("MYSQL_USER")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "ai_rca_v2")

if not MYSQL_USER or MYSQL_PASSWORD is None:
    raise RuntimeError(
        "MySQL credentials missing in backend/.env"
    )


# ==================================================
# DATABASE
# ==================================================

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


# ==================================================
# SERVICES AND SEVERITIES
# ==================================================

KNOWN_SERVICES = [
    "Notification Service",
    "Database Layer",
    "Payment Service",
    "API Gateway",
    "Login Service",
    "Kafka Consumer"
]

VALID_SEVERITIES = {
    "INFO",
    "WARNING",
    "ERROR",
    "CRITICAL",
    "DEBUG"
}


def normalize_service_name(service):

    return (
        str(service or "")
        .strip()
        .lower()
        .replace(" ", "-")
    )


def extract_service_name(log, message):

    """Prefer explicit structured service metadata."""

    invalid_service_names = {
        "ai-rca",
        "unknown",
        "unclassified service",
        "unclassified-service",
        "none",
        "null"
    }

    service = log.get("service_name")

    if service and str(service).strip().lower() not in invalid_service_names:
        return str(service).strip()

    service_data = log.get("service", {})

    if isinstance(service_data, dict):
        service = service_data.get("name")

    elif isinstance(service_data, str):
        service = service_data

    else:
        service = None

    if service and str(service).strip().lower() not in invalid_service_names:
        return str(service).strip()

    message_text = str(message or "").strip()

    for name in KNOWN_SERVICES:

        if message_text.lower().startswith(name.lower()):
            return name

    log_data = log.get("log", {})

    file_data = (
        log_data.get("file", {})
        if isinstance(log_data, dict)
        else {}
    )

    source_path = (
        str(file_data.get("path", "")).replace("\\", "/").lower()
        if isinstance(file_data, dict)
        else ""
    )

    if "/backend/" in source_path and source_path.endswith("application.log"):
        return "AI-RCA Backend"

    backend_patterns = (
        "uvicorn",
        "fastapi",
        "http request:",
        "logs api called",
        "home api called",
        "anomaly detection",
        "root cause analysis"
    )

    if any(item in message_text.lower() for item in backend_patterns):
        return "AI-RCA Backend"

    return "Unclassified Service"


def extract_severity(log, message):

    level = str(
        log.get("level") or ""
    ).strip().upper()

    if level == "WARN":
        return "WARNING"

    if level in VALID_SEVERITIES:
        return level

    match = re.search(
        r"\b(CRITICAL|ERROR|WARNING|WARN|INFO|DEBUG)\b",
        message,
        re.IGNORECASE
    )

    if match:

        severity = match.group(1).upper()

        if severity == "WARN":
            return "WARNING"

        return severity

    return "INFO"


# ==================================================
# TRACEBACK FILTER
# ==================================================

TRACEBACK_PATTERNS = [
    r'^Traceback \(most recent call last\):$',
    r'^File\s+["\'].*["\'],\s+line\s+\d+',
    r'^During handling of the above exception',
    r'^The above exception was the direct cause',
    r'^[\^~]+$',
    r'^\.\.\.<\d+ lines>\.\.\.$',
    r'^pretrained_model_name_or_path,?$',
    r'^subfolder=subfolder,?$',
    r'^return fn\(\*args,\s*\*\*kwargs\)',
    r'^return next\(',
    r'^metadata = get_hf_file_metadata\(',
    r'^response = http_backoff\(',
    r'^retry_on_errors=retry_on_errors,?$',
    r'^method="HEAD",',
    r'^stream = stream\.start_tls\(',
    r'^sock = ssl_context\.wrap_socket\(',
    r'^path_or_repo_id,?$',
    r'^destination$',
    r'^tree_cache_folder=',
    r'^url=url,?$',
    r'^\*\*no_retry_kwargs,?$',
    r'^request,?$',
    r'^return\s+\w+\(',
    r'^File\s+["\'].*site-packages',
    r'^File\s+["\'].*Python\d+',
]


def is_unwanted_traceback(log, message):

    """Reject isolated Python traceback fragments."""

    message = str(message or "").strip()

    if not message:
        return True

    # Preserve complete multiline exceptions.
    if "\n" in message:
        return False

    for pattern in TRACEBACK_PATTERNS:

        if re.search(
            pattern,
            message,
            re.IGNORECASE
        ):
            return True

    return False


# ==================================================
# TIMESTAMP
# ==================================================

def extract_timestamp(log):

    value = (
        log.get("event_time")
        or log.get("@timestamp")
    )

    if not value:

        logger.warning(
            "Missing event timestamp. Using current time."
        )

        return datetime.now().replace(microsecond=0)

    try:

        parsed = datetime.fromisoformat(
            str(value).strip().replace("Z", "+00:00")
        )

        if parsed.tzinfo is None:
            return parsed

        return (
            parsed.astimezone()
            .replace(tzinfo=None)
        )

    except (ValueError, TypeError):

        logger.exception(
            "Invalid event timestamp: %s",
            value
        )

        return datetime.now().replace(microsecond=0)


def extract_number(value):

    if value is None:
        return None

    try:
        return float(value)

    except (ValueError, TypeError):
        return None


# ==================================================
# INCIDENT LINKING
# ==================================================

def find_matching_active_incident(
    service_name,
    event_timestamp
):

    normalized = normalize_service_name(service_name)

    if not normalized or normalized in {
        "unknown",
        "unclassified-service"
    }:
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
            %s, INTERVAL %s HOUR
        )
        AND UPPER(COALESCE(status, 'OPEN'))
        NOT IN ('CLOSED', 'RESOLVED', 'CANCELLED')
        ORDER BY created_at DESC, id DESC
        LIMIT 1
        """,
        (
            normalized,
            event_timestamp,
            event_timestamp,
            INCIDENT_LINK_WINDOW_HOURS
        )
    )

    result = cursor.fetchone()

    return result[0] if result else None


# ==================================================
# NTFY NOTIFICATIONS
# ==================================================

def send_alert_notification(
    alert_id,
    log_id,
    service,
    severity,
    incident_id,
    message
):

    sent = send_ntfy_notification(
        title=f"AI-RCA {severity} Alert",
        message=(
            "A new application alert has been detected.\n"
            f"Service: {service}\n"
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
            (
                "NTFY notification failed.",
                alert_id
            )
        )

        logger.warning(
            "NTFY notification failed | Alert ID: %s",
            alert_id
        )

    connection.commit()

    return sent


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
            ORDER BY id ASC
            LIMIT %s
            """,
            (
                MAX_NTFY_ATTEMPTS,
                MAX_NTFY_PER_CYCLE
            )
        )

        alerts = cursor.fetchall()

        for (
            alert_id,
            service,
            severity,
            attempts
        ) in alerts:

            cursor.execute(
                """
                UPDATE alerts
                SET ntfy_attempts = %s
                WHERE id = %s
                """,
                (
                    attempts + 1,
                    alert_id
                )
            )

            connection.commit()

            time.sleep(NTFY_DELAY_SECONDS)

            sent = send_ntfy_notification(
                title=f"AI-RCA {severity} Alert - Retry",
                message=(
                    f"Alert ID: {alert_id}\n"
                    f"Service: {service}\n"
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

            else:

                cursor.execute(
                    """
                    UPDATE alerts
                    SET ntfy_status = 'FAILED',
                        ntfy_error = %s
                    WHERE id = %s
                    """,
                    (
                        "NTFY retry failed.",
                        alert_id
                    )
                )

            connection.commit()

    except Exception:

        connection.rollback()

        logger.exception(
            "NTFY retry processing failed"
        )


# ==================================================
# CREATE ALERT
# ==================================================

def create_alert(
    log_id,
    service,
    severity,
    message,
    incident_id,
    send_notification=True
):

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
        VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, NOW()
        )
        """,
        (
            log_id,
            service,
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

    if not send_notification:

        logger.info(
            "Historical alert imported without NTFY | Alert ID: %s",
            alert_id
        )

        return alert_id

    cursor.execute(
        """
        UPDATE alerts
        SET ntfy_attempts = 1
        WHERE id = %s
        """,
        (alert_id,)
    )

    connection.commit()

    send_alert_notification(
        alert_id,
        log_id,
        service,
        severity,
        incident_id,
        message
    )

    return alert_id


# ==================================================
# CLEAN LOG MESSAGE
# ==================================================

def clean_log_message(log, message):

    """Return a concise, readable application log message."""

    text = (
        str(message or "")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .strip()
    )

    if not text:
        return ""

    text = re.sub(
        r"^\d{4}-\d{2}-\d{2}[ ,]\d{2}:\d{2}:\d{2}(?:,\d{3})?"
        r"\s+(?:-\s*)?(?:TRACE|DEBUG|INFO|WARNING|WARN|ERROR|CRITICAL)"
        r"\s*(?:-\s*)?",
        "",
        text,
        flags=re.IGNORECASE
    ).strip()

    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    if not lines:
        return ""

    first_line = lines[0]

    first_is_traceback = (
        first_line.startswith("Traceback (most recent call last):")
        or first_line.startswith("During handling of the above exception")
        or first_line.startswith("The above exception was the direct cause")
        or re.match(r'^File\s+["\']', first_line) is not None
    )

    if len(lines) > 1 and not first_is_traceback:

        text = first_line

    elif first_is_traceback:

        exception_line = next(
            (
                line for line in reversed(lines)
                if re.match(
                    r"^[A-Za-z_][\w.]*"
                    r"(?:Error|Exception):",
                    line
                )
            ),
            None
        )

        text = exception_line or first_line

    else:

        text = first_line

    lower_text = text.lower()

    if (
        "can't load the configuration of" in lower_text
        and "qwen/qwen2.5-1.5b-instruct" in lower_text
    ):

        return (
            "AI model configuration could not be loaded for Qwen. "
            "The system used the fallback RCA playbook."
        )

    if "recursionerror: maximum recursion depth exceeded" in lower_text:

        return (
            "Model generation encountered a recursion-depth error. "
            "The system used the fallback RCA playbook."
        )

    return text


# ==================================================
# PROCESS ONE LOG
# ==================================================

def process_log(
    log,
    send_notification=True
):

    event = log.get("event") or {}

    if not isinstance(event, dict):
        event = {}

    message = (
        log.get("log_message")
        or log.get("message")
        or event.get("original")
        or ""
    )

    message = clean_log_message(log, message)

    event_type = str(
        log.get("event_type", "")
    ).strip().lower()

    if event_type == "api_activity" and message:
        if not message.startswith("API activity:"):
            message = f"API activity: {message}"

    elif event_type == "application" and message:
        if not message.startswith("Application event:"):
            message = f"Application event: {message}"

    if not message:
        return False

    if is_unwanted_traceback(log, message):

        logger.debug(
            "Skipping isolated traceback fragment."
        )

        return False

    service = extract_service_name(
        log,
        message
    )

    severity = extract_severity(
        log,
        message
    )

    event_timestamp = extract_timestamp(log)

    # Check for duplicates before insertion.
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
            service,
            event_timestamp
        )
    )

    if cursor.fetchone():
        return False

    incident_id = find_matching_active_incident(
        service,
        event_timestamp
    )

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
        VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s
        )
        """,
        (
            incident_id,
            event_timestamp,
            service,
            severity,
            log.get("status_code"),
            extract_number(log.get("latency_ms")),
            extract_number(log.get("cpu_usage")),
            extract_number(log.get("memory_usage")),
            message
        )
    )

    log_id = cursor.lastrowid

    connection.commit()

    logger.info(
        "Log inserted | ID: %s | Service: %s | Severity: %s",
        log_id,
        service,
        severity
    )

    if severity in ("ERROR", "CRITICAL"):

        create_alert(
            log_id,
            service,
            severity,
            message,
            incident_id,
            send_notification
        )

    return True


# ==================================================
# READ JSON RECORDS SAFELY
# ==================================================

def read_json_records():

    if not JSON_FILE.exists():

        logger.error(
            "Parsed logs file not found: %s",
            JSON_FILE
        )

        return []

    try:

        text = JSON_FILE.read_text(
            encoding="utf-8"
        )

    except OSError:

        logger.exception(
            "Unable to read parsed logs file."
        )

        return []

    decoder = json.JSONDecoder()

    records = []
    position = 0

    while position < len(text):

        while (
            position < len(text)
            and text[position].isspace()
        ):
            position += 1

        if position >= len(text):
            break

        try:

            record, end_position = decoder.raw_decode(
                text,
                position
            )

            if isinstance(record, dict):
                records.append(record)

            position = end_position

        except json.JSONDecodeError:

            logger.warning(
                "Incomplete JSON record near character %s.",
                position
            )

            break

    return records


# ==================================================
# CHECKPOINT
# ==================================================

def load_checkpoint():

    if not CHECKPOINT_FILE.exists():
        return None

    try:

        return json.loads(
            CHECKPOINT_FILE.read_text(
                encoding="utf-8"
            )
        )

    except (json.JSONDecodeError, OSError):

        logger.exception(
            "Could not read ingestion checkpoint."
        )

        return None


def save_checkpoint(
    record_count,
    file_size
):

    state = {
        "processed_records": record_count,
        "file_size": file_size,
        "updated_at": datetime.now().isoformat()
    }

    temporary_file = CHECKPOINT_FILE.with_suffix(".tmp")

    temporary_file.write_text(
        json.dumps(state, indent=4),
        encoding="utf-8"
    )

    temporary_file.replace(CHECKPOINT_FILE)


# ==================================================
# INGESTION
# ==================================================

def ingest_logs():

    if not JSON_FILE.exists():

        logger.error(
            "Parsed logs file not found."
        )

        return

    records = read_json_records()

    file_size = JSON_FILE.stat().st_size

    checkpoint = load_checkpoint()

    if checkpoint is None:

        start_index = 0
        initial_import = True

        logger.info(
            "First ingestion run detected."
        )

    else:

        start_index = int(
            checkpoint.get("processed_records", 0)
        )

        previous_size = int(
            checkpoint.get("file_size", 0)
        )

        initial_import = False

        if (
            start_index > len(records)
            or file_size < previous_size
        ):

            logger.warning(
                "Parsed logs file reset or replaced. Rebuilding checkpoint."
            )

            start_index = 0
            initial_import = True

    inserted = 0
    skipped = 0
    failed = 0

    today = date.today()

    logger.info(
        "Ingestion started | Total records: %s | Starting index: %s",
        len(records),
        start_index
    )

    for index in range(start_index, len(records)):

        log = records[index]

        try:

            if initial_import:

                event_timestamp = extract_timestamp(log)

                if event_timestamp.date() < today:

                    skipped += 1

                    save_checkpoint(
                        index + 1,
                        file_size
                    )

                    continue

                should_notify = False

            else:

                should_notify = True

            if process_log(
                log,
                send_notification=should_notify
            ):

                inserted += 1

            else:

                skipped += 1

            save_checkpoint(
                index + 1,
                file_size
            )

        except Exception:

            connection.rollback()

            failed += 1

            logger.exception(
                "Failed processing record index %s",
                index
            )

            # Retry the failed record during the next cycle.
            break

    logger.info(
        "Ingestion completed | Inserted: %s | Skipped: %s | Failed: %s",
        inserted,
        skipped,
        failed
    )


# ==================================================
# MAIN
# ==================================================

def main():

    print("=" * 55)
    print("AI-RCA LOG LOADER STARTED")
    print("=" * 55)

    print("JSON file:", JSON_FILE)
    print("Checkpoint:", CHECKPOINT_FILE)
    print("Interval:", INGESTION_INTERVAL, "seconds")

    print("=" * 55)

    try:

        while True:

            try:

                logger.info(
                    "Starting ingestion cycle."
                )

                ingest_logs()

                retry_failed_notifications()

            except Exception:

                connection.rollback()

                logger.exception(
                    "Ingestion cycle failed."
                )

            print("Next check in 5 minutes...")

            time.sleep(INGESTION_INTERVAL)

    except KeyboardInterrupt:

        print("\nLog Loader Stopped.")

    finally:

        cursor.close()
        connection.close()

        print("Database connection closed.")


if __name__ == "__main__":
    main()