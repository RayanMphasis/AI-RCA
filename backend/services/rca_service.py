import logging
import traceback
from types import SimpleNamespace

from sqlalchemy import or_, select

from database import SessionLocal
from db_models import Incident, Log, Report
from services.huggingface_service import (
    extract_evidence,
    generate_huggingface_rca,
    should_use_huggingface_rca,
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
            report.generated_at.isoformat() if report.generated_at else None
        ),
    }


def get_incident_or_raise(db, incident_id):
    incident = db.get(Incident, incident_id)

    if incident is None:
        raise ValueError(f"Incident {incident_id} not found")

    return incident


SOURCE_BY_MODEL_NAME = {
    "canonical-rule-engine": "canonical-engine",
    "rule-based-fallback": "rule-based",
    "rule-based-playbook": "rule-based",
    "historical-rca-cache": "historical-match",
}


def analysis_source_for(model_name):
    return SOURCE_BY_MODEL_NAME.get(model_name or "", "hugging-face")


def find_historical_rca(db, evidence_signature, service_name=None):
    # An empty signature means no known evidence was found; matching on it
    # would reuse an unrelated solution.
    if not evidence_signature:
        return None

    statement = (
        select(Report)
        .where(Report.evidence_signature == evidence_signature)
        .where(Report.model_name != "historical-rca-cache")
    )

    # Recommendations are service-specific, so only reuse an RCA that was
    # produced for the same service.
    if service_name:
        statement = (
            statement
            .outerjoin(Incident, Report.incident_id == Incident.id)
            .outerjoin(Log, Report.log_id == Log.id)
            .where(
                or_(
                    Incident.service_name == service_name,
                    Log.service_name == service_name,
                )
            )
        )

    return db.scalar(
        statement.order_by(
            Report.confidence_score.desc(),
            Report.generated_at.desc(),
        )
    )


def get_related_logs(db, incident_id):
    statement = (
        select(Log)
        .where(Log.incident_id == incident_id)
        .order_by(Log.timestamp.asc())
        .limit(MAX_LOGS_PER_INCIDENT)
    )

    return db.scalars(statement).all()


def build_log_context(logs):
    important_logs = sorted(
        logs,
        key=lambda log: (
            str(log.severity).upper() not in {"ERROR", "CRITICAL"},
            -(float(log.latency_ms or 0)),
        ),
    )[:10]

    lines = []
    for log in important_logs:
        lines.append(
            f"service={log.service_name}; "
            f"severity={log.severity}; "
            f"status={log.status_code}; "
            f"latency={log.latency_ms}ms; "
            f"cpu={log.cpu_usage}%; "
            f"memory={log.memory_usage}%; "
            f"message={log.message}"
        )

    return "\n".join(lines)


def build_incident_context(incident):
    return (
        f"service={incident.service_name}; "
        f"severity={incident.severity}; "
        f"message={incident.root_cause}"
    )


def baseline_rca(incident, logs):
    service_label = str(incident.service_name or "service").strip()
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
        [float(log.latency_ms or 0) for log in logs],
        default=0,
    )
    maximum_cpu = max(
        [float(log.cpu_usage or 0) for log in logs],
        default=0,
    )
    maximum_memory = max(
        [float(log.memory_usage or 0) for log in logs],
        default=0,
    )

    if not logs:
        reported_cause = str(incident.root_cause or "").strip()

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
            "Resolution Steps:\n"
            f"1. Check the health and recent error rate of {service_label}.\n"
            f"2. Verify connectivity from {service_label} to its dependencies "
            "(database, upstream APIs, message brokers).\n"
            "3. Review recent deployments or configuration changes made "
            "before the incident started.\n"
            f"4. Collect application logs for {service_label} covering "
            "the incident window.\n\n"
            "Validation:\n"
            "- Confirm the reported symptom no longer occurs.\n"
            "- Rerun RCA once logs are available to verify the root cause.\n\n"
            "Prevention:\n"
            f"- Make sure {service_label} ships logs to the RCA pipeline.\n"
            "- Add alerting on dependency latency and error rates."
        )
        confidence = 0.40

    elif (
        "database" in messages
        or "database" in services
        or "query timed out" in messages
        or "connection pool" in messages
    ):
        root_cause = (
            f"Probable database query timeout affecting {service_label}, "
            "caused by connection-pool exhaustion or database resource "
            "contention."
        )
        recommendation = (
            f"Inspect slow queries for {service_label}, verify database indexes, "
            "review connection-pool usage, check for leaked connections, and "
            "confirm that database CPU and memory capacity are sufficient."
        )
        confidence = 0.90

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
            "timeout and retry settings, and inspect payment-service connection "
            "pools."
        )
        confidence = 0.86

    elif (
        "upstream" in messages
        or any(
            (log.status_code or 0) in {502, 503, 504}
            for log in logs
        )
        or "gateway" in service_name_lower
    ):
        root_cause = (
            f"Probable upstream service unavailability or gateway timeout "
            f"affecting {service_label}."
        )
        recommendation = (
            f"Check upstream dependencies for {service_label}, review gateway "
            "timeout settings, retry policies, load-balancer health checks, "
            "and circuit-breaker events."
        )
        confidence = 0.84

    elif maximum_cpu >= 90:
        root_cause = (
            f"Probable CPU saturation causing increased request latency for "
            f"{service_label}."
        )
        recommendation = (
            f"Inspect CPU-intensive processes for {service_label}, review recent "
            "deployments, and consider horizontal scaling."
        )
        confidence = 0.80

    elif maximum_memory >= 90:
        root_cause = (
            f"Probable memory pressure affecting application performance for "
            f"{service_label}."
        )
        recommendation = (
            f"Inspect heap usage, memory leaks, cache growth, and container "
            f"memory limits for {service_label}."
        )
        confidence = 0.80

    else:
        root_cause = (
            f"Abnormal latency and resource utilization were detected for "
            f"{service_label}, but no single dependency was conclusive."
        )
        recommendation = (
            f"Review the related logs for {service_label}, compare service "
            "metrics with the deployment timeline, and inspect downstream "
            "dependencies."
        )
        confidence = 0.65

    alert = (
        f"{incident.severity} incident affecting {incident.service_name}. "
        f"Maximum observed latency: {maximum_latency:.2f} ms."
    )

    return {
        "alert": alert,
        "severity": incident.severity,
        "root_cause": root_cause,
        "recommendation": recommendation,
        "confidence_score": confidence,
    }


def analyze_incident(incident_id):
    db = SessionLocal()

    try:
        incident = get_incident_or_raise(db, incident_id)

        existing_report = db.scalar(
            select(Report)
            .where(Report.incident_id == incident_id)
            .order_by(Report.generated_at.desc())
        )

        if existing_report is not None:
            analysis_source = analysis_source_for(existing_report.model_name)

            return {
                "message": "An RCA report already exists for this incident",
                "analysis_source": analysis_source,
                "logs_analyzed": 0,
                "report": serialize_report(existing_report),
            }

        logs = get_related_logs(db, incident_id)
        evidence_signature = None

        if logs:
            log_context = build_log_context(logs)
            evidence = extract_evidence(log_context)

            print("\nLOG CONTEXT")
            print(log_context)
            print("\nEVIDENCE")
            print(evidence)

            evidence_signature = ",".join(sorted(evidence)) or None

        baseline_analysis = baseline_rca(incident, logs)
        analysis = baseline_analysis
        analysis_source = "rule-based"
        model_name = "rule-based-fallback"

        if logs:
            historical_report = find_historical_rca(
                db, evidence_signature, incident.service_name
            )

            if historical_report:
                logger.info(
                    "Historical RCA match found for signature %s",
                    evidence_signature,
                )

                analysis = {
                    "alert": baseline_analysis["alert"],
                    "severity": baseline_analysis["severity"],
                    "root_cause": historical_report.root_cause,
                    "recommendation": historical_report.recommendation,
                    "confidence_score": historical_report.confidence_score,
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
                    evidence_signature=evidence_signature,
                )

                db.add(report)
                db.commit()
                db.refresh(report)

                return {
                    "message": "Historical RCA reused",
                    "analysis_source": analysis_source,
                    "logs_analyzed": len(logs),
                    "report": serialize_report(report),
                }

        if not logs:
            logger.warning(
                "No related logs found for incident %s. "
                "Generating RCA using incident details only.",
                incident_id,
            )

        if should_use_huggingface_rca():
            print("\n" + "=" * 80)
            print("HUGGING FACE RCA ENABLED")
            print("=" * 80)

            try:
                if logs:
                    log_context = build_log_context(logs)
                else:
                    # No related logs: give the model the incident details
                    # so it can still produce a step-by-step plan.
                    log_context = build_incident_context(incident)

                print(f"Generating RCA for incident {incident.id}")
                print(f"Service: {incident.service_name}")

                model_analysis = generate_huggingface_rca(
                    incident,
                    log_context,
                )

                print("Model returned successfully")

                analysis = {
                    "alert": baseline_analysis["alert"],
                    "severity": baseline_analysis["severity"],
                    "root_cause": model_analysis["root_cause"],
                    "recommendation": model_analysis["recommendation"],
                    "confidence_score": model_analysis["confidence_score"],
                }
                model_name = model_analysis.get(
                    "model_name",
                    "Qwen/Qwen2.5-1.5B-Instruct",
                )
                analysis_source = analysis_source_for(model_name)

                print(f"Analysis source: {analysis_source}")
                print(f"Model name: {model_name}")

            except Exception as error:
                print("\n" + "=" * 80)
                print("HUGGING FACE ERROR")
                print("=" * 80)
                print(f"Error Type: {type(error).__name__}")
                print(f"Error Message: {error}")
                traceback.print_exc()
                print("=" * 80 + "\n")

                logger.exception("Hugging Face RCA failed")

                analysis = baseline_analysis
                analysis_source = "rule-based"
                model_name = "rule-based-fallback"

        else:
            print("USE_HUGGINGFACE_RCA disabled")
            logger.info(
                "Hugging Face RCA is disabled; using rule-based analysis "
                "for incident %s.",
                incident_id,
            )

        report = Report(
            incident_id=incident.id,
            alert=analysis["alert"],
            severity=analysis["severity"],
            root_cause=analysis["root_cause"],
            recommendation=analysis["recommendation"],
            confidence_score=analysis["confidence_score"],
            model_name=model_name,
            evidence_signature=evidence_signature,
        )

        db.add(report)
        db.commit()
        db.refresh(report)

        return {
            "message": "RCA report generated",
            "analysis_source": analysis_source,
            "logs_analyzed": len(logs),
            "report": serialize_report(report),
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def serialize_log(log):
    return {
        "id": log.id,
        "incident_id": log.incident_id,
        "severity": log.severity,
        "service_name": log.service_name,
        "message": log.message,
        "timestamp": str(log.timestamp),
    }


def build_latest_error_response(log, report, source, message):
    return {
        **serialize_log(log),
        "status_message": message,
        "source": source,
        # Historical matches are exact evidence-signature matches.
        "similarity_score": 100 if source == "HISTORY" else None,
        "root_cause": report.root_cause,
        "recommendation": report.recommendation,
        "confidence_score": report.confidence_score,
        "model_name": report.model_name,
        "report_id": report.id,
    }



def analyze_log_without_incident(db, log):
    """Generate or retrieve RCA for a log not linked to an incident.

    Order:
    1. Reuse an existing valid RCA report.
    2. Check historical RCA solutions.
    3. Use Hugging Face RCA if enabled.
    4. Fall back to rule-based RCA.
    5. Update an old generic report or create a new report.
    """

    # STEP 1: Check whether a report already exists for this log.
    existing_report = db.scalar(
        select(Report)
        .where(Report.log_id == log.id)
        .order_by(Report.generated_at.desc())
    )

    # Reuse valid RCA reports.
    # Old generic reports must be regenerated.
    if (
        existing_report is not None
        and existing_report.model_name != "log-based-generator"
    ):
        source = (
            "HISTORY"
            if existing_report.model_name == "historical-rca-cache"
            else "NEW"
        )

        return (
            existing_report,
            source,
            "RCA already exists for this log"
        )

    # STEP 2: Prepare log context and evidence.
    log_context = build_log_context([log])

    evidence_signature = (
        ",".join(extract_evidence(log_context)) or None
    )

    # STEP 3: Generate baseline RCA.
    pseudo_incident = SimpleNamespace(
        id=None,
        service_name=log.service_name,
        severity=log.severity,
        root_cause=log.message
    )


    baseline_analysis = baseline_rca(
        pseudo_incident,
        [log]
    )

    analysis = baseline_analysis
    model_name = "rule-based-fallback"
    source = "NEW"
    status_message = "RCA report generated"

    # STEP 4: Check historical RCA solutions.
    historical_report = find_historical_rca(
        db,
        evidence_signature,
        log.service_name
    )


    if historical_report is not None:
        logger.info(
            "Historical RCA match found for log %s",
            log.id
        )

        analysis = {
            "root_cause": historical_report.root_cause,
            "recommendation": historical_report.recommendation,
            "confidence_score": historical_report.confidence_score
        }

        model_name = "historical-rca-cache"
        source = "HISTORY"
        status_message = "Historical RCA solution reused"

    else:
        # STEP 5: Use Hugging Face RCA when enabled.
        if should_use_huggingface_rca():
            try:
                model_analysis = generate_huggingface_rca(
                    pseudo_incident,
                    log_context
                )

                analysis = model_analysis

                
                model_name = model_analysis.get(
                    "model_name",
                    "Qwen/Qwen2.5-1.5B-Instruct",
                )


                logger.info(
                    "Hugging Face RCA completed for log %s",
                    log.id
                )

            except Exception:
                logger.exception(
                    "Hugging Face RCA failed for log %s. "
                    "Using rule-based fallback.",
                    log.id
                )

                analysis = baseline_analysis
                model_name = "rule-based-fallback"

    # STEP 6: Prepare report data.
    report_data = {
        "log_id": log.id,
        "incident_id": None,
        "alert": baseline_analysis["alert"],
        "severity": log.severity,
        "root_cause": analysis["root_cause"],
        "recommendation": analysis["recommendation"],
        "confidence_score": analysis["confidence_score"],
        "model_name": model_name,
        "evidence_signature": evidence_signature
    }

    # STEP 7: Update the old generic report instead of
    # creating another report for the same log.
    if existing_report is not None:
        for field, value in report_data.items():
            setattr(existing_report, field, value)

        report = existing_report

    else:
        report = Report(**report_data)
        db.add(report)

    # STEP 8: Save the report in MySQL.
    db.commit()
    db.refresh(report)

    logger.info(
        "RCA report %s saved for log %s using %s",
        report.id,
        log.id,
        model_name
    )

    return report, source, status_message


def analyze_latest_error_log():
    """Pick the newest ERROR/CRITICAL log and return its RCA, checking
    history first for a fast answer."""
    db = SessionLocal()

    try:
        latest_log = db.scalar(
            select(Log)
            .where(Log.severity.in_(["ERROR", "CRITICAL"]))
            .order_by(Log.timestamp.desc(), Log.id.desc())
            .limit(1)
        )

        if latest_log is None:
            return None

        if latest_log.incident_id is not None:
            log_data = serialize_log(latest_log)
            db.close()
            # Full incident pipeline: existing report -> history -> model.
            result = analyze_incident(latest_log.incident_id)
            report = result["report"]
            source = (
                "HISTORY"
                if report["model_name"] == "historical-rca-cache"
                else "NEW"
            )
            return {
                **log_data,
                "status_message": result["message"],
                "source": source,
                "similarity_score": 100 if source == "HISTORY" else None,
                "root_cause": report["root_cause"],
                "recommendation": report["recommendation"],
                "confidence_score": report["confidence_score"],
                "model_name": report["model_name"],
                "report_id": report["id"],
            }

        report, source, status_message = analyze_log_without_incident(
            db, latest_log
        )
        return build_latest_error_response(
            latest_log, report, source, status_message
        )

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()



def analyze_log_by_id(log_id: int):
    """Generate or retrieve an RCA report for a specific log ID."""
    db = SessionLocal()

    try:
        log = db.get(Log, log_id)

        if log is None:
            raise ValueError(f"Log {log_id} not found")

        # Case 1: Log is linked to an incident.
        if log.incident_id is not None:
            result = analyze_incident(log.incident_id)

            report_data = result["report"]
            report_record = db.get(Report, report_data["id"])

            # Associate the report with this log if it has no log ID yet.
            if report_record is not None and report_record.log_id is None:
                report_record.log_id = log.id
                db.commit()
                db.refresh(report_record)

            if report_record is not None:
                report_data = {
                    **report_data,
                    "log_id": report_record.log_id
                }

            return {
                "message": result["message"],
                "analysis_source": result["analysis_source"],
                "logs_analyzed": result["logs_analyzed"],
                "log": serialize_log(log),
                "report": report_data
            }

        # Case 2: Log is not linked to an incident.
        report, source, status_message = analyze_log_without_incident(
            db, log
        )

        report_data = serialize_report(report)
        report_data["log_id"] = report.log_id

        return {
            "message": status_message,
            "analysis_source": source,
            "logs_analyzed": 1,
            "log": serialize_log(log),
            "report": report_data
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()

