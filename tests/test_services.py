import unittest

from app.database import SQLiteDatabase
from app.repositories import AuditRepository, ReportRepository, ServiceRepository
from app.services import ServiceCatalog
from app.repositories import ConcurrentUpdateError


class ServiceCatalogTests(unittest.TestCase):
    def setUp(self):
        self.database = SQLiteDatabase(":memory:")
        self.repository = ServiceRepository(self.database)
        self.catalog = ServiceCatalog(
            self.repository,
            ReportRepository(self.database),
            AuditRepository(self.database),
        )

    def tearDown(self):
        self.database.close()

    def test_create_read_filter_and_update(self):
        item = self.catalog.create_service({
            "name": "Neighbourhood Tap", "category": "water",
            "latitude": 26.84, "longitude": 80.94, "address": "Ward 8",
        })
        self.assertEqual(self.catalog.get_service(item.id).name, "Neighbourhood Tap")
        self.assertEqual(len(self.catalog.list_services(category="water")), 1)
        updated = self.catalog.update_service(item.id, {"name": "Ward Tap"})
        self.assertEqual(updated.version, 2)
        self.assertEqual(updated.name, "Ward Tap")

    def test_unknown_resource_and_protected_fields(self):
        with self.assertRaises(LookupError):
            self.catalog.get_service(999)
        item = self.catalog.create_service({
            "name": "Clinic", "category": "healthcare",
            "latitude": 26.84, "longitude": 80.94, "address": "Ward 8",
        })
        with self.assertRaises(ValueError):
            self.catalog.update_service(item.id, {"status": "verified"})

    def test_expected_version_prevents_stale_client_update(self):
        item = self.catalog.create_service({
            "name": "Repair shop", "category": "repair",
            "latitude": 26.84, "longitude": 80.94, "address": "Ward 8",
        })
        self.catalog.update_service(item.id, {"name": "Updated repair shop"})
        with self.assertRaises(ConcurrentUpdateError):
            self.catalog.update_service(item.id, {"name": "Stale update"}, expected_version=1)


if __name__ == "__main__":
    unittest.main()
