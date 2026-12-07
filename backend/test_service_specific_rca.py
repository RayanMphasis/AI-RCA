"""
Guards against "copy-paste" RCA reports.

The same evidence on different services must share the core remediation
for the failure signal (consistency) but add service-specific business
steps (so reports are not identical apart from the service name).

Run from the backend directory:
    python -m unittest test_service_specific_rca -v
"""
import itertools
import re
import unittest

from services.huggingface_service import (
    SERVICE_PROFILES,
    SIGNAL_PLAYBOOKS,
    _format,
    build_playbook_rca,
    format_recommendation,
    get_canonical_rca,
    get_service_profile,
)

# One representative service per profile, plus one that matches no profile.
PROFILED_SERVICES = [
    "payment-service",
    "user-service",
    "order-service",
    "inventory-service",
    "api-gateway",
    "notification-service",
    "search-service",
    "postgres-db",
]
UNPROFILED_SERVICE = "tower-service"

KNOWN_SIGNALS = [s for s in SIGNAL_PLAYBOOKS if s != "unknown"]

# What each service's DB-pool report must mention on top of the core steps.
EXPECTED_DB_TERMS = {
    "payment-service": ["payment", "pending"],
    "user-service": ["login", "session", "profile"],
    "order-service": ["order", "inventory reservation"],
    "notification-service": ["notification", "queue"],
}


class FakeIncident:
    def __init__(self, service, message="Database connection timeout"):
        self.service_name = service
        self.root_cause = message


def rca(service, evidence, message="Database connection timeout"):
    return build_playbook_rca(FakeIncident(service, message), evidence)


def plan_text(result):
    return format_recommendation(
        result["summary"], result["steps"], result["validation"], result["prevention"]
    )


def normalize(text, service):
    """Remove the service name so two reports can be compared on content."""
    text = text.replace(service, "<service>").lower()
    return re.sub(r"\s+", " ", text).strip()


class ServiceSpecificRcaTests(unittest.TestCase):

    def test_profiled_services_resolve_to_distinct_profiles(self):
        profiles = [get_service_profile(s) for s in PROFILED_SERVICES]
        self.assertTrue(all(profiles), "every test service should match a profile")
        self.assertEqual(
            len({id(p) for p in profiles}), len(SERVICE_PROFILES),
            "each profile should be exercised by exactly one test service",
        )
        self.assertIsNone(get_service_profile(UNPROFILED_SERVICE))

    def test_no_duplicate_reports_across_services(self):
        """Same signal + different service must not give the same report."""
        for signal in KNOWN_SIGNALS:
            reports = {
                service: normalize(plan_text(rca(service, [signal])), service)
                for service in PROFILED_SERVICES + [UNPROFILED_SERVICE]
            }
            for a, b in itertools.combinations(reports, 2):
                with self.subTest(signal=signal, services=(a, b)):
                    self.assertNotEqual(
                        reports[a], reports[b],
                        f"{a} and {b} got identical {signal} reports",
                    )

    def test_service_specific_steps_and_checks_differ(self):
        """Steps, validation and prevention each carry service content."""
        evidence = ["connection_pool_exhaustion", "request_timeout"]
        for section in ("steps", "validation"):
            seen = {}
            for service in PROFILED_SERVICES:
                key = tuple(normalize(i, service) for i in rca(service, evidence)[section])
                with self.subTest(section=section, service=service):
                    self.assertNotIn(
                        key, seen,
                        f"{service} {section} duplicate {seen.get(key)}",
                    )
                seen[key] = service

    def test_core_remediation_is_shared(self):
        """Every service keeps the full core playbook for the signal."""
        for signal in KNOWN_SIGNALS:
            playbook = SIGNAL_PLAYBOOKS[signal]
            for service in PROFILED_SERVICES + [UNPROFILED_SERVICE]:
                profile = get_service_profile(service)
                focus = profile["focus"] if profile else "highest-traffic"
                result = rca(service, [signal])
                with self.subTest(signal=signal, service=service):
                    for step in _format(playbook["steps"], service, focus):
                        self.assertIn(step, result["steps"])
                    for check in _format(playbook["validation"], service, focus):
                        self.assertIn(check, result["validation"])

    def test_expected_business_checks_for_db_incident(self):
        evidence = ["connection_pool_exhaustion", "request_timeout"]
        for service, terms in EXPECTED_DB_TERMS.items():
            text = plan_text(rca(service, evidence)).lower()
            for term in terms:
                with self.subTest(service=service, term=term):
                    self.assertIn(term, text)

    def test_db_incident_on_payment_service_has_no_gateway_actions(self):
        text = plan_text(
            rca("payment-service", ["connection_pool_exhaustion", "request_timeout"])
        ).lower()
        self.assertNotIn("psp", text)
        self.assertNotIn("payment gateway", text)

    def test_gateway_evidence_adds_gateway_actions(self):
        result = rca(
            "payment-service",
            ["payment_gateway_failure", "upstream_failure"],
            message="Payment gateway timeout, PSP unavailable",
        )
        self.assertEqual(result["primary_signal"], "payment_gateway_failure")
        self.assertIn("psp", plan_text(result).lower())

    def test_canonical_path_is_service_specific(self):
        """The canonical shortcut must not bypass the service layer."""
        evidence = ["connection_pool_exhaustion", "request_timeout"]
        payment = get_canonical_rca(evidence, FakeIncident("payment-service"))
        user = get_canonical_rca(evidence, FakeIncident("user-service"))
        self.assertNotEqual(
            normalize(payment["recommendation"], "payment-service"),
            normalize(user["recommendation"], "user-service"),
        )

    def test_profile_impact_keys_are_real_categories(self):
        categories = {p["category"] for p in SIGNAL_PLAYBOOKS.values()} | {"default"}
        for profile in SERVICE_PROFILES:
            for key in profile["impact"]:
                with self.subTest(profile=profile["keywords"][0], key=key):
                    self.assertIn(key, categories)
            self.assertIn("default", profile["impact"])

    def test_no_duplicate_items_within_a_report(self):
        for signal in KNOWN_SIGNALS:
            for service in PROFILED_SERVICES:
                result = rca(service, [signal])
                for section in ("steps", "validation", "prevention"):
                    items = [i.lower() for i in result[section]]
                    with self.subTest(signal=signal, service=service, section=section):
                        self.assertEqual(len(items), len(set(items)))


if __name__ == "__main__":
    unittest.main()
