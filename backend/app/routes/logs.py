from fastapi import APIRouter

router = APIRouter()


@router.get("/")
def get_logs():
    return [
        {
            "id": 1,
            "service": "crm-api",
            "status_code": 503,
            "message": "Database timeout"
        },
        {
            "id": 2,
            "service": "auth-service",
            "status_code": 500,
            "message": "Internal server error"
        }
    ]