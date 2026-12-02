import logging
from datetime import datetime
from dotenv import load_dotenv
from sqlalchemy import text
from rapidfuzz import fuzz

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from database import SessionLocal, engine, init_db
from db_models import Alert, Log, Report

from services.app_logger import logger
from services.rca_service import analyze_incident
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


load_dotenv()

# -------------------------------------------------------------------
# Logging configuration
# -------------------------------------------------------------------

logger = logging.getLogger("AI-RCA")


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


@app.on_event("startup")
def startup_event():
    init_db()


# -------------------------------------------------------------------
# CORS
# -------------------------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"(https?://(localhost|127\.0\.0\.1|0\.0\.0\.0)(:\d+)?|null)$",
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
        "database": engine.dialect.name,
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
def read_logs(
    limit: int | None = Query(None, ge=1, le=10000)
):
    logger.info(
        "Logs API called"
    )

    return success_response(
        {
            "logs": get_logs(limit=limit)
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

    try:
        severity = str(
            created_log.get(
                "severity",
                ""
            )
        ).upper()

        status_code = (
            created_log.get(
                "status_code"
            ) or 0
        )

        incident_id = (
            created_log.get(
                "incident_id"
            )
        )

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
            logger.info(
                f"Auto-triggering RCA for "
                f"incident {incident_id}"
            )

            result = analyze_incident(
                incident_id
            )

            logger.info(
                f"Auto RCA completed for "
                f"incident {incident_id}"
            )

            logger.info(
                f"Analysis Source: "
                f"{result.get('analysis_source')}"
            )

            logger.info(
                f"Report ID: "
                f"{result.get('report', {}).get('id')}"
            )

            logger.info(
                "Auto RCA Result | "
                f"Incident={incident_id} | "
                f"Source={result.get('analysis_source')} | "
                f"ReportID={result.get('report', {}).get('id')}"
            )

    except Exception:
        logger.exception(
            "Automatic RCA generation failed"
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

@app.get("/alerts/database", tags=["Alerts"])
def get_database_alerts():
    db = SessionLocal()

    try:
        alerts = (
            db.query(Alert)
            .order_by(Alert.created_at.desc())
            .limit(60)
            .all()
        )

        result = []

        for alert in alerts:
            result.append({
                "id": alert.id,
                "log_id": alert.log_id,
                "title": f"{alert.severity} Alert - {alert.service_name}",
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

    finally:
        db.close()


# -------------------------------------------------------------------
# Alert management endpoints
# -------------------------------------------------------------------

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

@app.get(
    "/reports",
    tags=["Reports"]
)
def reports():
    return success_response(
        {
            "reports": get_reports()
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
    "/reports/generate/{log_id}",
    tags=["Reports"]
)
def generate_report_from_log(
    log_id: int
):
    db = SessionLocal()

    try:
        log = db.get(Log, log_id)

        if log is None:
            raise HTTPException(
                status_code=404,
                detail=f"Log {log_id} not found"
            )

        root_cause = (
            f"Potential issue detected in {log.service_name}"
        )

        recommendation = (
            f"Review logs, metrics, and dependencies related to {log.service_name}"
        )

        confidence_score = 0.80

        if (
            log.latency_ms is not None
            and log.latency_ms > 1000
        ):
            root_cause = (
                "High application latency detected"
            )

            recommendation = (
                "Investigate slow database queries, service bottlenecks, and timeout settings."
            )

            confidence_score = 0.90

        report = Report(
            log_id=log.id,
            incident_id=log.incident_id,
            alert=log.message,
            severity=log.severity,
            root_cause=root_cause,
            recommendation=recommendation,
            confidence_score=confidence_score,
            model_name="log-based-generator"
        )

        db.add(report)
        db.commit()
        db.refresh(report)

        return success_response(
            {
                "message": "Report generated successfully",
                "report_id": report.id,
                "log_id": log_id
            }
        )

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


# -------------------------------------------------------------------
# Anomaly detection endpoint
# -------------------------------------------------------------------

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


# -------------------------------------------------------------------
# Dashboard endpoint
# -------------------------------------------------------------------

@app.get("/dashboard", tags=["Dashboard"])
def dashboard():
    incidents = get_all_incidents()
    logs = get_logs()
    reports = get_reports()
    recommendations = get_recommendations()

    # Count incident severity separately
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

    # Count actual log severity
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
            log_counts["error"] + log_counts["critical"]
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


# -------------------------------------------------------------------
# Log Frequency Analytics
# -------------------------------------------------------------------

@app.get("/analytics/log-frequency", tags=["Analytics"])
def log_frequency():

    db = SessionLocal()

    try:

        today_logs = db.execute(text("""
            SELECT COUNT(*)
            FROM logs
            WHERE DATE(timestamp) = CURDATE()
        """)).scalar()

        last_hour_logs = db.execute(text("""
            SELECT COUNT(*)
            FROM logs
            WHERE timestamp >= NOW() - INTERVAL 1 HOUR
        """)).scalar()

        peak_hour = db.execute(text("""
            SELECT
                HOUR(timestamp) AS hour,
                COUNT(*) AS total_logs
            FROM logs
            GROUP BY HOUR(timestamp)
            ORDER BY total_logs DESC
            LIMIT 1
        """)).fetchone()

        return {
            "today_logs": today_logs,
            "last_hour_logs": last_hour_logs,
            "peak_hour": peak_hour.hour if peak_hour else None,
            "peak_count": peak_hour.total_logs if peak_hour else 0
        }

    finally:
        db.close()

# -------------------------------------------------------------------
# Latest Error Log
# -------------------------------------------------------------------

@app.get("/logs/latest-error")
def get_latest_error_log():

    db = SessionLocal()

    try:

        latest_log = db.execute(text("""
            SELECT
                id,
                severity,
                service_name,
                message,
                timestamp
            FROM logs
            WHERE severity IN ('ERROR', 'CRITICAL')
            ORDER BY timestamp DESC
            LIMIT 1
        """)).fetchone()

        if not latest_log:
            return {
                "message": "No ERROR or CRITICAL logs found"
            }

        message = str(latest_log.message).lower()
        reports = db.execute(text("""
            SELECT
                root_cause,
                recommendation
            FROM reports
        """)).fetchall()

        best_match = None
        best_score = 0

        for report in reports:

            report_text = str(report.root_cause).lower()

            score = fuzz.ratio(
                message,
                report_text
            )

            if score > best_score:

                best_score = score
                best_match = report
                print("BEST SCORE =", best_score)
            if best_match and best_score >= 50:
            

                return {

                    "id": latest_log.id,

                    "severity": latest_log.severity,

                    "service_name": latest_log.service_name,

                    "message": latest_log.message,

                    "timestamp": str(latest_log.timestamp),

                    "root_cause": best_match.root_cause,

                    "recommendation": best_match.recommendation,

                    "similarity_score": best_score,

                    "source": "HISTORY"

                }


        root_cause = "Unknown issue detected"

        recommendation = "Review application logs"

        if "timeout" in message:

            root_cause = (
                "Payment service connection timeout detected"
            )

            recommendation = (
                "Verify payment service health, "
                "network connectivity, API endpoint "
                "availability and timeout configuration"
            )

        elif "database" in message:

            root_cause = (
                "Database connectivity issue detected"
            )

            recommendation = (
                "Check database availability and "
                "connection pool configuration"
            )

        return {

            "id": latest_log.id,

            "severity": latest_log.severity,

            "service_name": latest_log.service_name,

            "message": latest_log.message,

            "timestamp": str(latest_log.timestamp),

            "root_cause": root_cause,

            "recommendation": recommendation

        }

    finally:
        db.close()