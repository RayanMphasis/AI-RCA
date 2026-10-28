from rca import analyze_log
from summary_manager import get_log_summary
from services.recommendation_service import (
    get_recommendation
)
from config import (
    ERROR_THRESHOLD,
    WARNING_THRESHOLD
)


def generate_alert():

    analysis = analyze_log()

    summary = get_log_summary()

    error_percentage = summary.get(
        "error_percentage",
        0
    )

    root_cause = analysis["root_cause"]

    if error_percentage >= ERROR_THRESHOLD:

        severity = "High"
        alert = "Critical Error Rate Detected"

    elif error_percentage >= WARNING_THRESHOLD:

        severity = "Medium"
        alert = "Elevated Error Rate Detected"

    else:

        severity = "Low"
        alert = "System Healthy"

    return {
        "alert": alert,
        "severity": severity,
        "root_cause": root_cause,
        "recommendations": get_recommendation(root_cause)
    }