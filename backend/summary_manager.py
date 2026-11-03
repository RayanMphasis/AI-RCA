from services.log_service import get_logs


def get_log_summary():

    logs = get_logs()

    total_logs = len(logs)

    error_count = len(
        [
            log
            for log in logs
            if str(log["severity"]).upper() == "ERROR"
        ]
    )

    warning_count = len(
        [
            log
            for log in logs
            if str(log["severity"]).upper() == "WARNING"
        ]
    )

    info_count = len(
        [
            log
            for log in logs
            if str(log["severity"]).upper() == "INFO"
        ]
    )

    critical_count = len(
        [
            log
            for log in logs
            if str(log["severity"]).upper() == "CRITICAL"
        ]
    )

    return {

        "total_logs": total_logs,

        "error_count": error_count,
        "warning_count": warning_count,
        "info_count": info_count,
        "critical_count": critical_count,

        "error_percentage":
            round(
                (error_count / total_logs) * 100,
                2
            )
            if total_logs > 0 else 0,

        "warning_percentage":
            round(
                (warning_count / total_logs) * 100,
                2
            )
            if total_logs > 0 else 0,

        "info_percentage":
            round(
                (info_count / total_logs) * 100,
                2
            )
            if total_logs > 0 else 0,

        "critical_percentage":
            round(
                (critical_count / total_logs) * 100,
                2
            )
            if total_logs > 0 else 0
    }