def detect_anomaly(log_content):

    error_count = log_content.count("ERROR")

    if error_count >= 3:
        return True

    return False