import unittest

from app.analytics.service_coverage import coverage_summary
from app.models import CommunityReport, ServiceListing


class AnalyticsTests(unittest.TestCase):
    def test_coverage_summary(self):
        services = [
            ServiceListing(name="Tap", category="water", latitude=0, longitude=0, address="A",
                           status="verified"),
            ServiceListing(name="Clinic", category="healthcare", latitude=0, longitude=1, address="B"),
        ]
        reports = [CommunityReport(service_id=1, reason="closed")]
        result = coverage_summary(services, reports, area_km2=10, population=5000)
        self.assertEqual(result["total_services"], 2)
        self.assertEqual(result["verified_services"], 1)
        self.assertEqual(result["services_per_km2"], 0.2)
        self.assertEqual(result["services_per_1000_residents"], 0.4)
        self.assertEqual(result["reports"]["open"], 1)

    def test_no_services_does_not_divide_by_zero(self):
        self.assertEqual(coverage_summary([])["verification_rate_pct"], 0)

    def test_invalid_area_is_rejected(self):
        with self.assertRaises(ValueError):
            coverage_summary([], area_km2=0)


if __name__ == "__main__":
    unittest.main()
