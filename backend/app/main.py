from fastapi import FastAPI

from app.routes.logs import router as logs_router
from app.routes.incidents import router as incidents_router
from app.routes.reports import router as reports_router

app = FastAPI(
    title="AI Powered RCA Backend",
    version="1.0.0"
)

app.include_router(
    logs_router,
    prefix="/logs",
    tags=["Logs"]
)

app.include_router(
    incidents_router,
    prefix="/incidents",
    tags=["Incidents"]
)

app.include_router(
    reports_router,
    prefix="/reports",
    tags=["Reports"]
)

@app.get("/")
def home():
    return {
        "message": "AI Powered RCA Backend Running"
    }