from models.incident import Incident
from rca import analyze_log
from config import DEFAULT_SEVERITY


def create_incident():

    analysis = analyze_log()

    return Incident(
        service="payment",
        root_cause=analysis["root_cause"],
        severity=DEFAULT_SEVERITY
    )