import unittest

from app.locations import haversine_km
from app.models import AccessibilityFeatures, ServiceCategory, ServiceListing


class DomainTests(unittest.TestCase):
    def test_listing_normalizes_and_serializes(self):
        listing = ServiceListing(
            name="  Community Pharmacy ", category=ServiceCategory.PHARMACY,
            latitude=26.8467, longitude=80.9462, address="Hazratganj",
            accessibility=AccessibilityFeatures(wheelchair_accessible=True),
        )
        self.assertEqual(listing.name, "Community Pharmacy")
        self.assertTrue(listing.to_dict()["accessibility"]["wheelchair_accessible"])

    def test_invalid_coordinates_are_rejected(self):
        with self.assertRaises(ValueError):
            ServiceListing(name="X", category="water", latitude=91, longitude=0, address="A")

    def test_invalid_accessibility_type_is_rejected(self):
        with self.assertRaises(ValueError):
            AccessibilityFeatures(wheelchair_accessible="yes")

    def test_haversine_distance(self):
        self.assertAlmostEqual(haversine_km(0, 0, 0, 1), 111.195, places=2)

    def test_invalid_geo_input_is_rejected(self):
        with self.assertRaises(ValueError):
            haversine_km(float("nan"), 0, 0, 0)


if __name__ == "__main__":
    unittest.main()
