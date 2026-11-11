import random
import time
from datetime import datetime

LOG_FILE = "sample_logs/application.log"

levels = [
    "INFO",
    "WARNING",
    "ERROR"
]

messages = [

    "Redis cache connection failed",

    "Payment transaction completed successfully",

    "Database connection pool exhausted",

    "Kafka consumer lag exceeded threshold",

    "API request timeout after 30 seconds",

    "User authentication failed",

    "External authentication service unreachable",

    "CPU utilization exceeded 95 percent",

    "Memory utilization exceeded threshold",

    "Kubernetes pod restarted unexpectedly"

]

services = [

    "Payment Service",

    "Login Service",

    "API Gateway",

    "Notification Service",

    "Database Layer",

    "Kafka Consumer"
]

print(
    "Generating logs..."
)

while True:

    timestamp = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    level = random.choice(
        levels
    )

    service = random.choice(
        services
    )

    message = random.choice(
        messages
    )

    log_line = (
        f"{timestamp} "
        f"{level} "
        f"{service} "
        f"{message}\n"
    )

    with open(
        LOG_FILE,
        "a",
        encoding="utf-8"
    ) as file:

        file.write(
            log_line
        )

    print(
        log_line.strip()
    )

    time.sleep(5)