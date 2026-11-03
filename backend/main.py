from dbm import sqlite3

from models.request_model import IncidentCreate,ReportCreate, RecommendationCreate
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI
from pydantic import BaseModel, Field
import logging

from database import Base, engine, get_db
import models

from response_builder import success_response

from services.analysis_service import get_analysis
from services.incident_service import (
    get_all_incidents,
    create_new_incident,
    get_incident_history,
    serialize_incident
)
from services.alert_service import get_alert
from services.report_service import create_new_report, get_reports
from services.summary_service import get_summary
from services.log_service import create_new_log, get_logs, get_logs_by_incident
from services.recommendation_service import (
    get_recommendations,
    create_new_recommendation
)
from sqlalchemy import select
from database import SessionLocal
from db_models import Incident
from db_models import Log
from services.log_service import serialize_log

logging.basicConfig(
    filename="application.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

app = FastAPI()

Base.metadata.create_all(bind=engine)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class LogCreate(BaseModel):
    incident_id: int | None = None
    service_name: str = Field(
        min_length=1,
        max_length=100
    )
    severity: str = Field(
        min_length=1,
        max_length=20
    )
    status_code: int | None = None
    latency_ms: float | None = Field(
        default=None,
        ge=0
    )
    cpu_usage: float | None = Field(
        default=None,
        ge=0,
        le=100
    )
    memory_usage: float | None = Field(
        default=None,
        ge=0,
        le=100
    )
    message: str = Field(min_length=1)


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

    return success_response(
        {
            "incidents": get_all_incidents()
        }
    )

@app.get("/logs/{incident_id}")
def get_incident_logs(
    incident_id: int
):

    return {
        "success": True,
        "data": {
            "logs": get_logs_by_incident(
                incident_id
            )
        }
    }

@app.post("/incidents")
def create_incident(incident: IncidentCreate):

    return {
        "success": True,
        "message": "Incident created successfully",
        "data": create_new_incident(incident)
    }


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
        i for i in incidents
        if str(i.get("severity", "")).lower() == "high"
    ])

    medium = len([
        i for i in incidents
        if str(i.get("severity", "")).lower() == "medium"
    ])

    low = len([
        i for i in incidents
        if str(i.get("severity", "")).lower() == "low"
    ])

    critical = len([
        i for i in incidents
        if str(i.get("severity", "")).lower() == "critical"
    ])

    return {
        "total_incidents": len(incidents),
        "critical_severity": critical,
        "high_severity": high,
        "medium_severity": medium,
        "low_severity": low
    }


@app.get("/severity")
def severity():

    incidents = get_all_incidents()

    return {
        "critical": len([
            i for i in incidents
            if str(i.get("severity", "")).lower() == "critical"
        ]),
        "high": len([
            i for i in incidents
            if str(i.get("severity", "")).lower() == "high"
        ]),
        "medium": len([
            i for i in incidents
            if str(i.get("severity", "")).lower() == "medium"
        ]),
        "low": len([
            i for i in incidents
            if str(i.get("severity", "")).lower() == "low"
        ])
    }


@app.get("/status")
def status():

    return {
        "system": "running",
        "rca_engine": "active",
        "database": "sqlite",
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

@app.get("/logs")
def logs():

    return success_response(
        {
            "logs": get_logs()
        }
    )



@app.get("/logs/{incident_id}")
def get_incident_logs(
    incident_id: int
):

    db = SessionLocal()

    try:

        logs = db.scalars(
            select(Log).where(
                Log.incident_id == incident_id
            )
        ).all()

        return {
            "success": True,
            "data": {
                "logs": [
                    serialize_log(log)
                    for log in logs
                ]
            }
        }

    finally:
        db.close()

@app.post("/logs")
def create_log(
    log: LogCreate
):

    return {
        "success": True,
        "message": "Log created successfully",
        "data": create_new_log(log)
    }

@app.get("/recommendations")
def recommendations():

    return {
        "recommendations": get_recommendations()
    }


@app.post("/recommendations")
def create_recommendation(
    recommendation: RecommendationCreate
):

    return {
        "success": True,
        "message": "Recommendation created successfully",
        "data": create_new_recommendation(
            recommendation
        )
    }
@app.get("/reports")
def report():

    return success_response(
        {
            "reports": get_reports()
        }
    )

@app.post("/reports")
def create_report(
    report: ReportCreate
):

    return {
        "success": True,
        "message": "Report created successfully",
        "data": create_new_report(
            report
        )
    }

@app.get("/dashboard")
def dashboard():

    return {
        "summary": summary(),
        "severity": severity(),
        "status": status(),
        "alerts": get_alert(),
        "incidents": get_all_incidents(),
        "recommendations": get_recommendations(),
        "reports": get_reports(),
        "logs": get_logs()
    }


print("\nREGISTERED ROUTES:")
for route in app.routes:
    print(route.path)










