from datetime import datetime
from alert_manager import generate_alert


def generate_report():

    alert = generate_alert()

    return {
        "generated_at": str(datetime.now()),
        "alert": alert["alert"],
        "severity": alert["severity"],
        "root_cause": alert["root_cause"],
        "recommendations": alert["recommendations"]
    }