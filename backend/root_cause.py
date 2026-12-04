
import logging
import re

logger = logging.getLogger(__name__)


ROOT_CAUSE_RULES = [
    {
        "name": "Database Connection or Query Issue",
        "keywords": [
            "database connection",
            "connection pool",
            "connection timeout",
            "connection refused",
            "too many connections",
            "query timeout",
            "sql error",
            "deadlock",
            "postgresql",
            "mysql",
            "database error",
            "database timeout",
            "db connection"
        ]
    },
    {
        "name": "Memory Resource Issue",
        "keywords": [
            "out of memory",
            "memory exhausted",
            "memory leak",
            "memory usage",
            "memory limit",
            "heap space",
            "memory allocation",
            "high memory"
        ]
    },
    {
        "name": "CPU Resource Issue",
        "keywords": [
            "high cpu",
            "cpu usage",
            "cpu utilization",
            "cpu overload",
            "cpu saturation",
            "processor overload"
        ]
    },
    {
        "name": "Network or Connectivity Issue",
        "keywords": [
            "network error",
            "connection reset",
            "connection refused",
            "host unreachable",
            "dns resolution",
            "network unreachable",
            "socket error",
            "gateway timeout",
            "upstream error",
            "502",
            "503",
            "504"
        ]
    },
    {
        "name": "Kafka or Message Queue Issue",
        "keywords": [
            "kafka",
            "consumer lag",
            "message queue",
            "broker unavailable",
            "message delivery failed",
            "consumer timeout",
            "partition error"
        ]
    },
    {
        "name": "Payment Processing Issue",
        "keywords": [
            "payment failed",
            "payment timeout",
            "transaction failed",
            "transaction timeout",
            "payment gateway",
            "payment declined",
            "billing error"
        ]
    },
    {
        "name": "Authentication or Authorization Issue",
        "keywords": [
            "authentication failed",
            "unauthorized",
            "access denied",
            "invalid credentials",
            "token expired",
            "jwt error",
            "permission denied",
            "login failed"
        ]
    },
    {
        "name": "Disk or Storage Issue",
        "keywords": [
            "disk full",
            "no space left",
            "storage full",
            "disk error",
            "file system error",
            "write failed",
            "storage unavailable"
        ]
    },
    {
        "name": "Application Timeout or Latency Issue",
        "keywords": [
            "request timeout",
            "response timeout",
            "high latency",
            "slow response",
            "request timed out",
            "operation timed out",
            "service timeout"
        ]
    }
]


SEVERITY_PRIORITY = {
    "CRITICAL": 4,
    "ERROR": 3,
    "WARNING": 2,
    "INFO": 1
}


def get_log_message(log):
    """Extract the actual message from a log."""

    if isinstance(log, dict):
        return str(
            log.get("message")
            or log.get("log_message")
            or log.get("event", {}).get("original", "")
            or ""
        )

    return str(getattr(log, "message", "") or "")


def get_log_severity(log):
    """Extract and normalize log severity."""

    if isinstance(log, dict):
        severity = log.get("severity") or log.get("level")
    else:
        severity = getattr(log, "severity", None)

    return str(severity or "INFO").strip().upper()


def identify_root_cause(message):
    """Match the log message against known root-cause patterns."""

    message = message.lower()

    for rule in ROOT_CAUSE_RULES:
        for keyword in rule["keywords"]:
            if keyword in message:
                return rule["name"]

    return None


def detect_root_cause(logs):
    """
    Analyze application logs and identify the most likely
    root cause using severity and actual log messages.
    """

    if not logs:
        return "No logs available for root cause analysis."

    try:
        # Prioritize serious logs before analyzing messages.
        prioritized_logs = sorted(
            logs,
            key=lambda log: SEVERITY_PRIORITY.get(
                get_log_severity(log),
                0
            ),
            reverse=True
        )

        for log in prioritized_logs:
            severity = get_log_severity(log)
            message = get_log_message(log)

            if not message.strip():
                continue

            root_cause = identify_root_cause(message)

            if root_cause:
                logger.info(
                    "Root cause identified: %s | Severity: %s",
                    root_cause,
                    severity
                )

                return root_cause

        logger.warning(
            "No matching root-cause pattern found in %s logs.",
            len(logs)
        )

        return (
            "Unknown Root Cause - Manual investigation "
            "of application logs is required."
        )

    except Exception:
        logger.exception("Root cause detection failed.")

        return "Root cause analysis could not be completed."
