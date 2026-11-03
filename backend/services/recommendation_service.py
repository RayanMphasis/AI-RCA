from sqlalchemy import select

from database import SessionLocal
from db_models import Recommendation


def serialize_recommendation(recommendation):

    return {
        "id": recommendation.id,
        "incident_id": recommendation.incident_id,
        "recommendation": recommendation.recommendation,
        "confidence_score": recommendation.confidence_score,
        "created_at": (
            recommendation.created_at.isoformat()
            if recommendation.created_at
            else None
        )
    }


def get_recommendations():

    db = SessionLocal()

    try:

        recommendations = db.scalars(
            select(Recommendation)
        ).all()

        return [
            serialize_recommendation(r)
            for r in recommendations
        ]

    finally:
        db.close()


def create_new_recommendation(data):

    db = SessionLocal()

    try:

        recommendation = Recommendation(
            incident_id=data.incident_id,
            recommendation=data.recommendation,
            confidence_score=data.confidence_score
        )

        db.add(recommendation)
        db.commit()
        db.refresh(recommendation)

        return [
            serialize_recommendation(
                recommendation
            )
        ]

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()