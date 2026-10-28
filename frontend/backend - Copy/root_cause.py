def detect_root_cause(log_content):

    if "Database Connection Failed" in log_content:
        return "Database Issue"

    elif "Memory Usage High" in log_content:
        return "Memory Issue"

    elif "Service Timeout" in log_content:
        return "Network Issue"

    return "Unknown Root Cause"