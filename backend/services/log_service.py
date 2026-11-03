from sqlalchemy import select

from database import SessionLocal
from db_models import Log
from sqlalchemy import select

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

        logs = db.scalars(
            select(Log)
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
            select(Log).where(
                Log.incident_id == incident_id
            )
        ).all()

        return [
            serialize_log(log)
            for log in logs
        ]

    finally:
        db.close()

def create_new_log(data):

    db = SessionLocal()

    try:

        log = Log(
            incident_id=data.incident_id,
            service_name=data.service_name,
            severity=data.severity,
            status_code=data.status_code,
            latency_ms=data.latency_ms,
            cpu_usage=data.cpu_usage,
            memory_usage=data.memory_usage,
            message=data.message
        )

        db.add(log)
        db.commit()
        db.refresh(log)

        return serialize_log(log)

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
