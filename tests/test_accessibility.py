import unittest

from app.accessibility.service_filters import accessibility_coverage, filter_accessible_services
from app.models import AccessibilityFeatures, ServiceListing


class AccessibilityTests(unittest.TestCase):
    def setUp(self):
        self.items = [
            ServiceListing(name="A", category="healthcare", latitude=0, longitude=0, address="A",
                           status="verified", accessibility=AccessibilityFeatures(
                               wheelchair_accessible=True, step_free_access=True)),
            ServiceListing(name="B", category="pharmacy", latitude=0, longitude=0, address="B",
                           status="pending", accessibility=AccessibilityFeatures(wheelchair_accessible=True)),
        ]

    def test_verified_and_multi_feature_filter(self):
        found = filter_accessible_services(
            self.items, wheelchair_accessible=True, step_free_access=True
        )
        self.assertEqual([item.name for item in found], ["A"])

    def test_can_include_unverified_records(self):
        found = filter_accessible_services(self.items, verified_only=False)
        self.assertEqual(len(found), 2)

    def test_coverage_handles_empty_input(self):
        self.assertEqual(accessibility_coverage([])["wheelchair_accessible"]["percentage"], 0.0)


if __name__ == "__main__":
    unittest.main()
