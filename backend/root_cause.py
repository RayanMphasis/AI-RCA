def detect_root_cause(logs):

    for log in logs:

        message = str(
            log.get("message", "")
        ).lower()

        if (
            "database" in message
            or "connection pool" in message
            or "postgresql" in message
        ):
            return "Database Issue"

        elif (
            "memory" in message
        ):
            return "Memory Issue"

        elif (
            "timeout" in message
            or "latency" in message
        ):
            return "Network Issue"

        elif (
            "kafka" in message
            or "consumer lag" in message
        ):
            return "Kafka Issue"

    return "Unknown Root Cause"