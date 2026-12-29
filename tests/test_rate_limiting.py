import unittest

from app.database import SQLiteDatabase
from app.rate_limiting import PublicReportRateLimiter


class PublicReportRateLimiterTests(unittest.TestCase):
    def test_limit_is_enforced_and_window_resets(self):
        database = SQLiteDatabase(":memory:")
        limiter = PublicReportRateLimiter(
            database, secret="a-test-secret-that-is-long-enough-for-hmac",
            limit=2, window_seconds=60,
        )
        first = limiter.consume("192.0.2.10", now=121)
        second = limiter.consume("192.0.2.10", now=122)
        blocked = limiter.consume("192.0.2.10", now=123)

        self.assertTrue(first.allowed)
        self.assertEqual(first.remaining, 1)
        self.assertTrue(second.allowed)
        self.assertFalse(blocked.allowed)
        self.assertEqual(blocked.retry_after, 57)
        self.assertEqual(blocked.remaining, 0)

        renewed = limiter.consume("192.0.2.10", now=180)
        self.assertTrue(renewed.allowed)
        self.assertEqual(renewed.remaining, 1)
        database.close()

    def test_client_fingerprints_are_separated_and_not_stored_as_addresses(self):
        database = SQLiteDatabase(":memory:")
        limiter = PublicReportRateLimiter(
            database, secret="another-long-enough-rate-limit-secret",
            limit=1, window_seconds=60,
        )
        self.assertTrue(limiter.consume("192.0.2.10", now=120).allowed)
        self.assertTrue(limiter.consume("192.0.2.11", now=120).allowed)
        with database.read() as connection:
            keys = [row[0] for row in connection.execute(
                "SELECT bucket_key FROM rate_limit_buckets"
            ).fetchall()]
        self.assertEqual(len(keys), 2)
        self.assertNotIn("192.0.2.10", keys)
        self.assertNotIn("192.0.2.11", keys)
        database.close()

    def test_same_client_is_limited(self):
        database = SQLiteDatabase(":memory:")
        limiter = PublicReportRateLimiter(
            database, secret="yet-another-long-enough-rate-limit-secret",
            limit=1, window_seconds=60,
        )
        first = limiter.consume("198.51.100.8", now=120)
        second = limiter.consume("198.51.100.8", now=121)
        self.assertTrue(first.allowed)
        self.assertFalse(second.allowed)
        database.close()


if __name__ == "__main__":
    unittest.main()
