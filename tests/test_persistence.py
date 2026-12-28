import unittest

from app.database import SQLiteDatabase
from app.models import ServiceListing
from app.repositories import AuditRepository, ReportRepository, ServiceRepository, ConcurrentUpdateError


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.db = SQLiteDatabase(":memory:")
        self.services = ServiceRepository(self.db)
        self.reports = ReportRepository(self.db)
        self.audit = AuditRepository(self.db)

    def tearDown(self):
        self.db.close()

    def test_service_round_trip_and_version_guard(self):
        created = self.services.create(ServiceListing(
            name="Public Water Point", category="water", latitude=26.85,
            longitude=80.94, address="Ward 12",
        ))
        self.assertEqual(self.services.get(created.id).name, "Public Water Point")
        from dataclasses import replace
        changed = replace(created, name="Updated Water Point", version=2)
        saved = self.services.save(changed, expected_version=1)
        self.assertEqual(saved.version, 2)
        with self.assertRaises(ConcurrentUpdateError):
            self.services.save(replace(saved, version=3), expected_version=1)

    def test_report_and_audit_persistence(self):
        service = self.services.create(ServiceListing(
            name="Clinic", category="healthcare", latitude=26.8,
            longitude=80.9, address="Ward 3",
        ))
        report = self.reports.create(__import__("app.models", fromlist=["CommunityReport"]).CommunityReport(
            service_id=service.id, reason="incorrect_hours",
        ))
        self.assertEqual(self.reports.get(report.id).reason, "incorrect_hours")
        self.audit.record(actor="tester", action="created", entity_type="service", entity_id=service.id)
        self.assertEqual(self.db._connection.execute("SELECT COUNT(*) FROM audit_events").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
