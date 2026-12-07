
import logging

from services.log_service import get_logs
from root_cause import detect_root_cause
from anomaly_detector import detect_anomaly


logger = logging.getLogger(__name__)


def analyze_log():
    """
    Fetch application logs and perform root cause
    and anomaly analysis.
    """

    try:
        logs = get_logs() or []

        if not logs:
            return {
                "root_cause": "No logs available for analysis.",
                "anomaly_detected": False
            }

        logger.info(
            "Starting log analysis. Logs available: %s",
            len(logs)
        )

        root_cause = detect_root_cause(logs)
        anomaly_detected = detect_anomaly(logs)

        if not root_cause:
            root_cause = "Root cause could not be identified."

        result = {
            "root_cause": root_cause,
            "anomaly_detected": anomaly_detected
        }

        logger.info("Log analysis completed successfully.")

        return result

    except Exception:
        logger.exception("Log analysis failed.")
        raise
