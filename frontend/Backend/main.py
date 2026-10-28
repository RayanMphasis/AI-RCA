from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

sample_logs = [
    {
        "id": 1,
        "service": "User API",
        "level": "ERROR",
        "message": "Database connection timeout"
    },
    {
        "id": 2,
        "service": "Payment Service",
        "level": "WARNING",
        "message": "High CPU usage detected"
    },
    {
        "id": 3,
        "service": "Auth Service",
        "level": "ERROR",
        "message": "JWT token validation failed"
    },
    {
        "id": 4,
        "service": "Notification Service",
        "level": "INFO",
        "message": "Emails sent successfully"
    }
]

@app.get("/dashboard")
def dashboard():
    total_logs = len(sample_logs)
    total_errors = len([x for x in sample_logs if x["level"]=="ERROR"])
    total_warnings = len([x for x in sample_logs if x["level"]=="WARNING"])

    return {
        "total_logs": total_logs,
        "total_errors": total_errors,
        "total_warnings": total_warnings,
        "rca_findings": total_errors
    }

@app.get("/logs")
def logs():
    return sample_logs

@app.get("/logs")
def get_logs():
    return {
        "status": "success",
        "message": "API Working"}

@app.get("/analysis")
def analysis():

    root_causes = []

    for log in sample_logs:

        if "Database" in log["message"]:
            root_causes.append({
                "root_cause":
                "Database Connectivity Issue"
            })

        elif "CPU" in log["message"]:
            root_causes.append({
                "root_cause":
                "Infrastructure Overload"
            })

        elif "JWT" in log["message"]:
            root_causes.append({
                "root_cause":
                "Authentication Configuration Issue"
            })

    return root_causes
@app.get("/reports")
def reports():

    return [

        {
            "name":"Daily RCA Report",
            "date":"2026-10-27"
        },

        {
            "name":"Weekly RCA Report",
            "date":"2026-10-27"
        }

    ]
@app.get("/alerts")
def alerts():

    return [

        {
            "time":"10:30",
            "alert":"503 Error",
            "status":"Open"
        },

        {
            "time":"09:15",
            "alert":"High Memory Usage",
            "status":"Resolved"
        }

    ]