from models.incident import Incident


def get_incidents():

    incidents = [
        Incident(
            "payment",
            "Database Issue",
            "High"
        ),
        Incident(
            "user",
            "Network Issue",
            "Medium"
        ),
        Incident(
            "order",
            "Memory Issue",
            "High"
        )
    ]

    return [incident.to_dict() for incident in incidents]