import json
import random
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


API_URL = "http://127.0.0.1:8000/logs"

SERVICES = [
    "crm-api",
    "auth-service",
    "payment-service",
    "database"
]


def build_normal_log():
    service_name = random.choice(SERVICES)

    return {
        "incident_id": None,
        "service_name": service_name,
        "severity": "INFO",
        "status_code": 200,
        "latency_ms": round(
            random.uniform(70, 280),
            2
        ),
        "cpu_usage": round(
            random.uniform(20, 58),
            2
        ),
        "memory_usage": round(
            random.uniform(35, 68),
            2
        ),
        "message": "Request completed successfully"
    }


def build_anomalous_log():
    service_name = random.choice([
        "crm-api",
        "payment-service",
        "database"
    ])

    messages = {
        "crm-api": (
            "Service unavailable due to upstream timeout"
        ),
        "payment-service": (
            "Payment processing failed after timeout"
        ),
        "database": (
            "Database query timed out"
        )
    }

    return {
        "incident_id": None,
        "service_name": service_name,
        "severity": random.choice([
            "ERROR",
            "CRITICAL"
        ]),
        "status_code": random.choice([
            500,
            502,
            503
        ]),
        "latency_ms": round(
            random.uniform(3500, 7000),
            2
        ),
        "cpu_usage": round(
            random.uniform(82, 98),
            2
        ),
        "memory_usage": round(
            random.uniform(78, 96),
            2
        ),
        "message": messages[service_name]
    }


def send_log(log):
    request = Request(
        API_URL,
        data=json.dumps(log).encode("utf-8"),
        headers={
            "Content-Type": "application/json"
        },
        method="POST"
    )

    with urlopen(request, timeout=10) as response:
        return response.status


def main():
    total_logs = 200
    anomaly_probability = 0.08

    normal_count = 0
    anomaly_count = 0

    for index in range(total_logs):
        is_anomaly = (
            random.random() < anomaly_probability
        )

        if is_anomaly:
            log = build_anomalous_log()
            anomaly_count += 1
        else:
            log = build_normal_log()
            normal_count += 1

        try:
            status = send_log(log)

            print(
                f"{index + 1:03d}/{total_logs} "
                f"HTTP {status} "
                f"{log['service_name']} "
                f"{log['severity']} "
                f"{log['latency_ms']} ms"
            )

        except HTTPError as error:
            print(
                f"Request failed: "
                f"HTTP {error.code}"
            )

        except URLError as error:
            print(
                f"API unavailable: {error.reason}"
            )
            break

        time.sleep(0.05)

    print()
    print(f"Normal logs generated: {normal_count}")
    print(f"Anomalous logs generated: {anomaly_count}")


if __name__ == "__main__":
    main()