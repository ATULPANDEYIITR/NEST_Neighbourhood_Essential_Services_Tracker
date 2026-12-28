import unittest
from datetime import datetime, timedelta, timezone

from app.models import ServiceListing
from app.quality import listing_completeness, stale_listings


class QualityTests(unittest.TestCase):
    def test_stale_listing_detection_uses_utc_cutoff(self):
        now = datetime(2026, 12, 28, tzinfo=timezone.utc)
        old = ServiceListing(
            name="Old tap", category="water", latitude=0, longitude=0, address="Old",
            updated_at=(now - timedelta(days=45)).isoformat(),
        )
        recent = ServiceListing(
            name="New tap", category="water", latitude=0, longitude=0, address="New",
            updated_at=(now - timedelta(days=2)).isoformat(),
        )
        self.assertEqual(stale_listings([recent, old], older_than_days=30, now=now), [old])

    def test_invalid_timestamps_are_flagged_for_review(self):
        listing = ServiceListing(
            name="Tap", category="water", latitude=0, longitude=0,
            address="Ward", updated_at="not-a-timestamp",
        )
        self.assertEqual(stale_listings([listing]), [listing])

    def test_completeness_score_is_bounded(self):
        listing = ServiceListing(
            name="Tap", category="water", latitude=0, longitude=0,
            address="Ward", description="Public drinking water", phone="12345",
            opening_hours="09:00-18:00",
        )
        result = listing_completeness(listing)
        self.assertEqual(result["score_pct"], 100.0)
        self.assertEqual(result["completed_fields"], result["total_fields"])


if __name__ == "__main__":
    unittest.main()
