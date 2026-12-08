
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Boolean
)

from database import Base


def utc_now():
    return datetime.now(timezone.utc)


class Log(Base):
    __tablename__ = "logs"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    incident_id = Column(
        Integer,
        ForeignKey("incidents.id"),
        nullable=True,
        index=True
    )

    timestamp = Column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
        index=True
    )

    service_name = Column(
        String(100),
        nullable=False,
        default="unknown",
        index=True
    )

    severity = Column(
        String(20),
        nullable=False,
        default="INFO",
        index=True
    )

    status_code = Column(
        Integer,
        nullable=True,
        index=True
    )

    latency_ms = Column(
        Float,
        nullable=True
    )

    cpu_usage = Column(
        Float,
        nullable=True
    )

    memory_usage = Column(
        Float,
        nullable=True
    )

    message = Column(
        Text,
        nullable=False
    )


class Incident(Base):
    __tablename__ = "incidents"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    service_name = Column(
        String(100),
        nullable=False,
        index=True
    )

    root_cause = Column(
        Text,
        nullable=False
    )

    severity = Column(
        String(20),
        nullable=False,
        index=True
    )

    status = Column(
        String(30),
        nullable=False,
        default="OPEN",
        index=True
    )

    anomaly_score = Column(
        Float,
        nullable=True
    )

    created_at = Column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
        index=True
    )


class Recommendation(Base):
    __tablename__ = "recommendations"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    incident_id = Column(
        Integer,
        ForeignKey("incidents.id"),
        nullable=True,
        index=True
    )

    recommendation = Column(
        Text,
        nullable=False
    )

    confidence_score = Column(
        Float,
        nullable=True
    )

    created_at = Column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )


class Report(Base):
    __tablename__ = "reports"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    log_id = Column(
        Integer,
        nullable=True,
        index=True
    )

    incident_id = Column(
        Integer,
        ForeignKey("incidents.id"),
        nullable=True,
        index=True
    )

    alert = Column(
        Text,
        nullable=True
    )

    severity = Column(
        String(20),
        nullable=True
    )

    root_cause = Column(
        Text,
        nullable=False
    )

    recommendation = Column(
        Text,
        nullable=True
    )

    confidence_score = Column(
        Float,
        nullable=True
    )

    model_name = Column(
        String(150),
        nullable=True
    )

    generated_at = Column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )

    category = Column(
        String(50),
        nullable=True
    )

    evidence_signature = Column(
        String(500),
        nullable=True
    )


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    log_id = Column(
        Integer,
        ForeignKey("logs.id"),
        nullable=False,
        unique=True,
        index=True
    )

    service_name = Column(
        String(100),
        nullable=False
    )

    severity = Column(
        String(20),
        nullable=False,
        index=True
    )

    message = Column(
        Text,
        nullable=False
    )

    status = Column(
        String(30),
        nullable=False,
        default="NEW",
        index=True
    )

    email_status = Column(
        String(20),
        nullable=False,
        default="PENDING"
    )

    teams_status = Column(
        String(20),
        nullable=False,
        default="PENDING"
    )

    created_at = Column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
        index=True
    )

    acknowledged_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    resolved_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    email_error = Column(
        Text,
        nullable=True
    )

    teams_error = Column(
        Text,
        nullable=True
    )

    email_attempts = Column(
        Integer,
        default=0
    )

    teams_attempts = Column(
        Integer,
        default=0
    )

    ntfy_status = Column(
        String(20),
        default="PENDING",
        nullable=False
    )

    ntfy_error = Column(
        Text,
        nullable=True
    )

    ntfy_attempts = Column(
        Integer,
        default=0
    )
class User(Base):
    __tablename__ = "users"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    username = Column(
        String(100),
        nullable=False,
        unique=True,
        index=True
    )

    email = Column(
        String(255),
        nullable=False,
        unique=True,
        index=True
    )

    password_hash = Column(
        String(255),
        nullable=False
    )

    role = Column(
        String(20),
        nullable=False,
        default="DEVELOPER"
    )

    is_active = Column(
        Boolean,
        nullable=False,
        default=True
    )

    created_at = Column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )

    updated_at = Column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False
    )


class ActivityLog(Base):
    __tablename__ = "activity_logs"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=True
    )

    username = Column(String(100), nullable=False)

    action = Column(String(100), nullable=False)

    description = Column(Text, nullable=True)

    ip_address = Column(String(50), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )

