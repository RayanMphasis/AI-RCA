class Incident:

    def __init__(self, service, root_cause, severity):
        self.service = service
        self.root_cause = root_cause
        self.severity = severity

    def to_dict(self):
        return {
            "service": self.service,
            "root_cause": self.root_cause,
            "severity": self.severity
        }