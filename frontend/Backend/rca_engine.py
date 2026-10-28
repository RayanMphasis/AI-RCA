def analyze_root_cause(message):

    msg = message.lower()

    if "database" in msg:
        return {
            "root_cause": "Database Connection Pool Exhausted",
            "confidence": 92
        }

    elif "memory" in msg:
        return {
            "root_cause": "Memory Leak",
            "confidence": 89
        }

    elif "503" in msg:
        return {
            "root_cause": "Service Unavailable",
            "confidence": 95
        }

    return {
        "root_cause":"Unknown",
        "confidence":50
    }
def analyze_root_cause(message):

    msg = message.lower()

    if "database" in msg:
        return {
            "root_cause":
            "Database Connection Pool Exhausted",
            "confidence": 92
        }

    elif "503" in msg:
        return {
            "root_cause":
            "Service Unavailable",
            "confidence": 95
        }

    elif "memory" in msg:
        return {
            "root_cause":
            "Memory Leak",
            "confidence": 88
        }

    return {
        "root_cause": "Unknown Issue",
        "confidence": 50
    }
