from sqlalchemy import select

from database import SessionLocal
from db_models import Incident, Log, Report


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

    for log in logs:
        timestamp = (
            log.timestamp.isoformat()
            if log.timestamp
            else "unknown-time"
        )

        line = (
            f"{timestamp} | "
            f"service={log.service_name} | "
            f"severity={log.severity} | "
            f"status={log.status_code} | "
            f"latency_ms={log.latency_ms} | "
            f"cpu={log.cpu_usage} | "
            f"memory={log.memory_usage} | "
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
    ):
        root_cause = (
            "Probable database query timeout or "
            "database resource bottleneck."
        )

        recommendation = (
            "Inspect slow queries, verify database indexes, "
            "review connection-pool usage, and confirm that "
            "database CPU and memory capacity are sufficient."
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
            "Check downstream payment dependencies, "
            "review timeout and retry settings, and inspect "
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
            "settings, retry policies, and circuit-breaker "
            "events."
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
            "and container memory limits."
        )

        confidence = 0.80

    else:
        root_cause = (
            "Abnormal latency and resource utilization "
            "were detected, but no single dependency was "
            "conclusive."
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
                "report": serialize_report(
                    existing_report
                )
            }

        logs = get_related_logs(
            db,
            incident_id
        )

        if not logs:
            raise ValueError(
                "No logs are linked to this incident"
            )

        analysis = baseline_rca(
            incident,
            logs
        )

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
            )
        )

        db.add(report)
        db.commit()
        db.refresh(report)

        return {
            "message": "RCA report generated",
            "logs_analyzed": len(logs),
            "report": serialize_report(report)
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()