
import logging
import traceback
from sqlalchemy import select

from database import SessionLocal
from db_models import Incident, Log, Report
from services.huggingface_service import (
    generate_huggingface_rca,
    should_use_huggingface_rca,
    extract_evidence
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

def find_historical_rca(
    db,
    evidence_signature
):
    return db.scalar(
        select(Report)
        .where(
            Report.evidence_signature == evidence_signature
            )
        .where(
            Report.model_name != "historical-rca-cache"
        )
        .order_by(
            Report.confidence_score.desc()
        )
    )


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
    service_label = str(
        incident.service_name or "service"
    ).strip()

    service_name_lower = service_label.lower()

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

    # Case 1: No related logs available
    if not logs:
        reported_cause = str(
            incident.root_cause or ""
        ).strip()

        if reported_cause:
            root_cause = (
                f"Incident-only assessment for {service_label}: "
                f"{reported_cause}. No related logs were available "
                "to verify this finding."
            )
        else:
            root_cause = (
                f"Incident reported for {service_label}, "
                "but no related logs are available to identify "
                "the exact root cause."
            )

        recommendation = (
            f"Collect application logs for {service_label}, "
            "check service health and dependencies, and "
            "rerun RCA after logs become available."
        )

        confidence = 0.40

    # Case 2: Database issue
    elif (
        "database" in messages
        or "database" in services
        or "query timed out" in messages
        or "connection pool" in messages
    ):
        root_cause = (
            f"Probable database query timeout affecting {service_label}, "
            "caused by connection-pool exhaustion or database resource contention."
        )

        recommendation = (
            f"Inspect slow queries for {service_label}, verify database indexes, "
            "review connection-pool usage, check for leaked connections, and "
            "confirm that database CPU and memory capacity are sufficient."
        )

        confidence = 0.90

    # Case 3: Payment service issue
    elif (
        "payment" in messages
        or "payment-service" in services
        or "payment" in service_name_lower
    ):
        root_cause = (
            f"Probable payment-service timeout or downstream dependency failure "
            f"affecting {service_label}."
        )

        recommendation = (
            f"Check downstream payment dependencies for {service_label}, review "
            "timeout and retry settings, and inspect payment-service connection pools."
        )

        confidence = 0.86

    # Case 4: Upstream or gateway issue
    elif (
        "upstream" in messages
        or any(
            (log.status_code or 0)
            in {502, 503, 504}
            for log in logs
        )
        or "gateway" in service_name_lower
    ):
        root_cause = (
            f"Probable upstream service unavailability or gateway timeout affecting {service_label}."
        )

        recommendation = (
            f"Check upstream dependencies for {service_label}, review gateway timeout "
            "settings, retry policies, load-balancer health checks, and circuit-breaker events."
        )

        confidence = 0.84

    # Case 5: High CPU usage
    elif maximum_cpu >= 90:
        root_cause = (
            f"Probable CPU saturation causing increased request latency for {service_label}."
        )

        recommendation = (
            f"Inspect CPU-intensive processes for {service_label}, review recent deployments, "
            "and consider horizontal scaling."
        )

        confidence = 0.80

    # Case 6: High memory usage
    elif maximum_memory >= 90:
        root_cause = (
            f"Probable memory pressure affecting application performance for {service_label}."
        )

        recommendation = (
            f"Inspect heap usage, memory leaks, cache growth, and container memory limits for {service_label}."
        )

        confidence = 0.80

    # Case 7: General abnormal activity
    else:
        root_cause = (
            f"Abnormal latency and resource utilization were detected for {service_label}, "
            "but no single dependency was conclusive."
        )

        recommendation = (
            f"Review the related logs for {service_label}, compare service metrics with the deployment timeline, "
            "and inspect downstream dependencies."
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

            model_name = (
                existing_report.model_name or ""
            )

            source_mapping = {
                "canonical-rule-engine":
                    "canonical-engine",

                "rule-based-fallback":
                    "rule-based"
            }

            analysis_source = (
                source_mapping.get(
                    model_name,
                    "hugging-face"
                )
            )

            return {
                "message":
                    "An RCA report already exists for this incident",
                "analysis_source":
                    analysis_source,
                "logs_analyzed": 0,
                "report":
                    serialize_report(
                        existing_report
                    )
            }

        logs = get_related_logs(
            db,
            incident_id
        )
        evidence_signature = None
        if logs:
            log_context = build_log_context(
                logs
                )
            evidence = extract_evidence(
                log_context
                )
            print("\nLOG CONTEXT")
            print(log_context)
            print("\nEVIDENCE")
            print(evidence)
            evidence_signature = ",".join(
                sorted(evidence)
                )
            baseline_analysis = baseline_rca(
                incident,
                logs
            )
            analysis = baseline_analysis
            analysis_source = "rule-based"
            model_name = "rule-based-fallback"
            historical_report = (
                find_historical_rca(
                    db,
                    evidence_signature
                    )
                )
            if historical_report:
                logger.info(
                    f"Historical RCA match found "
                    f"for signature "
                    f"{evidence_signature}"
                )
            analysis = {
                "alert": baseline_analysis["alert"],
                "severity": baseline_analysis["severity"],
                "root_cause": historical_report.root_cause,
                "recommendation": historical_report.recommendation,
                "confidence_score": historical_report.confidence_score
            }
            analysis_source = "historical-match"
            model_name = "historical-rca-cache"
            report = Report(
                incident_id=incident.id,
                alert=analysis["alert"],
                severity=analysis["severity"],
                root_cause=analysis["root_cause"],
                recommendation=analysis["recommendation"],
                confidence_score=analysis["confidence_score"],
                model_name=model_name,
                evidence_signature=evidence_signature
            )
            db.add(report)
            db.commit()
            db.refresh(report)
            return {
                "message": "Historical RCA reused",
                "analysis_source": analysis_source,
                "logs_analyzed": len(logs),
                "report": serialize_report(report)
            }


        # Do not create artificial logs.
        if not logs:
            logger.warning(
                "No related logs found for incident %s. "
                "Generating RCA using incident details only.",
                incident_id
            )

        # Use Hugging Face only when actual logs are available.
        if logs and should_use_huggingface_rca():

            print("\n" + "=" * 80)
            print("HUGGING FACE RCA ENABLED")
            print("=" * 80)

            try:
                log_context = build_log_context(
                    logs
                )

                print(
                    f"Generating RCA for incident {incident.id}"
                )

                print(
                    f"Service: {incident.service_name}"
                )

                model_analysis = (
                    generate_huggingface_rca(
                        incident,
                        log_context
                    )
                )

                print(
                    "Model returned successfully"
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
                    "Qwen/Qwen2.5-0.5B-Instruct"
                )

                print(
                    f"Analysis source: {analysis_source}"
                )

                print(
                    f"Model name: {model_name}"
                )

            except Exception as error:

                print("\n" + "=" * 80)
                print("HUGGING FACE ERROR")
                print("=" * 80)

                print(
                    f"Error Type: {type(error).__name__}"
                )

                print(
                    f"Error Message: {error}"
                )

                traceback.print_exc()

                print("=" * 80 + "\n")

                logger.exception(
                    "Hugging Face RCA failed"
                )

                analysis = baseline_analysis
                analysis_source = "rule-based"
                model_name = "rule-based-fallback"

        else:

            if logs:
                print(
                    "USE_HUGGINGFACE_RCA disabled"
                )

                logger.info(
                    "Hugging Face RCA is disabled; "
                    "using rule-based analysis for incident %s.",
                    incident_id
                )
            else:
                logger.info(
                    "Hugging Face RCA skipped because "
                    "incident %s has no related logs.",
                    incident_id
                )

        report = Report(
            incident_id=incident.id,
            alert=analysis["alert"],
            severity=analysis["severity"],
            root_cause=analysis["root_cause"],
            recommendation=analysis["recommendation"],
            confidence_score=analysis["confidence_score"],
            model_name=model_name,
            evidence_signature=evidence_signature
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
