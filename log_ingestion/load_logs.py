
import json
import pymysql
import time
import random
import os

from pathlib import Path
from dotenv import load_dotenv


# --------------------------------------------------
# PROJECT PATHS
# --------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_DIR / "backend"

JSON_FILE = Path(__file__).resolve().parent / "parsed_logs.json"


# --------------------------------------------------
# LOAD ENVIRONMENT VARIABLES
# --------------------------------------------------

load_dotenv(BACKEND_DIR / ".env")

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

print("Log Loader Started...")
print("Monitoring:", JSON_FILE)
print("Checking for new logs every 5 minutes...")


# --------------------------------------------------
# LOG INGESTION
# --------------------------------------------------

try:

    while True:

        try:

            if not JSON_FILE.exists():
                print("Parsed logs file not found:", JSON_FILE)
                time.sleep(300)
                continue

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
                        print("Invalid JSON log:", error)
                        continue

                    event = log.get("event", {})

                    message = (
                        event.get("original", "")
                        .strip()
                    )

                    if not message:
                        continue

                    # Check whether the log already exists
                    check_sql = """
                    SELECT COUNT(*)
                    FROM logs
                    WHERE message = %s
                    """

                    cursor.execute(
                        check_sql,
                        (message,)
                    )

                    exists = cursor.fetchone()[0]

                    if exists == 0:

                        severity = "INFO"
                        status_code = 200

                        latency = random.randint(50, 300)
                        cpu_usage = random.randint(20, 70)
                        memory_usage = random.randint(20, 70)

                        log_text = message.upper()

                        if "ERROR" in log_text:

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

                        # Insert new log into MySQL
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

                        print(
                            f"Inserted [{severity}] : {message}"
                        )

            connection.commit()

            print("Log ingestion check completed.")

        except Exception as error:

            connection.rollback()

            print(
                "Loader Error:",
                error
            )

        # Wait 5 minutes before the next check
        time.sleep(300)


except KeyboardInterrupt:

    print("\nLog Loader Stopped.")


finally:

    cursor.close()
    connection.close()

    print("Database connection closed.")
