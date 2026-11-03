from sqlalchemy import select

from database import SessionLocal
from db_models import Report


def serialize_report(report):

    return {
        "id": report.id,
        "alert": report.alert,
        "severity": report.severity,
        "root_cause": report.root_cause,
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
            select(Report)
        ).all()

        return [
            serialize_report(r)
            for r in reports
        ]

    finally:
        db.close()


def create_new_report(data):

    db = SessionLocal()

    try:

        report = Report(
            alert=data.alert,
            severity=data.severity,
            root_cause=data.root_cause
        )

        db.add(report)
        db.commit()
        db.refresh(report)

        return [
            serialize_report(
                report
            )
        ]

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()