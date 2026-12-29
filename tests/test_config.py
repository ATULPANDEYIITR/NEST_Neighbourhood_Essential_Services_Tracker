import os
import unittest
from unittest.mock import patch

from app.config import Settings


class SettingsTests(unittest.TestCase):
    def test_defaults_are_valid(self):
        with patch.dict(os.environ, {}, clear=True):
            settings = Settings.from_env()
        self.assertEqual(settings.default_page_size, 25)
        self.assertEqual(settings.max_page_size, 100)
        self.assertEqual(settings.public_report_rate_limit, 10)
        self.assertEqual(settings.public_report_rate_window_seconds, 3600)
        self.assertIsNone(settings.api_token)

    def test_short_operator_token_is_rejected(self):
        with patch.dict(os.environ, {"NEST_API_TOKEN": "too-short"}, clear=True):
            with self.assertRaises(ValueError):
                Settings.from_env()

    def test_default_page_size_cannot_exceed_ceiling(self):
        with patch.dict(os.environ, {
            "NEST_DEFAULT_PAGE_SIZE": "90",
            "NEST_MAX_PAGE_SIZE": "50",
        }, clear=True):
            with self.assertRaises(ValueError):
                Settings.from_env()


if __name__ == "__main__":
    unittest.main()
