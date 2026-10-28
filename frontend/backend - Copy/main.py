from summary_manager import get_log_summary
from services.analysis_service import get_analysis
from fastapi import FastAPI
from rca import analyze_log
from services.incident_service import (
    get_all_incidents,
    create_new_incident,
    get_incident_history
)
import logging
from services.alert_service import get_alert
from services.report_service import get_report
from response_builder import success_response
from services.summary_service import get_summary
from services.history_service import get_history
logging.basicConfig(
    filename="../logs/application.log",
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


@app.get("/payment")
def payment_service():

    logging.info("Payment Service Started")

    logging.error("Memory Usage High")

    return {
        "service": "payment",
        "status": "failed"
    }

@app.get("/analyze")
def analyze():

    return success_response(
        get_analysis()
    )


@app.get("/user")
def user_service():

    logging.info("User Service Started")

    logging.error("Service Timeout")

    return {
        "service": "user",
        "status": "failed"
    }

@app.get("/order")
def order_service():

    logging.info("Order Service Started")

    logging.error("Memory Usage High")

    return {
        "service": "order",
        "status": "failed"
    }

@app.get("/summary")
def summary():

    return {
        "total_services": 3,
        "total_incidents": 3,
        "high_severity": 2,
        "medium_severity": 1
    }

@app.get("/severity")
def severity():

    return {
        "high": 2,
        "medium": 1,
        "low": 0
    }

@app.get("/status")
def status():

    return {
        "system": "running",
        "rca_engine": "active",
        "log_monitoring": "active"
    }

@app.get("/incidents")
def incidents():

    return success_response(
        {
            "incidents": get_all_incidents()
        }
    )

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

@app.get("/create-incident")
def create_incident():

    return success_response(
        create_new_incident()
    )

@app.get("/incidents/history")
def incident_history():

    return success_response(
        {
            "history": get_history()
        }
    )