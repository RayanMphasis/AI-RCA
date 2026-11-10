import argparse
import json
import time
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

PROJECT_ROOT = Path(__file__).resolve().parent.parent
JSON_FILE = PROJECT_ROOT / "w-log_ingestion" / "parsed_logs.json"


def extract_service_name(message):
    cleaned = str(message or "").strip()
    if not cleaned:
        return "unknown"

    tokens = cleaned.split()
    if len(tokens) >= 2 and tokens[1].lower() in {"service", "layer", "gateway", "consumer"}:
        return f"{tokens[0]} {tokens[1]}"

    if len(tokens) >= 2:
        return f"{tokens[0]} {tokens[1]}"

    return tokens[0]


def normalize_record(record):
    if not isinstance(record, dict):
        return None

    message = str(record.get("log_message") or record.get("message") or "").strip()
    if not message:
        return None

    service_name = str(record.get("service_name") or extract_service_name(message) or "unknown")
    level = str(record.get("level") or "INFO").upper()
    if level not in {"INFO", "WARNING", "ERROR", "CRITICAL"}:
        level = "INFO"

    timestamp = record.get("event_time") or record.get("@timestamp") or record.get("timestamp")
    if isinstance(timestamp, str):
        timestamp_value = timestamp.strip()
    else:
        timestamp_value = datetime.utcnow().isoformat() + "Z"

    return {
        "incident_id": None,
        "service_name": service_name,
        "severity": level,
        "status_code": None,
        "latency_ms": None,
        "cpu_usage": None,
        "memory_usage": None,
        "message": message,
        "timestamp": timestamp_value,
    }


def send_log(log, backend_url):
    request = Request(
        backend_url,
        data=json.dumps(log).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    with urlopen(request, timeout=10) as response:
        return response.status


def load_logs(backend_url, loop=False, delay=5.0):
    if not JSON_FILE.exists():
        print(f"Input file not found: {JSON_FILE}")
        return

    print(f"Loading logs from {JSON_FILE} into {backend_url}...")

    while True:
        try:
            with JSON_FILE.open("r", encoding="utf-8") as file_handle:
                for line in file_handle:
                    if not line.strip():
                        continue

                    try:
                        payload = json.loads(line)
                    except json.JSONDecodeError:
                        continue

                    log = normalize_record(payload)
                    if not log:
                        continue

                    try:
                        status = send_log(log, backend_url)
                        print(f"Inserted [{log['severity']}] {log['service_name']}: HTTP {status}")
                    except HTTPError as error:
                        print(f"Insert failed: HTTP {error.code} | {error.reason}")
                    except URLError as error:
                        print(f"Backend unavailable: {error.reason}")
                        return

        except Exception as exc:  # pragma: no cover - CLI safety
            print(f"Loader error: {exc}")

        if not loop:
            break

        time.sleep(delay)


def main():
    parser = argparse.ArgumentParser(description="Push sample JSON logs into the AI-RCA backend.")
    parser.add_argument("--backend-url", default="http://127.0.0.1:8000/logs", help="Backend log endpoint URL.")
    parser.add_argument("--loop", action="store_true", help="Keep reloading the JSON file on a delay loop.")
    parser.add_argument("--delay", type=float, default=5.0, help="Seconds to wait between loops.")
    args = parser.parse_args()

    load_logs(args.backend_url, loop=args.loop, delay=args.delay)


if __name__ == "__main__":
    main()