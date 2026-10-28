from services.log_service import get_logs
from root_cause import detect_root_cause
from anomaly_detector import detect_anomaly


def analyze_log():

    logs = get_logs()

    return {
        "root_cause": detect_root_cause(logs),
        "anomaly_detected": detect_anomaly(logs)
    }