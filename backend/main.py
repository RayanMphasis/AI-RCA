from fastapi import FastAPI
import logging

from response_builder import success_response

from services.analysis_service import get_analysis
from services.incident_service import (
    get_all_incidents,
    create_new_incident,
    get_incident_history
)
from services.alert_service import get_alert
from services.report_service import get_report
from services.summary_service import get_summary

logging.basicConfig(
    filename="application.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

app = FastAPI()


@app.get("/")
def home():

    logging.info("Home API called")

    return {
        "message": "AI Root Cause Analyzer Running"
    }


@app.get("/analyze")
def analyze():

    return success_response(
        get_analysis()
    )


@app.get("/incidents")
def incidents():

    incidents_data = get_all_incidents()

    return success_response(
        {
            "incidents": incidents_data
        }
    )


@app.get("/create-incident")
def create_incident():

    return success_response(
        create_new_incident()
    )


@app.get("/incidents/history")
def incident_history():

    return success_response(
        {
            "history": get_incident_history()
        }
    )


@app.get("/summary")
def summary():

    incidents = get_all_incidents()

    high = len([
        incident
        for incident in incidents
        if str(
            incident.get("severity", "")
        ).lower() == "high"
    ])

    medium = len([
        incident
        for incident in incidents
        if str(
            incident.get("severity", "")
        ).lower() == "medium"
    ])

    low = len([
        incident
        for incident in incidents
        if str(
            incident.get("severity", "")
        ).lower() == "low"
    ])

    return {
        "total_incidents": len(incidents),
        "high_severity": high,
        "medium_severity": medium,
        "low_severity": low
    }


@app.get("/severity")
def severity():

    incidents = get_all_incidents()

    high = len([
        incident
        for incident in incidents
        if str(
            incident.get("severity", "")
        ).lower() == "high"
    ])

    medium = len([
        incident
        for incident in incidents
        if str(
            incident.get("severity", "")
        ).lower() == "medium"
    ])

    low = len([
        incident
        for incident in incidents
        if str(
            incident.get("severity", "")
        ).lower() == "low"
    ])

    return {
        "high": high,
        "medium": medium,
        "low": low
    }


@app.get("/status")
def status():

    return {
        "system": "running",
        "rca_engine": "active",
        "database": "supabase",
        "log_monitoring": "active"
    }


@app.get("/log-summary")
def log_summary():

    return success_response(
        get_summary()
    )


@app.get("/alerts")
def alerts():

    return success_response(
        get_alert()
    )


@app.get("/report")
def report():

    return success_response(
        get_report()
    )