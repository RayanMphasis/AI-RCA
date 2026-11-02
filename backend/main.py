from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI
from pydantic import BaseModel, Field
import logging

from database import Base, engine
import models

from response_builder import success_response

from services.analysis_service import get_analysis
from services.incident_service import (
    get_all_incidents,
    create_new_incident,
    get_incident_history
)
from services.alert_service import get_alert
from services.report_service import get_reports
from services.summary_service import get_summary
from services.log_service import get_logs, create_log
from services.log_service import get_logs
from services.recommendation_service import get_recommendations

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

@app.post("/logs", status_code=201)
def add_log(log: LogCreate):
    created_log = create_log(
        log.model_dump()
    )

    return success_response(
        {
            "log": created_log
        }
    )

@app.get("/recommendations")
def recommendations():


@app.get("/recommendations")
def recommendations():

    return {
        "recommendations": get_recommendations()
    }


@app.get("/reports")
def report():

    return success_response(
        {
            "reports": get_reports()
        }
    )


print("\nREGISTERED ROUTES:")
for route in app.routes:
    print(route.path)