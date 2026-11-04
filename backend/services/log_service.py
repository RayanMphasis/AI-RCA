from sqlalchemy import select

from database import SessionLocal
from db_models import Log


def serialize_log(log):
    return {
        "id": log.id,
        "incident_id": log.incident_id,
        "service_name": log.service_name,
        "severity": log.severity,
        "status_code": log.status_code,
        "latency_ms": log.latency_ms,
        "cpu_usage": log.cpu_usage,
        "memory_usage": log.memory_usage,
        "message": log.message,
        "timestamp": (
            log.timestamp.isoformat()
            if log.timestamp
            else None
        )
    }


def get_logs():
    db = SessionLocal()

    try:
        logs = db.scalars(
            select(Log).order_by(
                Log.timestamp.desc()
            )
        ).all()

        return [
            serialize_log(log)
            for log in logs
        ]

    finally:
        db.close()


def get_logs_by_incident(
    incident_id: int
):
    db = SessionLocal()

    try:
        logs = db.scalars(
            select(Log)
            .where(
                Log.incident_id == incident_id
            )
            .order_by(Log.timestamp.asc())
        ).all()

        return [
            serialize_log(log)
            for log in logs
        ]

    finally:
        db.close()


def create_new_log(log_data):
    db = SessionLocal()

    try:
        # Accept either a Pydantic model or a dictionary.
        if hasattr(log_data, "model_dump"):
            data = log_data.model_dump()
        else:
            data = dict(log_data)

        if data.get("severity"):
            data["severity"] = (
                data["severity"].upper()
            )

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
