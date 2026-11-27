from sqlalchemy import select

from database import SessionLocal
from db_models import Report


def serialize_report(report):
    return {
        "id": report.id,
        "log_id": report.log_id,

        "incident_id": report.incident_id,
        "alert": report.alert,
        "severity": report.severity,
        "root_cause": report.root_cause,
        "recommendation": report.recommendation,
        "confidence_score": report.confidence_score,
        "model_name": report.model_name,
        "generated_at": (
            report.generated_at.isoformat()
            if report.generated_at
            else None
        )
    }


def get_reports():
    db = SessionLocal()

    try:
        reports = db.scalars(
            select(Report).order_by(
                Report.generated_at.desc()
            )
        ).all()

        return [
            serialize_report(report)
            for report in reports
        ]

    finally:
        db.close()


def get_report_by_incident(
    incident_id: int
):
    db = SessionLocal()

    try:
        report = db.scalar(
            select(Report)
            .where(
                Report.incident_id == incident_id
            )
            .order_by(
                Report.generated_at.desc()
            )
        )

        if report is None:
            return None

        return serialize_report(report)

    finally:
        db.close()


def create_new_report(report_data):
    db = SessionLocal()

    try:
        if hasattr(report_data, "model_dump"):
            data = report_data.model_dump()
        else:
            data = dict(report_data)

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