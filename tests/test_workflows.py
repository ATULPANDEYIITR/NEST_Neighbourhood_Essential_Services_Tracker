import unittest

from app.database import SQLiteDatabase
from app.models import ServiceListing
from app.repositories import AuditRepository, ReportRepository, ServiceRepository
from app.reports import ReportManager
from app.services import ServiceCatalog
from app.services.verification import DuplicateListingError, VerificationService


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.db = SQLiteDatabase(":memory:")
        self.service_repo = ServiceRepository(self.db)
        self.report_repo = ReportRepository(self.db)
        self.catalog = ServiceCatalog(
            self.service_repo, self.report_repo, AuditRepository(self.db)
        )
        self.verification = VerificationService(self.catalog)
        self.reports = ReportManager(self.catalog, self.report_repo)

    def tearDown(self):
        self.db.close()

    def create(self, name="Ward Pharmacy"):
        return self.catalog.create_service({
            "name": name, "category": "pharmacy", "latitude": 26.85,
            "longitude": 80.94, "address": "Ward 12",
        })

    def test_verification_records_verified_status(self):
        item = self.create()
        result = self.verification.verify(item.id, actor="operator-1")
        self.assertEqual(result.status.value, "verified")
        self.assertTrue(result.verified_at)

    def test_duplicate_requires_operator_override(self):
        first = self.create()
        second = self.create()
        with self.assertRaises(DuplicateListingError):
            self.verification.verify(second.id, actor="operator-1")
        verified = self.verification.verify(second.id, actor="operator-1", allow_duplicates=True)
        self.assertEqual(verified.status.value, "verified")

    def test_report_workflow(self):
        service = self.create()
        report = self.reports.submit(service.id, "incorrect_hours", "Closing time changed")
        resolved = self.reports.review(report.id, "resolved", actor="operator-1")
        self.assertEqual(resolved.status.value, "resolved")
        self.assertIsNotNone(resolved.resolved_at)

    def test_report_for_missing_service_fails(self):
        with self.assertRaises(LookupError):
            self.reports.submit(999, "closed")


if __name__ == "__main__":
    unittest.main()
