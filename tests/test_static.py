import tempfile
import unittest
from pathlib import Path

from app.static import StaticFiles


class StaticFilesTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        (self.root / "index.html").write_text("<main>NEST UI</main>", encoding="utf-8")

    def tearDown(self):
        self.folder.cleanup()

    @staticmethod
    def fallback(_environ, start_response):
        start_response("404 Not Found", [("Content-Type", "application/json")])
        return [b'{"error":"not_found"}']

    def request(self, method, path):
        app = StaticFiles(self.fallback, self.root)
        captured = {}
        body = b"".join(app(
            {"REQUEST_METHOD": method, "PATH_INFO": path},
            lambda status, headers: captured.update(status=status, headers=dict(headers)),
        ))
        return captured, body

    def test_root_serves_ui_with_security_headers(self):
        response, body = self.request("GET", "/")
        self.assertEqual(response["status"], "200 OK")
        self.assertEqual(body, b"<main>NEST UI</main>")
        self.assertIn("default-src 'self'", response["headers"]["Content-Security-Policy"])
        self.assertEqual(response["headers"]["X-Frame-Options"], "DENY")

    def test_unknown_asset_falls_through_to_api(self):
        response, body = self.request("GET", "/missing.js")
        self.assertEqual(response["status"], "404 Not Found")
        self.assertIn(b"not_found", body)

    def test_non_get_request_is_not_served_as_static(self):
        response, _ = self.request("POST", "/")
        self.assertEqual(response["status"], "404 Not Found")


if __name__ == "__main__":
    unittest.main()
