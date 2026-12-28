import unittest

from app.security import extract_bearer_token, is_authorized


class SecurityTests(unittest.TestCase):
    def test_bearer_scheme_is_case_insensitive(self):
        environ = {"HTTP_AUTHORIZATION": "bEaReR secret-token"}
        self.assertEqual(extract_bearer_token(environ), "secret-token")
        self.assertTrue(is_authorized(environ, "secret-token"))

    def test_missing_or_wrong_token_is_rejected(self):
        self.assertFalse(is_authorized({}, "secret"))
        self.assertFalse(is_authorized({"HTTP_AUTHORIZATION": "Basic secret"}, "secret"))
        self.assertFalse(is_authorized({"HTTP_AUTHORIZATION": "Bearer wrong"}, "secret"))
        self.assertFalse(is_authorized({"HTTP_AUTHORIZATION": "Bearer secret"}, None))


if __name__ == "__main__":
    unittest.main()
