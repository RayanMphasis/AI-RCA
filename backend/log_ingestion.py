import json
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
INGESTION_DIR = PROJECT_ROOT / "w-log_ingestion"
SAMPLE_JSON_FILE = INGESTION_DIR / "parsed_logs.json"
SAMPLE_TEXT_LOG_FILE = INGESTION_DIR / "sample_logs" / "application.log"


def _clean_text(value):
    return str(value or "").replace("\r", "").replace("\n", " ").strip()


def _parse_service_name(log_message):
    message = _clean_text(log_message)
    if not message:
        return "unknown"

    parts = message.split()
    if len(parts) >= 2 and parts[1].lower() in {"service", "layer", "gateway", "consumer"}:
        return f"{parts[0]} {parts[1]}"

    if len(parts) >= 2 and parts[0].lower() not in {"info", "warning", "error", "critical"}:
        return f"{parts[0]} {parts[1]}"

    return parts[0] if parts else "unknown"


def _normalize_timestamp(raw_timestamp):
    if not raw_timestamp:
        return datetime.utcnow().isoformat() + "Z"

    value = str(raw_timestamp).strip().replace("\r", "").replace("\n", " ")
    if value.endswith("Z"):
        return value

    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M:%S.%f",
        "%Y-%m-%d %H:%M:%S.%f",
    ):
        try:
            return datetime.strptime(value, fmt).isoformat()
        except ValueError:
            continue

    try:
        return datetime.fromisoformat(value).isoformat()
    except ValueError:
        return datetime.utcnow().isoformat() + "Z"


def normalize_sample_log(record):
    if not isinstance(record, dict):
        return None

    message = _clean_text(record.get("log_message") or record.get("message") or "")
    if not message:
        return None

    service_name = _clean_text(record.get("service_name") or record.get("service") or _parse_service_name(message))
    level = _clean_text(record.get("level") or record.get("severity") or "INFO").upper()
    if level not in {"INFO", "WARNING", "ERROR", "CRITICAL"}:
        level = "INFO"

    return {
        "incident_id": None,
        "service_name": service_name,
        "severity": level,
        "status_code": None,
        "latency_ms": None,
        "cpu_usage": None,
        "memory_usage": None,
        "message": message,
        "timestamp": _normalize_timestamp(record.get("event_time") or record.get("@timestamp") or record.get("timestamp")),
    }


def read_sample_logs(limit=None):
    if not SAMPLE_JSON_FILE.exists():
        return []

    logs = []

    with SAMPLE_JSON_FILE.open("r", encoding="utf-8") as file_handle:
        for line in file_handle:
            entry = line.strip()
            if not entry:
                continue

            try:
                payload = json.loads(entry)
            except json.JSONDecodeError:
                continue

            normalized = normalize_sample_log(payload)
            if normalized:
                logs.append(normalized)

    if limit is not None:
        return logs[:limit]

    return logs
