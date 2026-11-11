import argparse
import random
import time
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOG_FILE = PROJECT_ROOT / "w-log_ingestion" / "sample_logs" / "application.log"

LEVELS = ["INFO", "WARNING", "ERROR"]

MESSAGES = [
    "Redis cache connection failed",
    "Payment transaction completed successfully",
    "Database connection pool exhausted",
    "Kafka consumer lag exceeded threshold",
    "API request timeout after 30 seconds",
    "User authentication failed",
    "External authentication service unreachable",
    "CPU utilization exceeded 95 percent",
    "Memory utilization exceeded threshold",
    "Kubernetes pod restarted unexpectedly",
]

SERVICES = [
    "Payment Service",
    "Login Service",
    "API Gateway",
    "Notification Service",
    "Database Layer",
    "Kafka Consumer",
]


def generate_log_line():
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    level = random.choice(LEVELS)
    service = random.choice(SERVICES)
    message = random.choice(MESSAGES)
    return f"{timestamp} {level} {service} {message}\n"


def main():
    parser = argparse.ArgumentParser(description="Generate sample app logs for the AI-RCA project.")
    parser.add_argument("--count", type=int, default=0, help="Number of log lines to generate. Use 0 for infinite generation.")
    parser.add_argument("--delay", type=float, default=5.0, help="Seconds to wait between generated log lines.")
    args = parser.parse_args()

    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

    print(f"Generating logs into {LOG_FILE}...")

    if args.count > 0:
        for _ in range(args.count):
            line = generate_log_line()
            with LOG_FILE.open("a", encoding="utf-8") as file_handle:
                file_handle.write(line)
            print(line.strip())
            time.sleep(args.delay)
        return

    while True:
        line = generate_log_line()
        with LOG_FILE.open("a", encoding="utf-8") as file_handle:
            file_handle.write(line)
        print(line.strip())
        time.sleep(args.delay)


if __name__ == "__main__":
    main()