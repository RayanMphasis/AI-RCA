from sqlalchemy import select

from database import SessionLocal
from db_models import Incident


def serialize_incident(incident):
    return {
        "id": incident.id,
        "service": incident.service_name,
        "root_cause": incident.root_cause,
        "severity": incident.severity,
        "status": incident.status,
        "anomaly_score": incident.anomaly_score,
        "created_at": (
            incident.created_at.isoformat()
            if incident.created_at
            else None
        )
    }


def normalize_service_name(service):
    return (
        str(service)
        .strip()
        .lower()
        .replace(" ", "-")
    )


def get_all_incidents():
    db = SessionLocal()

    try:
        statement = (
            select(Incident)
            .order_by(Incident.created_at.desc())
        )

        incidents = db.scalars(statement).all()

        return [
            serialize_incident(incident)
            for incident in incidents
        ]

    finally:
        db.close()


def create_new_incident(incident_data):
    db = SessionLocal()

    try:
        if hasattr(incident_data, "model_dump"):
            data = incident_data.model_dump()
        else:
            data = dict(incident_data)

        data["service_name"] = normalize_service_name(
            data["service_name"]
        )

        data["severity"] = (
            str(data["severity"])
            .strip()
            .capitalize()
        )

        data["status"] = (
            str(data.get("status", "OPEN"))
            .strip()
            .upper()
        )

        incident = Incident(**data)

        db.add(incident)
        db.commit()
        db.refresh(incident)

        return serialize_incident(incident)

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def get_incident_history():
    db = SessionLocal()

    try:
        statement = (
            select(Incident)
            .order_by(Incident.created_at.desc())
        )

        incidents = db.scalars(statement).all()

        return [
            serialize_incident(incident)
            for incident in incidents
        ]

    finally:
        db.close()