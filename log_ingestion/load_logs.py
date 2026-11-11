import json
import pymysql
import time
import random


connection = pymysql.connect(
    host="localhost",
    user="root",
    password="root@39",
    database="ai_rca_v2"
)

cursor = connection.cursor()

JSON_FILE = "parsed_logs.json"

print("Log Loader Started...")


while True:

    try:

        with open(
            JSON_FILE,
            "r",
            encoding="utf-8"
        ) as file:

            for line in file:

                log = json.loads(line)

                event = log.get(
                    "event",
                    {}
                )

                message = (
                    event.get(
                        "original",
                        ""
                    )
                    .strip()
                )

                if not message:

                    continue

                check_sql = """
                SELECT COUNT(*)
                FROM logs
                WHERE message=%s
                """

                cursor.execute(
                    check_sql,
                    (
                        message,
                    )
                )

                exists = cursor.fetchone()[0]

                if exists == 0:

                    severity = "INFO"
                    status_code = 200
                    latency = random.randint(
                        50,
                        300
                    )
                    cpu_usage = random.randint(
                        20,
                        70
                    )
                    memory_usage = random.randint(
                        20,
                        70
                    )

                    log_text = message.upper()

                    if "ERROR" in log_text:

                        severity = "CRITICAL"
                        status_code = 500

                        latency = random.randint(
                            3000,
                            6000
                        )

                        cpu_usage = random.randint(
                            85,
                            100
                        )

                        memory_usage = random.randint(
                            85,
                            100
                        )

                    elif "WARNING" in log_text:

                        severity = "HIGH"
                        status_code = 429

                        latency = random.randint(
                            1000,
                            3000
                        )

                        cpu_usage = random.randint(
                            70,
                            85
                        )

                        memory_usage = random.randint(
                            70,
                            85
                        )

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

    except Exception as error:

        print(
            "Loader Error:",
            error
        )

    time.sleep(5)