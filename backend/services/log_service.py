from database import supabase

def get_logs():

    response = (
        supabase
        .table("logs")
        .select("*")
        .execute()
    )

    return response.data