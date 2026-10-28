import re
from log_parser import read_logs


def get_log_summary():

    logs = read_logs()

    level_pattern = r"\b(INFO|ERROR|WARNING|DEBUG|CRITICAL|FATAL|TRACE)\b"

    levels = re.findall(level_pattern, logs)

    total_logs = len(levels)

    summary = {}

    for level in set(levels):

        count = levels.count(level)

        summary[f"{level.lower()}_count"] = count

        percentage = (
            round((count / total_logs) * 100, 2)
            if total_logs > 0
            else 0
        )

        summary[f"{level.lower()}_percentage"] = percentage

    summary["total_logs"] = total_logs

    return summary