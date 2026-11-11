import logging
from services.app_logger import logger
from fastapi import FastAPI, HTTPException
from services.rca_service import analyze_incident
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from database import Base, engine
from db_models import Incident, Log, Report, Recommendation
from services.report_service import (
    create_new_report,
    get_reports,
    get_report_by_incident
)
from models.request_model import (
    IncidentCreate,
    RecommendationCreate,
    ReportCreate
)
from services.anomaly_service import detect_anomalies
from response_builder import success_response

from services.analysis_service import get_analysis
from services.alert_service import get_alert
from services.incident_service import (
    create_new_incident,
    get_all_incidents,
    get_incident_history
)
from services.log_service import (
    create_new_log,
    get_logs,
    get_logs_by_incident
)
from services.recommendation_service import (
    create_new_recommendation,
    get_recommendations
)
from services.report_service import (
    create_new_report,
    get_reports
)
from services.summary_service import get_summary
from fastapi import HTTPException

from services.rca_service import (
    analyze_incident
)


# -------------------------------------------------------------------
# Logging configuration
# -------------------------------------------------------------------

logging.basicConfig(
    filename="application.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)


# -------------------------------------------------------------------
# Create database tables
# -------------------------------------------------------------------

Base.metadata.create_all(bind=engine)


# -------------------------------------------------------------------
# FastAPI application
# -------------------------------------------------------------------

app = FastAPI(
    title="AI-Powered Root Cause Analysis API",
    description=(
        "FastAPI backend for logs, incidents, alerts, "
        "recommendations and RCA reports."
    ),
    version="1.0.0"
)


# -------------------------------------------------------------------
# CORS
# -------------------------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1|0\.0\.0\.0)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)


# -------------------------------------------------------------------
# Request models
# -------------------------------------------------------------------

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

    message: str = Field(
        min_length=1
    )


# -------------------------------------------------------------------
# Health endpoints
# -------------------------------------------------------------------

@app.get("/", tags=["Health"])
def home():
    logger.info("Home API called")

    return {
        "message": "AI Root Cause Analyzer Running"
    }


@app.get("/status", tags=["Health"])
def system_status():
    return {
        "system": "running",
        "rca_engine": "active",
        "database": "sqlite",
        "log_monitoring": "active"
    }


# -------------------------------------------------------------------
# Analysis endpoint
# -------------------------------------------------------------------

@app.get("/analyze", tags=["Analysis"])
def analyze():
    return success_response(
        get_analysis()
    )


# -------------------------------------------------------------------
# Incident endpoints
# -------------------------------------------------------------------

@app.get("/incidents", tags=["Incidents"])
def get_incidents():
    incidents = get_all_incidents()

    return success_response(
        {
            "incidents": incidents
        }
    )


@app.post(
    "/incidents",
    status_code=201,
    tags=["Incidents"]
)
def create_incident(
    incident: IncidentCreate
):
    created_incident = create_new_incident(
        incident.model_dump()
    )

    return success_response(
        {
            "message": "Incident created successfully",
            "incident": created_incident
        }
    )


@app.get(
    "/incidents/history",
    tags=["Incidents"]
)
def incident_history():
    return success_response(
        {
            "history": get_incident_history()
        }
    )


@app.get(
    "/incidents/{incident_id}/logs",
    tags=["Incidents"]
)
def get_incident_logs(
    incident_id: int
):
    logs = get_logs_by_incident(
        incident_id
    )

    return success_response(
        {
            "logs": logs
        }
    )

@app.post(
    "/incidents/{incident_id}/analyze",
    tags=["RCA"]
)
def analyze_incident_endpoint(
    incident_id: int
):
    logger.info(
    f"RCA started for incident {incident_id}"
)
    try:
        result = analyze_incident(
            incident_id
        )

        return success_response(result)

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error

# -------------------------------------------------------------------
# Incident summary endpoints
# -------------------------------------------------------------------

@app.get("/summary", tags=["Dashboard"])
def incident_summary():

    logger.info(
        "Summary API called"
    )

    incidents = get_all_incidents()

    severity_counts = {
        "critical": 0,
        "high": 0,
        "medium": 0,
        "low": 0
    }

    for incident in incidents:
        severity = str(
            incident.get("severity", "")
        ).lower()

        if severity in severity_counts:
            severity_counts[severity] += 1

    return {
        "total_incidents": len(incidents),
        "critical_severity": severity_counts["critical"],
        "high_severity": severity_counts["high"],
        "medium_severity": severity_counts["medium"],
        "low_severity": severity_counts["low"]
    }


@app.get("/severity", tags=["Dashboard"])
def severity_summary():
    incidents = get_all_incidents()

    result = {
        "critical": 0,
        "high": 0,
        "medium": 0,
        "low": 0
    }

    for incident in incidents:
        severity = str(
            incident.get("severity", "")
        ).lower()

        if severity in result:
            result[severity] += 1

    return result


# -------------------------------------------------------------------
# Log endpoints
# -------------------------------------------------------------------

@app.get("/logs", tags=["Logs"])
def read_logs():

    logger.info(
        "Logs API called"
    )

    return success_response(
        {
            "logs": get_logs()
        }
    )


@app.post(
    "/logs",
    status_code=201,
    tags=["Logs"]
)
def create_log(
    log: LogCreate
):
    created_log = create_new_log(
        log.model_dump()
    )

    return success_response(
        {
            "message": "Log created successfully",
            "log": created_log
        }
    )


@app.get("/log-summary", tags=["Logs"])
def log_summary():
    return success_response(
        get_summary()
    )


# -------------------------------------------------------------------
# Alert endpoints
# -------------------------------------------------------------------

@app.get("/alerts", tags=["Alerts"])
def alerts():
    return success_response(
        get_alert()
    )


# -------------------------------------------------------------------
# Recommendation endpoints
# -------------------------------------------------------------------

@app.get(
    "/recommendations",
    tags=["Recommendations"]
)
def recommendations():
    return success_response(
        {
            "recommendations": get_recommendations()
        }
    )


@app.post(
    "/recommendations",
    status_code=201,
    tags=["Recommendations"]
)
def create_recommendation(
    recommendation: RecommendationCreate
):
    created_recommendation = (
        create_new_recommendation(
            recommendation.model_dump()
        )
    )

    return success_response(
        {
            "message": (
                "Recommendation created successfully"
            ),
            "recommendation": created_recommendation
        }
    )


# -------------------------------------------------------------------
# Report endpoints
# -------------------------------------------------------------------

@app.get("/reports", tags=["Reports"])
def reports():
    return success_response(
        {
            "reports": get_reports()
        }
    )

@app.get(
    "/incidents/{incident_id}/report",
    tags=["RCA"]
)
def get_incident_report(
    incident_id: int
):
    report = get_report_by_incident(
        incident_id
    )

    if report is None:
        raise HTTPException(
            status_code=404,
            detail=(
                "No RCA report exists "
                "for this incident"
            )
        )

    return success_response(
        {
            "report": report
        }
    )


@app.post(
    "/reports",
    status_code=201,
    tags=["Reports"]
)
def create_report(
    report: ReportCreate
):
    created_report = create_new_report(
        report.model_dump()
    )

    return success_response(
        {
            "message": "Report created successfully",
            "report": created_report
        }
    )

@app.post(
    "/anomalies/detect",
    tags=["Anomaly Detection"]
)
def run_anomaly_detection():

    logger.warning(
        "Anomaly detection started"
    )

    result = detect_anomalies()

    logger.warning(
        "Anomaly detection completed"
    )

    return success_response(
        result
    )



@app.get("/dashboard", tags=["Dashboard"])
def dashboard():
    incidents = get_all_incidents()
    logs = get_logs()
    reports = get_reports()
    recommendations = get_recommendations()

    severity_counts = {
        "critical": 0,
        "high": 0,
        "medium": 0,
        "low": 0
    }

    for incident in incidents:
        severity = str(
            incident.get("severity", "")
        ).lower()

        if severity in severity_counts:
            severity_counts[severity] += 1

    summary_data = {
        "total_incidents": len(incidents),
        "total_logs": len(logs),
        "total_reports": len(reports),
        "total_recommendations": len(
            recommendations
        ),
        "critical_severity": (
            severity_counts["critical"]
        ),
        "high_severity": severity_counts["high"],
        "medium_severity": (
            severity_counts["medium"]
        ),
        "low_severity": severity_counts["low"]
    }

    return success_response(
        {
            "summary": summary_data,
            "severity": severity_counts,
            "status": {
                "system": "running",
                "rca_engine": "active",
                "database": "sqlite",
                "log_monitoring": "active"
            },
            "alerts": get_alert(),
            "incidents": incidents,
            "recommendations": recommendations,
            "reports": reports,
            "logs": logs
        }
    )


# -------------------------------------------------------------------
# Development route display
# -------------------------------------------------------------------

logger.info("Registered API routes:")

for route in app.routes:
    methods = ", ".join(
        sorted(route.methods or [])
    )

    logger.info(
        "%s %s",
        methods,
        route.path
    )









