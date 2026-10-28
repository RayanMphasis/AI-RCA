INCIDENTS = []


def save_incident(incident):
    INCIDENTS.append(incident)


def get_saved_incidents():
    return INCIDENTS