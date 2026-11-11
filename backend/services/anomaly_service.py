from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from sqlalchemy import select

from database import SessionLocal
from db_models import Incident, Log


MINIMUM_LOGS = 20
CONTAMINATION = 0.07

FEATURE_NAMES = [
    "latency_ms",
    "cpu_usage",
    "memory_usage",
    "is_server_error"
]


def build_features(log):
    status_code = log.status_code or 0

    return [
        float(log.latency_ms or 0),
        float(log.cpu_usage or 0),
        float(log.memory_usage or 0),
        1.0 if status_code >= 500 else 0.0
    ]


def determine_severity(log):
    latency = float(log.latency_ms or 0)
    status_code = int(log.status_code or 0)
    severity = str(log.severity or "").upper()

    if (
        severity == "CRITICAL"
        or status_code == 503
        or latency >= 5000
    ):
        return "Critical"

    return "High"


def determine_root_cause(log):
    service = str(
        log.service_name or ""
    ).lower()

    message = str(
        log.message or ""
    ).lower()

    if (
        service == "database"
        or "database" in message
        or "query" in message
    ):
        return (
            "Probable database query timeout "
            "or resource bottleneck"
        )

    if (
        service == "payment-service"
        or "payment" in message
    ):
        return (
            "Probable payment-service timeout "
            "or downstream dependency failure"
        )

    if (
        "upstream" in message
        or status_is_gateway_error(
            log.status_code
        )
    ):
        return "Probable upstream service failure"

    return (
        "Abnormal latency and resource "
        "utilization detected"
    )


def status_is_gateway_error(status_code):
    return status_code in {
        502,
        503,
        504
    }


def serialize_detection(log, score):
    return {
        "log_id": log.id,
        "service_name": log.service_name,
        "severity": log.severity,
        "status_code": log.status_code,
        "latency_ms": log.latency_ms,
        "cpu_usage": log.cpu_usage,
        "memory_usage": log.memory_usage,
        "message": log.message,
        "anomaly_score": round(
            float(score),
            6
        )
    }


def find_open_incident(db, service_name):
    return db.scalar(
        select(Incident)
        .where(
            Incident.service_name == service_name,
            Incident.status == "OPEN"
        )
        .order_by(
            Incident.created_at.desc()
        )
    )


def create_or_link_incident(
    db,
    log,
    anomaly_score
):
    existing_incident = find_open_incident(
        db,
        log.service_name
    )

    if existing_incident:
        log.incident_id = existing_incident.id

        return existing_incident, False

    incident = Incident(
        service_name=log.service_name,
        root_cause=determine_root_cause(log),
        severity=determine_severity(log),
        status="OPEN",
        anomaly_score=float(anomaly_score)
    )

    db.add(incident)
    db.flush()

    log.incident_id = incident.id

    return incident, True


def detect_anomalies():
    db = SessionLocal()

    try:
        logs = db.scalars(
            select(Log)
            .where(Log.incident_id.is_(None))
            .order_by(Log.timestamp.asc())
        ).all()

        if len(logs) < MINIMUM_LOGS:
            return {
                "message": (
                    f"At least {MINIMUM_LOGS} "
                    "unprocessed logs are required"
                ),
                "total_logs_evaluated": len(logs),
                "anomalies_detected": 0,
                "incidents_created": 0,
                "results": []
            }

        raw_features = [
            build_features(log)
            for log in logs
        ]

        scaler = StandardScaler()
        features = scaler.fit_transform(
            raw_features
        )

        model = IsolationForest(
            n_estimators=200,
            contamination=CONTAMINATION,
            random_state=42
        )

        predictions = model.fit_predict(
            features
        )

        anomaly_scores = (
            model.decision_function(features)
        )

        results = []
        incidents_created = 0
        incidents_reused = 0

        for log, prediction, score in zip(
            logs,
            predictions,
            anomaly_scores
        ):
            if prediction != -1:
                continue

            _, was_created = (
                create_or_link_incident(
                    db,
                    log,
                    score
                )
            )

            if was_created:
                incidents_created += 1
            else:
                incidents_reused += 1

            results.append(
                serialize_detection(
                    log,
                    score
                )
            )

        db.commit()

        return {
            "total_logs_evaluated": len(logs),
            "anomalies_detected": len(results),
            "incidents_created": incidents_created,
            "incidents_reused": incidents_reused,
            "contamination": CONTAMINATION,
            "features": FEATURE_NAMES,
            "results": results
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()