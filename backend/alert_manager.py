
import logging

from rca import analyze_log
from summary_manager import get_log_summary
from services.recommendation_service import get_recommendations
from config import (
    ERROR_THRESHOLD,
    WARNING_THRESHOLD
)


logger = logging.getLogger(__name__)


def generate_alert():
    try:
        # Run root cause analysis.
        analysis = analyze_log() or {}

        # Get the latest log summary.
        summary = get_log_summary() or {}

        # Safely read the error percentage.
        try:
            error_percentage = float(
                summary.get("error_percentage", 0) or 0
            )
        except (TypeError, ValueError):
            logger.warning(
                "Invalid error_percentage received: %s",
                summary.get("error_percentage")
            )
            error_percentage = 0.0

        root_cause = analysis.get(
            "root_cause",
            "Root cause analysis is not available."
        )

        if not root_cause:
            root_cause = "Root cause analysis is not available."

        # Determine alert severity using configured thresholds.
        if error_percentage >= ERROR_THRESHOLD:
            severity = "High"
            alert = "Critical Error Rate Detected"

        elif error_percentage >= WARNING_THRESHOLD:
            severity = "Medium"
            alert = "Elevated Error Rate Detected"

        else:
            severity = "Low"
            alert = "System Healthy"

        # Generate recommendations.
        try:
            recommendations = get_recommendations() or []
        except Exception:
            logger.exception(
                "Failed to generate alert recommendations"
            )
            recommendations = [
                "Review recent application logs and investigate any errors."
            ]

        return {
            "alert": alert,
            "severity": severity,
            "root_cause": root_cause,
            "error_percentage": error_percentage,
            "recommendations": recommendations
        }

    except Exception:
        logger.exception("Alert generation failed")

        return {
            "alert": "Alert Generation Failed",
            "severity": "Unknown",
            "root_cause": (
                "Unable to complete root cause analysis. "
                "Please check the application logs."
            ),
            "error_percentage": 0,
            "recommendations": [
                "Check the RCA service and log summary service."
            ]
        }
