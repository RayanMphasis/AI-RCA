from sqlalchemy import select

from database import SessionLocal
from models import Recommendation


def serialize_recommendation(item):
    return {
        "id": item.id,
        "incident_id": item.incident_id,
        "recommendation": item.recommendation,
        "confidence_score": item.confidence_score,
        "created_at": (
            item.created_at.isoformat()
            if item.created_at
            else None
        )
    }


def get_recommendations():
    db = SessionLocal()

    try:
        statement = (
            select(Recommendation)
            .order_by(Recommendation.created_at.desc())
        )

        recommendations = db.scalars(statement).all()

        return [
            serialize_recommendation(item)
            for item in recommendations
        ]

    finally:
        db.close()


def create_recommendation(data):
    db = SessionLocal()

    try:
        recommendation = Recommendation(**data)

        db.add(recommendation)
        db.commit()
        db.refresh(recommendation)

        return serialize_recommendation(recommendation)

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()