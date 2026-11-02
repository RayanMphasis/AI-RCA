from sqlalchemy import select

from database import SessionLocal
from models import Report


def serialize_report(report):
    return {
        "id": report.id,
        "incident_id": report.incident_id,
        "alert": report.alert,
        "severity": report.severity,
        "root_cause": report.root_cause,
        "recommendation": report.recommendation,
        "confidence_score": report.confidence_score,
        "generated_at": (
            report.generated_at.isoformat()
            if report.generated_at
            else None
        )
    }


def get_reports():
    db = SessionLocal()

    try:
        statement = (
            select(Report)
            .order_by(Report.generated_at.desc())
        )

        reports = db.scalars(statement).all()

        return [
            serialize_report(report)
            for report in reports
        ]

    finally:
        db.close()


def create_report(data):
    db = SessionLocal()

    try:
        report = Report(**data)

        db.add(report)
        db.commit()
        db.refresh(report)

        return serialize_report(report)

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()