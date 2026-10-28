from incident_manager import get_incidents
from repository.incident_repository import (
    get_saved_incidents,
    save_incident
)
from incident_creator import create_incident


def get_all_incidents():

    incidents = get_saved_incidents()

    if incidents:
        return incidents

    return get_incidents()


def create_new_incident():

    incident = create_incident()

    save_incident(
        incident.to_dict()
    )

    return incident.to_dict()

def get_incident_history():

    return get_saved_incidents()