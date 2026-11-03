from pydantic import BaseModel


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


class LogCreate(BaseModel):
    incident_id: int
    service_name: str
    severity: str
    status_code: int
    latency_ms: float
    cpu_usage: float
    memory_usage: float
    message: str