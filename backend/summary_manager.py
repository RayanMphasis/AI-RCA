
import logging

from services.log_service import get_logs


logger = logging.getLogger(__name__)


def get_log_summary():
    """
    Calculate application log counts and percentages
    for ERROR, WARNING, INFO and CRITICAL logs.
    """

    try:
        logs = get_logs() or []

        total_logs = len(logs)

        severity_counts = {
            "ERROR": 0,
            "WARNING": 0,
            "INFO": 0,
            "CRITICAL": 0
        }

        for log in logs:
            if isinstance(log, dict):
                severity = log.get("severity", "INFO")
            else:
                severity = getattr(log, "severity", "INFO")

            severity = str(
                severity or "INFO"
            ).strip().upper()

            if severity in severity_counts:
                severity_counts[severity] += 1

        def calculate_percentage(count):
            if total_logs == 0:
                return 0

            return round(
                (count / total_logs) * 100,
                2
            )

        summary = {
            "total_logs": total_logs,

            "error_count": severity_counts["ERROR"],
            "warning_count": severity_counts["WARNING"],
            "info_count": severity_counts["INFO"],
            "critical_count": severity_counts["CRITICAL"],

            "error_percentage": calculate_percentage(
                severity_counts["ERROR"]
            ),

            "warning_percentage": calculate_percentage(
                severity_counts["WARNING"]
            ),

            "info_percentage": calculate_percentage(
                severity_counts["INFO"]
            ),

            "critical_percentage": calculate_percentage(
                severity_counts["CRITICAL"]
            )
        }

        logger.info(
            "Log summary generated: total=%s, errors=%s, critical=%s",
            total_logs,
            severity_counts["ERROR"],
            severity_counts["CRITICAL"]
        )

        return summary

    except Exception:
        logger.exception("Failed to generate log summary")
        raise
