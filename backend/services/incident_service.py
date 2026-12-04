
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, func

from database import SessionLocal
from db_models import Incident, Log

logger = logging.getLogger(__name__)

# Logs from the previous 24 hours can be linked when an incident is created.
INCIDENT_LOG_WINDOW_MINUTES = 1440

# New logs can be linked to an incident for 24 hours after its creation.
ACTIVE_INCIDENT_WINDOW_HOURS = 24

INACTIVE_INCIDENT_STATUSES = (
    "CLOSED",
    "RESOLVED",
    "CANCELLED",
)


def normalize_datetime(value):
    """Convert timezone-aware datetimes to naive UTC for DB comparisons."""

    if value is None:
        return None

    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)

    return value


def normalize_service_name(service):
    return (
        str(service or "")
        .strip()
        .lower()
        .replace(" ", "-")
    )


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


def get_incident_or_raise(db, incident_id):
    incident = db.get(Incident, incident_id)

    if incident is None:
        raise ValueError(
            f"Incident {incident_id} not found"
        )

    return incident


def get_normalized_log_service_column():
    return func.replace(
        func.lower(func.trim(Log.service_name)),
        " ",
        "-"
    )


def get_normalized_incident_service_column():
    return func.replace(
        func.lower(func.trim(Incident.service_name)),
        " ",
        "-"
    )


def link_existing_logs_to_incident(db, incident):
    """
    Link unassigned logs from the same service that occurred
    during the 24 hours before incident creation.
    """

    service_name = normalize_service_name(
        incident.service_name
    )

    incident_time = normalize_datetime(
        incident.created_at
    )

    if not service_name or incident_time is None:
        return 0

    window_start = incident_time - timedelta(
        minutes=INCIDENT_LOG_WINDOW_MINUTES
    )

    normalized_log_service = (
        get_normalized_log_service_column()
    )

    statement = (
        select(Log)
        .where(
            normalized_log_service == service_name,
            Log.incident_id.is_(None),
            Log.timestamp >= window_start,
            Log.timestamp <= incident_time
        )
        .order_by(Log.timestamp.asc())
    )

    matching_logs = db.scalars(statement).all()

    for log in matching_logs:
        log.incident_id = incident.id

    db.commit()

    logger.info(
        "Incident %s: linked %s existing logs",
        incident.id,
        len(matching_logs)
    )

    return len(matching_logs)


def link_new_log_to_active_incident(db, log):
    """
    Link a newly arriving log to the most recent matching active
    incident, provided the log timestamp is within 24 hours
    after the incident was created.

    This function assigns log.incident_id but does not commit.
    The caller should commit the log transaction.
    """

    if log is None or log.incident_id is not None:
        return None

    service_name = normalize_service_name(
        log.service_name
    )

    log_time = normalize_datetime(
        log.timestamp
    )

    if not service_name or log_time is None:
        return None

    normalized_incident_service = (
        get_normalized_incident_service_column()
    )

    window_start = log_time - timedelta(
        hours=ACTIVE_INCIDENT_WINDOW_HOURS
    )

    statement = (
        select(Incident)
        .where(
            normalized_incident_service == service_name,
            Incident.created_at <= log_time,
            Incident.created_at >= window_start,
            func.upper(
                func.coalesce(Incident.status, "OPEN")
            ).notin_(INACTIVE_INCIDENT_STATUSES)
        )
        .order_by(
            Incident.created_at.desc(),
            Incident.id.desc()
        )
        .limit(1)
    )

    incident = db.scalars(statement).first()

    if incident is None:
        logger.debug(
            "No active incident found for service %s",
            service_name
        )
        return None

    log.incident_id = incident.id

    logger.info(
        "New log %s linked to incident %s for service %s",
        getattr(log, "id", None),
        incident.id,
        service_name
    )

    return incident.id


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
            data.get("service_name")
        )

        data["severity"] = (
            str(data.get("severity", "Medium"))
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

        linked_count = link_existing_logs_to_incident(
            db,
            incident
        )

        logger.info(
            "Incident %s created. Related logs linked: %s",
            incident.id,
            linked_count
        )

        return serialize_incident(incident)

    except Exception:
        db.rollback()

        logger.exception(
            "Failed to create incident"
        )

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
