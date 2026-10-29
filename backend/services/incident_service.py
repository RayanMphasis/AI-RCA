from app.database import supabase


def get_all_incidents():

    response = (
        supabase
        .table("incidents")
        .select("*")
        .execute()
    )

    return response.data


def create_new_incident():

    data = {
        "service": "payment",
        "root_cause": "Database Issue",
        "severity": "High"
    }

    response = (
        supabase
        .table("incidents")
        .insert(data)
        .execute()
    )

    return response.data


def get_incident_history():

    response = (
        supabase
        .table("incidents")
        .select("*")
        .order("created_at", desc=True)
        .execute()
    )

    return response.data