from sqlalchemy import select

from database import SessionLocal
from db_models import Incident


def serialize_incident(incident):
    return {
        "id": incident.id,
        "service": incident.service,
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


def get_all_incidents():
    db = SessionLocal()

    try:
        statement = (
            select(Incident)
            .order_by(Incident.created_at.desc())
        )
        statement = select(Incident)

        incidents = db.scalars(statement).all()

        return [
            serialize_incident(incident)
            for incident in incidents
        ]

    finally:
        db.close()


def create_new_incident(data):
    db = SessionLocal()

    try:
        incident = Incident(
          service=data.service_name,
          root_cause=data.root_cause,
          severity=data.severity,
          status=data.status
        )

        db.add(incident)
        db.commit()
        db.refresh(incident)

        return [serialize_incident(incident)]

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