import logging

from sqlalchemy import select

from database import SessionLocal
from db_models import Incident, Log, Report
from services.huggingface_service import (
    generate_huggingface_rca
)


logger = logging.getLogger(__name__)

MAX_LOGS_PER_INCIDENT = 30


def serialize_report(report):
    return {
        "id": report.id,
        "incident_id": report.incident_id,
        "alert": report.alert,
        "severity": report.severity,
        "root_cause": report.root_cause,
        "recommendation": report.recommendation,
        "confidence_score": report.confidence_score,

        # Use underscore, not model.name
        "model_name": report.model_name,

        "generated_at": (
            report.generated_at.isoformat()
            if report.generated_at
            else None
        )
    }


def get_incident_or_raise(
    db,
    incident_id
):
    incident = db.get(
        Incident,
        incident_id
    )

    if incident is None:
        raise ValueError(
            f"Incident {incident_id} not found"
        )

    return incident


def get_related_logs(
    db,
    incident_id
):
    statement = (
        select(Log)
        .where(
            Log.incident_id == incident_id
        )
        .order_by(Log.timestamp.asc())
        .limit(MAX_LOGS_PER_INCIDENT)
    )

    return db.scalars(statement).all()


def build_log_context(logs):
    lines = []

    important_logs = sorted(
        logs,
        key=lambda log: (
            str(log.severity).upper()
            not in {"ERROR", "CRITICAL"},
            -(float(log.latency_ms or 0))
        )
    )[:10]

    for log in important_logs:
        line = (
            f"service={log.service_name}; "
            f"severity={log.severity}; "
            f"status={log.status_code}; "
            f"latency={log.latency_ms}ms; "
            f"cpu={log.cpu_usage}%; "
            f"memory={log.memory_usage}%; "
            f"message={log.message}"
        )

        lines.append(line)

    return "\n".join(lines)


def baseline_rca(
    incident,
    logs
):
    messages = " ".join(
        str(log.message or "").lower()
        for log in logs
    )

    services = {
        str(log.service_name or "").lower()
        for log in logs
    }

    maximum_latency = max(
        [
            float(log.latency_ms or 0)
            for log in logs
        ],
        default=0
    )

    maximum_cpu = max(
        [
            float(log.cpu_usage or 0)
            for log in logs
        ],
        default=0
    )

    maximum_memory = max(
        [
            float(log.memory_usage or 0)
            for log in logs
        ],
        default=0
    )

    if (
        "database" in messages
        or "database" in services
        or "query timed out" in messages
        or "connection pool" in messages
    ):
        root_cause = (
            "Probable database query timeout, connection-pool "
            "exhaustion, or database resource bottleneck."
        )

        recommendation = (
            "Inspect slow queries, verify database indexes, "
            "review connection-pool usage, check for leaked "
            "connections, and confirm that database CPU and "
            "memory capacity are sufficient."
        )

        confidence = 0.90

    elif (
        "payment" in messages
        or "payment-service" in services
    ):
        root_cause = (
            "Probable payment-service timeout or "
            "downstream dependency failure."
        )

        recommendation = (
            "Check downstream payment dependencies, review "
            "timeout and retry settings, and inspect "
            "payment-service connection pools."
        )

        confidence = 0.86

    elif (
        "upstream" in messages
        or any(
            (log.status_code or 0)
            in {502, 503, 504}
            for log in logs
        )
    ):
        root_cause = (
            "Probable upstream service unavailability "
            "or gateway timeout."
        )

        recommendation = (
            "Check upstream service health, gateway timeout "
            "settings, retry policies, load-balancer health "
            "checks, and circuit-breaker events."
        )

        confidence = 0.84

    elif maximum_cpu >= 90:
        root_cause = (
            "Probable CPU saturation causing increased "
            "request latency."
        )

        recommendation = (
            "Inspect CPU-intensive processes, review recent "
            "deployments, and consider horizontal scaling."
        )

        confidence = 0.80

    elif maximum_memory >= 90:
        root_cause = (
            "Probable memory pressure affecting "
            "application performance."
        )

        recommendation = (
            "Inspect heap usage, memory leaks, cache growth, "
            "garbage collection, and container memory limits."
        )

        confidence = 0.80

    else:
        root_cause = (
            "Abnormal latency and resource utilization were "
            "detected, but no single dependency was conclusive."
        )

        recommendation = (
            "Review the related logs, compare service metrics "
            "with the deployment timeline, and inspect "
            "downstream dependencies."
        )

        confidence = 0.65

    alert = (
        f"{incident.severity} incident affecting "
        f"{incident.service_name}. Maximum observed latency: "
        f"{maximum_latency:.2f} ms."
    )

    return {
        "alert": alert,
        "severity": incident.severity,
        "root_cause": root_cause,
        "recommendation": recommendation,
        "confidence_score": confidence
    }


def analyze_incident(
    incident_id
):
    db = SessionLocal()

    try:
        incident = get_incident_or_raise(
            db,
            incident_id
        )

        existing_report = db.scalar(
            select(Report)
            .where(
                Report.incident_id == incident_id
            )
            .order_by(
                Report.generated_at.desc()
            )
        )

        if existing_report is not None:
            return {
                "message": (
                    "An RCA report already exists "
                    "for this incident"
                ),
                "analysis_source": (
                    "hugging-face"
                    if existing_report.model_name
                    == "google/flan-t5-small"
                    else "rule-based"
                ),
                "logs_analyzed": 0,
                "report": serialize_report(
                    existing_report
                )
            }

        logs = get_related_logs(
            db,
            incident_id
        )

        if not logs:
            fallback_log = Log(
                incident_id=incident.id,
                service_name=incident.service_name,
                severity=incident.severity,
                status_code=500,
                latency_ms=1200.0,
                cpu_usage=85.0,
                memory_usage=78.0,
                message=(
                    incident.root_cause
                    or (
                        f"Incident reported for "
                        f"{incident.service_name}"
                    )
                )
            )
            db.add(fallback_log)
            db.commit()
            logs = [fallback_log]

        # Always prepare a dependable fallback.
        baseline_analysis = baseline_rca(
            incident,
            logs
        )

        analysis = baseline_analysis
        analysis_source = "rule-based"
        model_name = "rule-based-fallback"

        try:
            log_context = build_log_context(
                logs
            )

            model_analysis = (
                generate_huggingface_rca(
                    incident,
                    log_context
                )
            )

            analysis = {
                "alert": baseline_analysis["alert"],
                "severity": baseline_analysis["severity"],
                "root_cause": (
                    model_analysis["root_cause"]
                ),
                "recommendation": (
                    model_analysis["recommendation"]
                ),
                "confidence_score": (
                    model_analysis[
                        "confidence_score"
                    ]
                )
            }

            analysis_source = "hugging-face"

            model_name = model_analysis.get(
                "model_name",
                "google/flan-t5-small"
            )

        except Exception as error:
            logger.warning(
                "Hugging Face RCA failed. "
                "Using rule-based fallback: %s",
                error
            )

            analysis = baseline_analysis
            analysis_source = "rule-based"
            model_name = "rule-based-fallback"

        report = Report(
            incident_id=incident.id,
            alert=analysis["alert"],
            severity=analysis["severity"],
            root_cause=analysis["root_cause"],
            recommendation=(
                analysis["recommendation"]
            ),
            confidence_score=(
                analysis["confidence_score"]
            ),

            # This was previously undefined.
            model_name=model_name
        )

        db.add(report)
        db.commit()
        db.refresh(report)

        return {
            "message": "RCA report generated",
            "analysis_source": analysis_source,
            "logs_analyzed": len(logs),
            "report": serialize_report(report)
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()