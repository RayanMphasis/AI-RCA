from fastapi import APIRouter

router = APIRouter()


@router.get("/")
def get_reports():
    return [
        {
            "id": 1,
            "incident_id": 101,
            "root_cause": "Database timeout",
            "recommendation": "Optimize slow queries",
            "confidence": 0.92
        },
        {
            "id": 2,
            "incident_id": 102,
            "root_cause": "API gateway latency",
            "recommendation": "Increase timeout threshold",
            "confidence": 0.87
        }
    ]