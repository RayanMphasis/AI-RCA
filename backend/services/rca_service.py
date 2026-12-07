import hashlib
import logging
import traceback
from types import SimpleNamespace

from sqlalchemy import or_, select

from database import SessionLocal
from db_models import Incident, Log, Report
from services.huggingface_service import (
    estimate_confidence,
    extract_evidence,
    generate_huggingface_rca,
    should_use_huggingface_rca,
)


logger = logging.getLogger(__name__)

MAX_LOGS_PER_INCIDENT = 30
CONFIDENCE_SCORING_VERSION = "confidence-v2"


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
    if not evidence_signature:
        return None

    statement = (
        select(Report)
        .where(Report.evidence_signature == evidence_signature)
        .where(Report.model_name != "historical-rca-cache")
    )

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
    """
    Produce a rule-based RCA using both the incident description
    and its linked log evidence.
    """

    service_label = str(
        getattr(incident, "service_name", None) or "service"
    ).strip()

    incident_message = str(
        getattr(incident, "root_cause", None) or ""
    ).strip().lower()

    relevant_logs = logs or []

    log_messages = [
        str(getattr(log, "message", None) or "").lower()
        for log in relevant_logs
    ]

    messages = " ".join(
        [incident_message] + log_messages
    )

    maximum_latency = max(
        [
            float(getattr(log, "latency_ms", 0) or 0)
            for log in relevant_logs
        ],
        default=0,
    )

    maximum_cpu = max(
        [
            float(getattr(log, "cpu_usage", 0) or 0)
            for log in relevant_logs
        ],
        default=0,
    )

    maximum_memory = max(
        [
            float(getattr(log, "memory_usage", 0) or 0)
            for log in relevant_logs
        ],
        default=0,
    )

    def contains(*terms):
        return any(term in messages for term in terms)

    # MEMORY ANALYSIS
    if contains(
        "out of memory",
        "memory leak",
        "memory usage",
        "high memory",
        "memory pressure",
        "heap space",
        "memory exhausted",
        "memory limit",
    ) or maximum_memory >= 90:

        root_cause = (
            f"Probable memory pressure affecting {service_label}. "
            "The incident description or available telemetry indicates "
            "elevated memory usage."
        )

        recommendation = (
            f"Inspect memory and heap usage for {service_label}, check for "
            "memory leaks and unbounded cache growth, review container or "
            "process memory limits, and compare memory usage before and "
            "after the latest deployment."
        )

        confidence = 0.85 if (
            contains(
                "out of memory",
                "memory leak",
                "memory exhausted",
            )
            or maximum_memory >= 90
        ) else 0.72

    # DATABASE ANALYSIS
    elif contains(
        "database connection",
        "connection pool",
        "connection timeout",
        "query timeout",
        "query timed out",
        "database error",
        "database timeout",
        "deadlock",
        "too many connections",
        "sql error",
        "mysql",
        "postgresql",
    ):

        root_cause = (
            f"Probable database connectivity or query issue affecting "
            f"{service_label}, potentially caused by connection-pool "
            "exhaustion, slow queries, or database resource contention."
        )

        recommendation = (
            f"Check database availability for {service_label}, inspect slow "
            "queries and query plans, verify indexes, review connection-pool "
            "usage and leaked connections, and check database CPU and memory."
        )

        confidence = 0.88

    # PAYMENT ANALYSIS
    elif contains(
        "payment failed",
        "payment timeout",
        "transaction failed",
        "transaction timeout",
        "payment gateway",
        "payment declined",
    ):

        root_cause = (
            f"Probable payment processing or payment dependency failure "
            f"affecting {service_label}."
        )

        recommendation = (
            "Check payment-provider availability and response codes, inspect "
            "transaction failures, verify timeout and retry settings, and "
            "confirm that failed transactions are safely handled."
        )

        confidence = 0.86

    # NETWORK AND UPSTREAM ANALYSIS
    elif contains(
        "upstream",
        "gateway timeout",
        "connection reset",
        "connection refused",
        "host unreachable",
        "dns resolution",
        "network unreachable",
        "socket error",
    ) or any(
        (getattr(log, "status_code", None) or 0) in {502, 503, 504}
        for log in relevant_logs
    ):

        root_cause = (
            f"Probable network, upstream dependency, or gateway issue "
            f"affecting {service_label}."
        )

        recommendation = (
            "Check upstream service health and network connectivity, inspect "
            "gateway and load-balancer errors, review timeout and retry "
            "policies, and verify DNS and circuit-breaker behavior."
        )

        confidence = 0.84

    # KAFKA ANALYSIS
    elif contains(
        "kafka",
        "consumer lag",
        "broker unavailable",
        "message queue",
        "message delivery failed",
        "partition error",
    ):

        root_cause = (
            f"Probable message broker or consumer-processing issue "
            f"affecting {service_label}."
        )

        recommendation = (
            "Check broker availability, consumer lag, partition assignment, "
            "message processing failures, and consumer capacity. Review "
            "retry and dead-letter queue behavior."
        )

        confidence = 0.84

    # CPU ANALYSIS
    elif contains(
        "high cpu",
        "cpu usage",
        "cpu utilization",
        "cpu saturation",
        "cpu overload",
    ) or maximum_cpu >= 90:

        root_cause = (
            f"Probable CPU saturation affecting {service_label}."
        )

        recommendation = (
            f"Identify CPU-intensive processes for {service_label}, inspect "
            "recent deployments and traffic spikes, profile expensive "
            "operations, and consider scaling if demand exceeds capacity."
        )

        confidence = 0.82

    # AUTHENTICATION ANALYSIS
    elif contains(
        "authentication failed",
        "unauthorized",
        "access denied",
        "invalid credentials",
        "token expired",
        "permission denied",
        "login failed",
    ):

        root_cause = (
            f"Probable authentication or authorization issue affecting "
            f"{service_label}."
        )

        recommendation = (
            "Review authentication-provider availability, token expiry and "
            "validation, credential configuration, access policies, and "
            "recent identity or permission changes."
        )

        confidence = 0.82

    # DISK AND STORAGE ANALYSIS
    elif contains(
        "disk full",
        "no space left",
        "storage full",
        "disk error",
        "file system error",
        "storage unavailable",
    ):

        root_cause = (
            f"Probable disk or storage capacity issue affecting {service_label}."
        )

        recommendation = (
            "Check disk capacity and inode usage, identify large or growing "
            "files, verify storage availability and write permissions, and "
            "confirm log rotation and retention settings."
        )

        confidence = 0.84

    # TIMEOUT AND LATENCY ANALYSIS
    elif contains(
        "timeout",
        "timed out",
        "high latency",
        "slow response",
        "latency",
    ) or maximum_latency >= 3000:

        root_cause = (
            f"Probable application timeout or elevated latency affecting "
            f"{service_label}; the available evidence does not yet identify "
            "a specific failing dependency."
        )

        recommendation = (
            "Compare request latency across application and dependency "
            "services, inspect slow operations and timeout logs, and review "
            "recent deployments, traffic changes, and retry behavior."
        )

        confidence = 0.68

    # NO RELATED LOGS
    elif not relevant_logs:

        if incident_message:
            root_cause = (
                f"Incident description for {service_label}: "
                f"{incident_message}. No related logs were available to "
                "independently verify this finding."
            )
        else:
            root_cause = (
                f"Incident reported for {service_label}, but no related "
                "logs or diagnostic description are available."
            )

        recommendation = (
            f"Collect logs for {service_label} covering the incident window, "
            "check service and dependency health, review recent deployments "
            "or configuration changes, and rerun RCA when evidence is available."
        )

        confidence = 0.40

    # UNKNOWN ROOT CAUSE
    else:

        root_cause = (
            f"An issue was reported for {service_label}, but the available "
            "logs do not contain enough specific evidence to determine "
            "a reliable root cause."
        )

        recommendation = (
            f"Review ERROR and CRITICAL logs for {service_label}, correlate "
            "them with CPU, memory, latency and dependency metrics, and "
            "check changes made immediately before the incident."
        )

        confidence = 0.55

    alert = (
        f"{getattr(incident, 'severity', 'Unknown')} incident affecting "
        f"{service_label}. Maximum observed latency: {maximum_latency:.2f} ms."
    )

    return {
        "alert": alert,
        "severity": getattr(incident, "severity", "Unknown"),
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

        logs = get_related_logs(db, incident_id)

        log_context = build_log_context(logs) if logs else ""

        incident_description = str(
            incident.root_cause or ""
        ).strip().lower()

        evidence = (
            extract_evidence(log_context)
            if log_context
            else []
        )

        signature_material = "|".join([
            # Bump when scoring changes so stale reports are regenerated
            # instead of being returned with their old confidence.
            CONFIDENCE_SCORING_VERSION,
            str(incident.service_name or "").strip().lower(),
            incident_description,
            ",".join(sorted(evidence)),
        ])

        evidence_signature = hashlib.sha256(
            signature_material.encode("utf-8")
        ).hexdigest()

        if logs:
            print("\nLOG CONTEXT")
            print(log_context)
            print("\nEVIDENCE")
            print(evidence)

        # Reuse a report only when the incident and evidence match.
        if (
            existing_report is not None
            and existing_report.evidence_signature == evidence_signature
        ):
            return {
                "message": (
                    "RCA report already exists for the current log evidence"
                ),
                "analysis_source": analysis_source_for(
                    existing_report.model_name
                ),
                "logs_analyzed": len(logs),
                "report": serialize_report(existing_report),
            }

        baseline_analysis = baseline_rca(incident, logs)

        analysis = baseline_analysis
        analysis_source = "rule-based"
        model_name = "rule-based-fallback"

        # Check historical RCA solutions.
        if logs:
            historical_report = find_historical_rca(
                db,
                evidence_signature,
                incident.service_name,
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
                    # Score against this incident's logs rather than
                    # copying the old report's number.
                    "confidence_score": estimate_confidence(
                        incident, log_context,
                    ),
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

        # Hugging Face RCA.
        if should_use_huggingface_rca():

            print("\n" + "=" * 80)
            print("HUGGING FACE RCA ENABLED")
            print("=" * 80)

            try:
                if logs:
                    log_context = build_log_context(logs)
                else:
                    log_context = build_incident_context(incident)

                print(f"Generating RCA for incident {incident.id}")
                print(f"Service: {incident.service_name}")

                model_analysis = generate_huggingface_rca(
                    incident,
                    log_context,
                    has_logs=bool(logs),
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

        report_data = {
            "incident_id": incident.id,
            "alert": analysis["alert"],
            "severity": analysis["severity"],
            "root_cause": analysis["root_cause"],
            "recommendation": analysis["recommendation"],
            "confidence_score": analysis["confidence_score"],
            "model_name": model_name,
            "evidence_signature": evidence_signature,
        }

        if existing_report is not None:
            for field, value in report_data.items():
                setattr(existing_report, field, value)

            report = existing_report

        else:
            report = Report(**report_data)
            db.add(report)

        db.commit()
        db.refresh(report)

        return {
            "message": "RCA report generated successfully",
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
        "similarity_score": 100 if source == "HISTORY" else None,
        "root_cause": report.root_cause,
        "recommendation": report.recommendation,
        "confidence_score": report.confidence_score,
        "model_name": report.model_name,
        "report_id": report.id,
    }


def analyze_log_without_incident(db, log):
    """
    Generate or retrieve RCA for a log not linked to an incident.
    """

    existing_report = db.scalar(
        select(Report)
        .where(Report.log_id == log.id)
        .order_by(Report.generated_at.desc())
    )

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
            "RCA already exists for this log",
        )

    log_context = build_log_context([log])

    evidence_signature = (
        ",".join(extract_evidence(log_context)) or None
    )

    pseudo_incident = SimpleNamespace(
        id=None,
        service_name=log.service_name,
        severity=log.severity,
        root_cause=log.message,
    )

    baseline_analysis = baseline_rca(
        pseudo_incident,
        [log],
    )

    analysis = baseline_analysis
    model_name = "rule-based-fallback"
    source = "NEW"
    status_message = "RCA report generated"

    historical_report = find_historical_rca(
        db,
        evidence_signature,
        log.service_name,
    )

    if historical_report is not None:

        logger.info(
            "Historical RCA match found for log %s",
            log.id,
        )

        analysis = {
            "root_cause": historical_report.root_cause,
            "recommendation": historical_report.recommendation,
            "confidence_score": estimate_confidence(
                pseudo_incident, log_context,
            ),
        }

        model_name = "historical-rca-cache"
        source = "HISTORY"
        status_message = "Historical RCA solution reused"

    else:

        if should_use_huggingface_rca():
            try:
                model_analysis = generate_huggingface_rca(
                    pseudo_incident,
                    log_context,
                )

                analysis = model_analysis

                model_name = model_analysis.get(
                    "model_name",
                    "Qwen/Qwen2.5-1.5B-Instruct",
                )

                logger.info(
                    "Hugging Face RCA completed for log %s",
                    log.id,
                )

            except Exception:
                logger.exception(
                    "Hugging Face RCA failed for log %s. "
                    "Using rule-based fallback.",
                    log.id,
                )

                analysis = baseline_analysis
                model_name = "rule-based-fallback"

    report_data = {
        "log_id": log.id,
        "incident_id": None,
        "alert": baseline_analysis["alert"],
        "severity": log.severity,
        "root_cause": analysis["root_cause"],
        "recommendation": analysis["recommendation"],
        "confidence_score": analysis["confidence_score"],
        "model_name": model_name,
        "evidence_signature": evidence_signature,
    }

    if existing_report is not None:

        for field, value in report_data.items():
            setattr(existing_report, field, value)

        report = existing_report

    else:
        report = Report(**report_data)
        db.add(report)

    db.commit()
    db.refresh(report)

    logger.info(
        "RCA report %s saved for log %s using %s",
        report.id,
        log.id,
        model_name,
    )

    return report, source, status_message


def analyze_latest_error_log():
    """
    Pick the newest genuine ERROR/CRITICAL application log.
    Exclude known AI-RCA test logs and check RCA history first.
    """

    db = SessionLocal()

    try:
        latest_log = db.scalar(
            select(Log)
            .where(
                Log.severity.in_(["ERROR", "CRITICAL"]),
                ~Log.message.ilike("%AI-RCA TEST%"),
                ~Log.message.ilike("%automatic notification test%"),
                ~Log.message.ilike("%NTFY integration test%"),
                ~Log.service_name.ilike("%RCA-With-Logs-Test%"),
            )
            .order_by(Log.timestamp.desc(), Log.id.desc())
            .limit(1)
        )

        if latest_log is None:
            return None

        if latest_log.incident_id is not None:

            log_data = serialize_log(latest_log)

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
            db,
            latest_log,
        )

        return build_latest_error_response(
            latest_log,
            report,
            source,
            status_message,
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

            if (
                report_record is not None
                and report_record.log_id is None
            ):
                report_record.log_id = log.id
                db.commit()
                db.refresh(report_record)

            if report_record is not None:
                report_data = {
                    **report_data,
                    "log_id": report_record.log_id,
                }

            return {
                "message": result["message"],
                "analysis_source": result["analysis_source"],
                "logs_analyzed": result["logs_analyzed"],
                "log": serialize_log(log),
                "report": report_data,
            }

        # Case 2: Log is not linked to an incident.
        report, source, status_message = analyze_log_without_incident(
            db,
            log,
        )

        report_data = serialize_report(report)
        report_data["log_id"] = report.log_id

        return {
            "message": status_message,
            "analysis_source": source,
            "logs_analyzed": 1,
            "log": serialize_log(log),
            "report": report_data,
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()