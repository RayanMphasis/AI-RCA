from database import supabase

def get_reports():

    response = (
        supabase
        .table("reports")
        .select("*")
        .execute()
    )

    return response.data