from pydantic import BaseModel
from enum import Enum


class RCACategory(str, Enum):
    MEMORY = "MEMORY"
    DATABASE = "DATABASE"
    CACHE = "CACHE"
    APPLICATION = "APPLICATION"
    KUBERNETES = "KUBERNETES"
    DEPENDENCY = "DEPENDENCY"
    UNKNOWN = "UNKNOWN"

class IncidentCreate(BaseModel):
    service_name: str
    severity: str
    root_cause: str
    status: str


class RecommendationCreate(BaseModel):
    incident_id: int
    recommendation: str
    confidence_score: float

class ReportCreate(BaseModel):
    alert: str
    severity: str
    root_cause: str
    category: RCACategory


class LogCreate(BaseModel):
    incident_id: int
    service_name: str
    severity: str
    status_code: int
    latency_ms: float
    cpu_usage: float
    memory_usage: float
    message: str