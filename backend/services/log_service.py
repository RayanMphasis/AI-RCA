from sqlalchemy import select
from services.ntfy_notification_service import send_ntfy_notification

from database import SessionLocal, init_db
from db_models import Alert, Log
from log_ingestion import read_sample_logs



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


def get_logs(limit=None):
    init_db()
    db = SessionLocal()

    try:
        query = select(Log).order_by(
            Log.timestamp.desc()
        )

        if limit is not None:
            query = query.limit(max(1, min(int(limit), 10000)))

        logs = db.scalars(query).all()

        serialized_logs = [
            serialize_log(log)
            for log in logs
        ]

        if serialized_logs:
            return serialized_logs

        sample_logs = read_sample_logs(limit=limit)
        if sample_logs:
            return sample_logs

        return []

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
    init_db()
    db = SessionLocal()

    try:
        if hasattr(log_data, "model_dump"):
            data = log_data.model_dump()
        else:
            data = dict(log_data)

        if data.get("severity"):
            data["severity"] = data["severity"].upper()

        new_log = Log(**data)
        db.add(new_log)
        db.commit()
        db.refresh(new_log)

        if new_log.severity in ("ERROR", "CRITICAL"):
            try:
                new_alert = Alert(
                    log_id=new_log.id,
                    service_name=new_log.service_name,
                    severity=new_log.severity,
                    message=new_log.message,
                    status="NEW",
                    email_status="PENDING",
                    teams_status="PENDING",
                    ntfy_status="PENDING",
                    ntfy_attempts=0
                )

                db.add(new_alert)
                db.commit()
                db.refresh(new_alert)

                new_alert.ntfy_attempts += 1

                sent = send_ntfy_notification(
                    title=f"AI-RCA {new_alert.severity} Alert",
                    message=(
                        f"Service: {new_alert.service_name}\n"
                        f"Severity: {new_alert.severity}\n"
                        f"Message: {new_alert.message}"
                    ),
                    priority="high"
                )

                if sent:
                    new_alert.ntfy_status = "SENT"
                    new_alert.ntfy_error = None
                else:
                    new_alert.ntfy_status = "FAILED"
                    new_alert.ntfy_error = "Notification delivery failed."

                db.commit()

            except Exception:
                db.rollback()
                import logging
                logging.exception(
                    "Failed to create or notify alert for log ID %s",
                    new_log.id
                )

        return serialize_log(new_log)

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
