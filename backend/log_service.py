from sqlalchemy import select

from database import SessionLocal
from models import Log


def serialize_log(log):
    return {
        "id": log.id,
        "incident_id": log.incident_id,
        "timestamp": (
            log.timestamp.isoformat()
            if log.timestamp
            else None
        ),
        "service_name": log.service_name,
        "severity": log.severity,
        "status_code": log.status_code,
        "latency_ms": log.latency_ms,
        "cpu_usage": log.cpu_usage,
        "memory_usage": log.memory_usage,
        "message": log.message
    }


def get_logs():
    db = SessionLocal()

    try:
        statement = (
            select(Log)
            .order_by(Log.timestamp.desc())
        )

        logs = db.scalars(statement).all()

        return [
            serialize_log(log)
            for log in logs
        ]

    finally:
        db.close()


def create_log(log_data):
    db = SessionLocal()

    try:
        data = dict(log_data)

        if data.get("severity"):
            data["severity"] = data["severity"].upper()

        new_log = Log(**data)

        db.add(new_log)
        db.commit()
        db.refresh(new_log)

        return serialize_log(new_log)

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()