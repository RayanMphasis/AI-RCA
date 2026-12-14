import logging
import time
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from sqlalchemy import text

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from database import SessionLocal, engine, init_db
from auth import router as auth_router
from db_models import Alert, Log, Report

from services.app_logger import logger, log_event, log_api_activity

from services.rca_service import (
    analyze_incident,
    analyze_latest_error_log,
    analyze_log_by_id
)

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

from services.summary_service import get_summary


# --------------------------------------------------
# ENVIRONMENT CONFIGURATION
# --------------------------------------------------

load_dotenv()


# --------------------------------------------------
# FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="AI-Powered Root Cause Analysis API",
    description=(
        "FastAPI backend for logs, incidents, alerts, "
        "recommendations and RCA reports."
    ),
    version="1.0.0"
)

app.include_router(auth_router)


# --------------------------------------------------
# APPLICATION STARTUP
# --------------------------------------------------

@app.on_event("startup")
def startup_event():

    init_db()

    log_event(
        "INFO",
        "APPLICATION_STARTED",
        "AI-RCA backend startup completed",
        service_name="AI-RCA Backend"
    )


# --------------------------------------------------
# API REQUEST LOGGING MIDDLEWARE
# --------------------------------------------------

@app.middleware("http")
async def capture_api_activity(request, call_next):

    started = time.perf_counter()

    try:

        response = await call_next(request)

        duration_ms = (time.perf_counter() - started) * 1000

        if not request.url.path.startswith(
            ("/favicon", "/static/")
        ):

            log_api_activity(
                request.method,
                request.url.path,
                response.status_code,
                duration_ms
            )

        return response

    except Exception:

        duration_ms = (time.perf_counter() - started) * 1000

        log_event(
            "ERROR",
            "HTTP_REQUEST_EXCEPTION",
            "Unhandled exception while processing HTTP request",
            service_name="AI-RCA Backend",
            event_type="api_activity",
            method=request.method,
            path=request.url.path,
            latency_ms=round(duration_ms, 2)
        )

        raise


# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=(
        r"(https?://(localhost|127\.0\.0\.1|0\.0\.0\.0)(:\d+)?|null)$"
    ),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)


# --------------------------------------------------
# REQUEST MODELS
# --------------------------------------------------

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


# --------------------------------------------------
# HEALTH ENDPOINTS
# --------------------------------------------------

@app.get("/", tags=["Health"])
def home():

    return {
        "message": "AI Root Cause Analyzer Running"
    }


@app.get("/status", tags=["Health"])
def system_status():

    return {
        "system": "running",
        "rca_engine": "active",
        "database": engine.dialect.name,
        "log_monitoring": "active"
    }


# --------------------------------------------------
# ANALYSIS ENDPOINT
# --------------------------------------------------

@app.get("/analyze", tags=["Analysis"])
def analyze():

    return success_response(
        get_analysis()
    )


# --------------------------------------------------
# INCIDENT ENDPOINTS
# --------------------------------------------------

@app.get("/incidents", tags=["Incidents"])
def get_incidents():

    incidents = get_all_incidents()

    return success_response({
        "incidents": incidents
    })


@app.post(
    "/incidents",
    status_code=201,
    tags=["Incidents"]
)
def create_incident(incident: IncidentCreate):

    created_incident = create_new_incident(
        incident.model_dump()
    )

    log_event(
        "INFO",
        "INCIDENT_CREATED",
        "Incident created successfully",
        service_name="Incident Service",
        incident_id=created_incident.get("id")
    )

    return success_response({
        "message": "Incident created successfully",
        "incident": created_incident
    })


@app.get(
    "/incidents/history",
    tags=["Incidents"]
)
def incident_history():

    return success_response({
        "history": get_incident_history()
    })


@app.get(
    "/incidents/{incident_id}/logs",
    tags=["Incidents"]
)
def get_incident_logs(incident_id: int):

    logs = get_logs_by_incident(incident_id)

    return success_response({
        "logs": logs
    })


@app.post(
    "/incidents/{incident_id}/analyze",
    tags=["RCA"]
)
def analyze_incident_endpoint(incident_id: int):

    log_event(
        "INFO",
        "RCA_STARTED",
        "Root cause analysis started",
        service_name="RCA Engine",
        incident_id=incident_id
    )

    try:

        result = analyze_incident(incident_id)

        log_event(
            "INFO",
            "RCA_COMPLETED",
            "Root cause analysis completed",
            service_name="RCA Engine",
            incident_id=incident_id
        )

        return success_response(result)

    except ValueError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error)
        ) from error

    except Exception:

        logger.exception(
            "RCA failed for incident ID %s",
            incident_id
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to complete root cause analysis"
        )


# --------------------------------------------------
# INCIDENT SUMMARY ENDPOINTS
# --------------------------------------------------

@app.get("/summary", tags=["Dashboard"])
def incident_summary():

    log_event(
        "INFO",
        "SUMMARY_REQUESTED",
        "Incident summary requested",
        service_name="Dashboard Service"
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


# --------------------------------------------------
# LOG ENDPOINTS
# --------------------------------------------------

@app.get("/logs", tags=["Logs"])
def read_logs(
    limit: int | None = Query(None, ge=1, le=30000)
):

    return success_response({
        "logs": get_logs(limit=limit)
    })


@app.post(
    "/logs",
    status_code=201,
    tags=["Logs"]
)
def create_log(log: LogCreate):

    created_log = create_new_log(
        log.model_dump()
    )

    log_event(
        str(created_log.get("severity", "INFO")).upper(),
        "APPLICATION_LOG_INGESTED",
        created_log.get(
            "message",
            "Application log accepted"
        ),
        service_name=created_log.get(
            "service_name",
            "AI-RCA Backend"
        ),
        log_id=created_log.get("id"),
        status_code=created_log.get("status_code")
    )

    try:

        severity = str(
            created_log.get("severity", "")
        ).upper()

        status_code = (
            created_log.get("status_code") or 0
        )

        incident_id = created_log.get("incident_id")

        # Preserve automatic RCA triggering.
        if (
            incident_id
            and (
                severity in {
                    "ERROR",
                    "CRITICAL",
                    "HIGH"
                }
                or status_code >= 500
            )
        ):

            log_event(
                "INFO",
                "AUTO_RCA_STARTED",
                "Automatic RCA triggered for incoming log",
                service_name="RCA Engine",
                incident_id=incident_id,
                log_id=created_log.get("id")
            )

            result = analyze_incident(incident_id)

            report_id = (
                result.get("report", {}).get("id")
            )

            log_event(
                "INFO",
                "AUTO_RCA_COMPLETED",
                "Automatic RCA completed successfully",
                service_name="RCA Engine",
                incident_id=incident_id,
                analysis_source=result.get("analysis_source"),
                report_id=report_id
            )

    except Exception:

        logger.exception(
            "Automatic RCA generation failed for log ID %s",
            created_log.get("id")
        )

    return success_response({
        "message": "Log created successfully",
        "log": created_log
    })


@app.get("/log-summary", tags=["Logs"])
def log_summary():

    return success_response(
        get_summary()
    )


# --------------------------------------------------
# ALERT ENDPOINTS
# --------------------------------------------------

@app.get("/alerts/database", tags=["Alerts"])
def get_database_alerts():

    db = SessionLocal()

    try:

        alerts = (
            db.query(Alert)
            .order_by(Alert.created_at.desc())
            .all()
        )

        result = []

        for alert in alerts:

            result.append({
                "id": alert.id,
                "log_id": alert.log_id,
                "title": (
                    f"{alert.severity} Alert - "
                    f"{alert.service_name}"
                ),
                "severity": alert.severity,
                "message": alert.message,
                "status": alert.status,
                "email_status": alert.email_status,
                "teams_status": alert.teams_status,
                "ntfy_status": alert.ntfy_status,
                "ntfy_attempts": alert.ntfy_attempts,
                "ntfy_error": alert.ntfy_error,
                "created_at": (
                    alert.created_at.isoformat()
                    if alert.created_at else None
                )
            })

        return success_response(result)

    except Exception:

        db.rollback()

        logger.exception(
            "Failed to fetch database alerts"
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to fetch alerts"
        )

    finally:
        db.close()


# --------------------------------------------------
# ALERT MANAGEMENT ENDPOINTS
# --------------------------------------------------

@app.patch(
    "/alerts/{alert_id}/acknowledge",
    tags=["Alerts"]
)
def acknowledge_alert(alert_id: int):

    db = SessionLocal()

    try:

        alert = (
            db.query(Alert)
            .filter(Alert.id == alert_id)
            .first()
        )

        if alert is None:

            raise HTTPException(
                status_code=404,
                detail="Alert not found"
            )

        if alert.status == "RESOLVED":

            raise HTTPException(
                status_code=400,
                detail="Resolved alert cannot be acknowledged"
            )

        if alert.status == "NEW":

            alert.status = "ACKNOWLEDGED"
            alert.acknowledged_at = datetime.now()

            db.commit()
            db.refresh(alert)

            log_event(
                "INFO",
                "ALERT_ACKNOWLEDGED",
                "Alert acknowledged successfully",
                service_name="Alert Service",
                alert_id=alert_id
            )

        return success_response({
            "id": alert.id,
            "status": alert.status,
            "message": "Alert acknowledged successfully"
        })

    except Exception:

        db.rollback()
        raise

    finally:
        db.close()


@app.patch(
    "/alerts/{alert_id}/resolve",
    tags=["Alerts"]
)
def resolve_alert(alert_id: int):

    db = SessionLocal()

    try:

        alert = (
            db.query(Alert)
            .filter(Alert.id == alert_id)
            .first()
        )

        if alert is None:

            raise HTTPException(
                status_code=404,
                detail="Alert not found"
            )

        if alert.status != "RESOLVED":

            alert.status = "RESOLVED"
            alert.resolved_at = datetime.now()

            db.commit()
            db.refresh(alert)

            log_event(
                "INFO",
                "ALERT_RESOLVED",
                "Alert resolved successfully",
                service_name="Alert Service",
                alert_id=alert_id
            )

        return success_response({
            "id": alert.id,
            "status": alert.status,
            "message": "Alert resolved successfully"
        })

    except Exception:

        db.rollback()
        raise

    finally:
        db.close()


# --------------------------------------------------
# RECOMMENDATION ENDPOINTS
# --------------------------------------------------

@app.get(
    "/recommendations",
    tags=["Recommendations"]
)
def recommendations():

    return success_response({
        "recommendations": get_recommendations()
    })


@app.post(
    "/recommendations",
    status_code=201,
    tags=["Recommendations"]
)
def create_recommendation(
    recommendation: RecommendationCreate
):

    created_recommendation = create_new_recommendation(
        recommendation.model_dump()
    )

    return success_response({
        "message": "Recommendation created successfully",
        "recommendation": created_recommendation
    })


# --------------------------------------------------
# REPORT ENDPOINTS
# --------------------------------------------------

@app.get(
    "/reports",
    tags=["Reports"]
)
def reports():

    return success_response({
        "reports": get_reports()
    })


@app.post(
    "/reports",
    status_code=201,
    tags=["Reports"]
)
def create_report(report: ReportCreate):

    created_report = create_new_report(
        report.model_dump()
    )

    return success_response({
        "message": "Report created successfully",
        "report": created_report
    })


@app.post(
    "/reports/generate/{log_id}",
    tags=["Reports"]
)
def generate_report_from_log(log_id: int):

    try:

        result = analyze_log_by_id(log_id)

        log_event(
            "INFO",
            "RCA_REPORT_GENERATED",
            "RCA report generated successfully",
            service_name="Report Service",
            log_id=log_id,
            report_id=result.get("report", {}).get("id")
        )

        return success_response({
            "message": result["message"],
            "analysis_source": result["analysis_source"],
            "logs_analyzed": result["logs_analyzed"],
            "log": result["log"],
            "report": result["report"]
        })

    except ValueError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error)
        )

    except Exception:

        logger.exception(
            "Report generation failed for log ID %s",
            log_id
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to generate RCA report"
        )


# --------------------------------------------------
# ANOMALY DETECTION ENDPOINT
# --------------------------------------------------

@app.post(
    "/anomalies/detect",
    tags=["Anomaly Detection"]
)
def run_anomaly_detection():

    log_event(
        "INFO",
        "ANOMALY_DETECTION_STARTED",
        "Anomaly detection started",
        service_name="Anomaly Detection Service"
    )

    try:

        result = detect_anomalies()

        log_event(
            "INFO",
            "ANOMALY_DETECTION_COMPLETED",
            "Anomaly detection completed",
            service_name="Anomaly Detection Service"
        )

    except Exception:

        logger.exception(
            "Anomaly detection failed"
        )

        log_event(
            "ERROR",
            "ANOMALY_DETECTION_FAILED",
            "Anomaly detection failed",
            service_name="Anomaly Detection Service"
        )

        raise

    return success_response(result)


# --------------------------------------------------
# DASHBOARD ENDPOINT
# --------------------------------------------------

@app.get("/dashboard", tags=["Dashboard"])
def dashboard():

    incidents = get_all_incidents()
    logs = get_logs()
    reports = get_reports()
    recommendations = get_recommendations()

    # Count incident severity.
    incident_counts = {
        "critical": 0,
        "high": 0,
        "medium": 0,
        "low": 0
    }

    for incident in incidents:

        severity = str(
            incident.get("severity", "")
        ).strip().lower()

        if severity in incident_counts:
            incident_counts[severity] += 1

    # Count actual log severity.
    log_counts = {
        "error": 0,
        "warning": 0,
        "info": 0,
        "critical": 0
    }

    for log in logs:

        if isinstance(log, dict):

            level = log.get(
                "level",
                log.get(
                    "severity",
                    log.get("log_level", "")
                )
            )

        else:

            level = getattr(
                log,
                "level",
                getattr(
                    log,
                    "severity",
                    getattr(log, "log_level", "")
                )
            )

        level = str(level).strip().upper()

        if level == "ERROR":
            log_counts["error"] += 1

        elif level == "CRITICAL":
            log_counts["critical"] += 1

        elif level in ("WARNING", "WARN"):
            log_counts["warning"] += 1

        elif level == "INFO":
            log_counts["info"] += 1

    summary_data = {
        "total_incidents": len(incidents),
        "total_logs": len(logs),
        "total_reports": len(reports),
        "total_recommendations": len(recommendations),

        "total_errors": (
            log_counts["error"] +
            log_counts["critical"]
        ),

        "total_warnings": log_counts["warning"],
        "total_info": log_counts["info"],

        "critical_severity": incident_counts["critical"],
        "high_severity": incident_counts["high"],
        "medium_severity": incident_counts["medium"],
        "low_severity": incident_counts["low"]
    }

    return success_response({
        "summary": summary_data,
        "severity": incident_counts,
        "log_severity": log_counts,

        "status": {
            "system": "running",
            "rca_engine": "active",
            "database": engine.dialect.name,
            "log_monitoring": "active"
        },

        "alerts": get_alert(),
        "incidents": incidents,
        "recommendations": recommendations,
        "reports": reports,
        "logs": logs
    })


# --------------------------------------------------
# LOG FREQUENCY ANALYTICS
# --------------------------------------------------

@app.get(
    "/analytics/log-frequency",
    tags=["Analytics"]
)
def log_frequency(
    tz_offset_minutes: int = Query(
        0,
        ge=-840,
        le=840,
        description=(
            "Viewer's offset from UTC in minutes, as returned by "
            "JavaScript's Date.getTimezoneOffset() (e.g. -330 for IST). "
            "Used so 'today' and the peak hour follow the viewer's local day."
        )
    )
):

    # Log timestamps are stored as naive UTC.
    local_delta = timedelta(
        minutes=-tz_offset_minutes
    )

    now_utc = datetime.now(
        timezone.utc
    ).replace(tzinfo=None)

    local_midnight = (
        now_utc + local_delta
    ).replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0
    )

    day_start_utc = local_midnight - local_delta

    db = SessionLocal()

    try:

        today_logs = db.execute(
            text(
                "SELECT COUNT(*) FROM logs "
                "WHERE timestamp >= :start"
            ),
            {"start": day_start_utc}
        ).scalar()

        last_hour_logs = db.execute(
            text(
                "SELECT COUNT(*) FROM logs "
                "WHERE timestamp >= :start"
            ),
            {
                "start": now_utc - timedelta(hours=1)
            }
        ).scalar()

        # Busiest hour of day in the viewer's local time.
        def busiest_hour(start=None):

            where = (
                "WHERE timestamp >= :start"
                if start is not None
                else ""
            )

            return db.execute(
                text(f"""
                    SELECT
                        HOUR(
                            DATE_ADD(
                                timestamp,
                                INTERVAL :shift MINUTE
                            )
                        ) AS hour,
                        COUNT(*) AS total_logs
                    FROM logs
                    {where}
                    GROUP BY hour
                    ORDER BY total_logs DESC, hour DESC
                    LIMIT 1
                """),
                {
                    "shift": -tz_offset_minutes,
                    "start": start
                }
            ).fetchone()

        peak_hour = busiest_hour(day_start_utc)
        all_time_peak = busiest_hour()

        last_log_at = db.execute(
            text(
                "SELECT MAX(timestamp) FROM logs"
            )
        ).scalar()

        return {
            "today_logs": today_logs or 0,
            "last_hour_logs": last_hour_logs or 0,

            "peak_hour": (
                peak_hour.hour if peak_hour else None
            ),

            "peak_count": (
                peak_hour.total_logs if peak_hour else 0
            ),

            "all_time_peak_hour": (
                all_time_peak.hour
                if all_time_peak else None
            ),

            "all_time_peak_count": (
                all_time_peak.total_logs
                if all_time_peak else 0
            ),

            "last_log_at": (
                last_log_at.replace(
                    tzinfo=timezone.utc
                ).isoformat()
                if last_log_at else None
            ),

            "server_time": (
                now_utc.replace(
                    tzinfo=timezone.utc
                ).isoformat()
            )
        }

    finally:
        db.close()


# --------------------------------------------------
# LATEST ERROR LOG WITH RCA
# --------------------------------------------------

@app.get("/logs/latest-error")
def get_latest_error_log():

    """
    Return the latest ERROR/CRITICAL log with its RCA.

    Checks past reports first for matching evidence.
    Otherwise, performs fresh RCA and saves the result.
    """

    try:

        result = analyze_latest_error_log()

    except Exception:

        logger.exception(
            "Latest error RCA failed"
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to analyze the latest error log"
        )

    if result is None:

        return {
            "message": "No ERROR or CRITICAL logs found"
        }

    return result