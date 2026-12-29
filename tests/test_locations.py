import unittest

from app.locations import geographic_bounds


class GeographicBoundsTests(unittest.TestCase):
    def test_small_radius_contains_a_conservative_box(self):
        latitude_bounds, longitude_ranges = geographic_bounds(0, 0, 5)
        self.assertLess(latitude_bounds[0], 0)
        self.assertGreater(latitude_bounds[1], 0)
        self.assertEqual(len(longitude_ranges), 1)
        self.assertLess(longitude_ranges[0][0], 0)
        self.assertGreater(longitude_ranges[0][1], 0)

    def test_antimeridian_is_split_into_two_longitude_ranges(self):
        _, longitude_ranges = geographic_bounds(0, 179.9, 50)
        self.assertEqual(len(longitude_ranges), 2)
        self.assertTrue(any(west <= -179.9 <= east for west, east in longitude_ranges))
        self.assertTrue(any(west <= 179.9 <= east for west, east in longitude_ranges))

    def test_polar_search_uses_all_longitudes(self):
        _, longitude_ranges = geographic_bounds(89.9, 0, 50)
        self.assertEqual(longitude_ranges, ((-180.0, 180.0),))

    def test_invalid_coordinates_and_radius_are_rejected(self):
        with self.assertRaises(ValueError):
            geographic_bounds(91, 0, 5)
        with self.assertRaises(ValueError):
            geographic_bounds(0, 0, 0)


if __name__ == "__main__":
    unittest.main()
