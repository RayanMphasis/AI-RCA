import os
import unittest

from database import Base, SessionLocal, engine
from db_models import Incident, Log
from services.anomaly_service import create_or_link_incident
from services.huggingface_service import should_use_huggingface_rca
from services.rca_service import baseline_rca


class AnomalyServiceTests(unittest.TestCase):
    def setUp(self):
        Base.metadata.create_all(bind=engine)
        self.db = SessionLocal()
        self.db.query(Log).delete()
        self.db.query(Incident).delete()
        self.db.commit()

    def tearDown(self):
        self.db.close()

    def test_create_or_link_incident_uses_service_name_field(self):
        log = Log(
            service_name="payment-service",
            severity="ERROR",
            status_code=500,
            latency_ms=3200.0,
            cpu_usage=91.0,
            memory_usage=82.0,
            message="Database connection timeout"
        )

        incident, created = create_or_link_incident(self.db, log, -0.42)

        self.assertTrue(created)
        self.assertEqual(incident.service_name, "payment-service")
        self.assertEqual(log.incident_id, incident.id)

    def test_huggingface_rca_is_disabled_by_default(self):
        original = os.environ.get("USE_HUGGINGFACE_RCA")
        os.environ.pop("USE_HUGGINGFACE_RCA", None)

        try:
            self.assertFalse(should_use_huggingface_rca())
            os.environ["USE_HUGGINGFACE_RCA"] = "true"
            self.assertTrue(should_use_huggingface_rca())
        finally:
            if original is None:
                os.environ.pop("USE_HUGGINGFACE_RCA", None)
            else:
                os.environ["USE_HUGGINGFACE_RCA"] = original

    def test_baseline_rca_uses_service_context_even_with_same_message(self):
        incident_a = type("IncidentStub", (), {"severity": "High", "service_name": "payment-service", "root_cause": "Database connection timeout"})()
        incident_b = type("IncidentStub", (), {"severity": "High", "service_name": "user-service", "root_cause": "Database connection timeout"})()

        logs_a = [
            type("LogStub", (), {"message": "Database connection timeout", "service_name": "payment-service", "severity": "ERROR", "status_code": 500, "latency_ms": 2000, "cpu_usage": 80, "memory_usage": 70})()
        ]
        logs_b = [
            type("LogStub", (), {"message": "Database connection timeout", "service_name": "user-service", "severity": "ERROR", "status_code": 500, "latency_ms": 2000, "cpu_usage": 80, "memory_usage": 70})()
        ]

        result_a = baseline_rca(incident_a, logs_a)
        result_b = baseline_rca(incident_b, logs_b)

        self.assertNotEqual(result_a["root_cause"], result_b["root_cause"])
        self.assertIn("payment-service", result_a["root_cause"])
        self.assertIn("user-service", result_b["root_cause"])

    def test_network_issue_is_service_specific(self):
        incident_payment = type("IncidentStub", (), {"severity": "High", "service_name": "payment-service", "root_cause": "Network issue"})()
        incident_user = type("IncidentStub", (), {"severity": "High", "service_name": "user-service", "root_cause": "Network issue"})()

        logs_payment = [
            type("LogStub", (), {"message": "Network issue", "service_name": "payment-service", "severity": "ERROR", "status_code": 504, "latency_ms": 3200, "cpu_usage": 60, "memory_usage": 65})()
        ]
        logs_user = [
            type("LogStub", (), {"message": "Network issue", "service_name": "user-service", "severity": "ERROR", "status_code": 504, "latency_ms": 2800, "cpu_usage": 58, "memory_usage": 63})()
        ]

        result_payment = baseline_rca(incident_payment, logs_payment)
        result_user = baseline_rca(incident_user, logs_user)

        self.assertIn("payment-service", result_payment["root_cause"])
        self.assertIn("user-service", result_user["root_cause"])
        self.assertNotEqual(result_payment["root_cause"], result_user["root_cause"])


if __name__ == "__main__":
    unittest.main()
