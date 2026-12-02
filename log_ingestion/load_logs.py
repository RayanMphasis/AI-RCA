
import json
import pymysql
import time
import random
import os
import logging
import sys

from pathlib import Path
from dotenv import load_dotenv


# --------------------------------------------------
# PROJECT PATHS
# --------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_DIR / "backend"

JSON_FILE = Path(__file__).resolve().parent / "parsed_logs.json"

MAX_NTFY_ATTEMPTS = 3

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
        "MySQL credentials are missing. "
        "Please check backend/.env"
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

            # Update attempt count before sending.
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
                    (
                        "ntfy retry attempt failed.",
                        alert_id
                    )
                )

                logger.warning(
                    "Retry attempt %s failed for alert ID %s",
                    new_attempt,
                    alert_id
                )

            connection.commit()

    except Exception:

        connection.rollback()

        logger.exception(
            "Failed to process ntfy retries"
        )


# --------------------------------------------------
# START LOG LOADER
# --------------------------------------------------

print("AI-RCA Log Loader Started...")
print("Monitoring:", JSON_FILE)
print("Checking for new logs every 5 minutes...")


# --------------------------------------------------
# LOG INGESTION AND ALERT CREATION
# --------------------------------------------------

try:

    while True:

        try:

            if not JSON_FILE.exists():

                print("Parsed logs file not found:", JSON_FILE)

            else:

                with open(
                    JSON_FILE,
                    "r",
                    encoding="utf-8"
                ) as file:

                    for line in file:

                        if not line.strip():
                            continue

                        try:

                            log = json.loads(line)

                        except json.JSONDecodeError as error:

                            logger.error(
                                "Invalid JSON log: %s",
                                error
                            )

                            continue

                        event = log.get("event", {})

                        message = (
                            event.get("original", "")
                            .strip()
                        )

                        if not message:
                            continue

                        # ----------------------------------
                        # CHECK DUPLICATE LOGS
                        # ----------------------------------

                        check_sql = """
                        SELECT id
                        FROM logs
                        WHERE message = %s
                        LIMIT 1
                        """

                        cursor.execute(
                            check_sql,
                            (message,)
                        )

                        exists = cursor.fetchone()

                        if exists:
                            continue

                        # ----------------------------------
                        # DETERMINE LOG SEVERITY
                        # ----------------------------------

                        severity = "INFO"
                        status_code = 200

                        latency = random.randint(50, 300)
                        cpu_usage = random.randint(20, 70)
                        memory_usage = random.randint(20, 70)

                        log_text = message.upper()

                        if "CRITICAL" in log_text:

                            severity = "CRITICAL"
                            status_code = 500

                            latency = random.randint(3000, 6000)
                            cpu_usage = random.randint(85, 100)
                            memory_usage = random.randint(85, 100)

                        elif "ERROR" in log_text:

                            severity = "CRITICAL"
                            status_code = 500

                            latency = random.randint(3000, 6000)
                            cpu_usage = random.randint(85, 100)
                            memory_usage = random.randint(85, 100)

                        elif "WARNING" in log_text:

                            severity = "WARNING"
                            status_code = 429

                            latency = random.randint(1000, 3000)
                            cpu_usage = random.randint(70, 85)
                            memory_usage = random.randint(70, 85)

                        # ----------------------------------
                        # INSERT LOG INTO MYSQL
                        # ----------------------------------

                        insert_sql = """
                        INSERT INTO logs
                        (
                            timestamp,
                            service_name,
                            severity,
                            status_code,
                            latency_ms,
                            cpu_usage,
                            memory_usage,
                            message
                        )
                        VALUES
                        (
                            NOW(),
                            %s,
                            %s,
                            %s,
                            %s,
                            %s,
                            %s,
                            %s
                        )
                        """

                        cursor.execute(
                            insert_sql,
                            (
                                "FastAPI",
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

                        print(
                            f"Inserted [{severity}] : {message}"
                        )

                        # ----------------------------------
                        # AUTOMATIC ALERT CREATION
                        # ----------------------------------

                        if severity in ("ERROR", "CRITICAL"):

                            try:

                                alert_sql = """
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
                                VALUES
                                (
                                    %s, %s, %s, %s,
                                    %s, %s, %s, %s, %s, NOW()
                                )
                                """

                                cursor.execute(
                                    alert_sql,
                                    (
                                        log_id,
                                        "FastAPI",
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

                                print(
                                    f"ALERT CREATED | "
                                    f"Alert ID: {alert_id}"
                                )

                                # ----------------------------------
                                # SEND FIRST NTFY NOTIFICATION
                                # ----------------------------------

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
                                        "Service: FastAPI\n"
                                        f"Severity: {severity}\n"
                                        f"Alert ID: {alert_id}\n"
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

                                    print(
                                        f"NTFY NOTIFICATION SENT | "
                                        f"Alert ID: {alert_id}"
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
                                            "Initial ntfy notification failed.",
                                            alert_id
                                        )
                                    )

                                    connection.commit()

                                    logger.error(
                                        "ntfy notification failed for alert ID %s",
                                        alert_id
                                    )

                            except Exception as alert_error:

                                connection.rollback()

                                logger.exception(
                                    "Alert processing failed for log ID %s: %s",
                                    log_id,
                                    alert_error
                                )

                connection.commit()

            # ----------------------------------
            # RETRY FAILED NOTIFICATIONS
            # ----------------------------------

            retry_failed_notifications()

            print("Log ingestion check completed.")

        except Exception as error:

            connection.rollback()

            logger.exception(
                "Log Loader Error: %s",
                error
            )

        # ----------------------------------
        # WAIT FIVE MINUTES
        # ----------------------------------

        print("Next ingestion check in 5 minutes...")

        time.sleep(300)


except KeyboardInterrupt:

    print("\nLog Loader Stopped.")


finally:

    cursor.close()
    connection.close()

    print("Database connection closed.")
