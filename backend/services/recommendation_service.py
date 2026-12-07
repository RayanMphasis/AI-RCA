
import logging

from sqlalchemy import select

from database import SessionLocal
from db_models import Recommendation


logger = logging.getLogger(__name__)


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
            select(Recommendation).order_by(
                Recommendation.created_at.desc()
            )
        ).all()

        return [
            serialize_recommendation(recommendation)
            for recommendation in recommendations
        ]

    except Exception:
        logger.exception("Failed to retrieve recommendations")
        raise

    finally:
        db.close()


def create_new_recommendation(data):
    db = SessionLocal()

    try:
        if hasattr(data, "model_dump"):
            recommendation_data = data.model_dump()
        elif isinstance(data, dict):
            recommendation_data = data
        else:
            recommendation_data = {
                "incident_id": data.incident_id,
                "recommendation": data.recommendation,
                "confidence_score": data.confidence_score
            }

        recommendation = Recommendation(
            incident_id=recommendation_data["incident_id"],
            recommendation=recommendation_data["recommendation"],
            confidence_score=recommendation_data["confidence_score"]
        )

        db.add(recommendation)
        db.commit()
        db.refresh(recommendation)

        logger.info(
            "Recommendation created successfully for incident %s",
            recommendation.incident_id
        )

        return [
            serialize_recommendation(recommendation)
        ]

    except Exception:
        db.rollback()
        logger.exception("Failed to create recommendation")
        raise

    finally:
        db.close()
