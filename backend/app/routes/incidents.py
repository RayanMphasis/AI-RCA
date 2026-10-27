from fastapi import APIRouter

router = APIRouter()


@router.get("/")
def get_incidents():
    return [
        {
            "id": 1,
            "incident": "503 Error Spike",
            "severity": "HIGH",
            "service": "crm-api"
        },
        {
            "id": 2,
            "incident": "Database Latency Spike",
            "severity": "MEDIUM",
            "service": "postgres"
        }
    ]