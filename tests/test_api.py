import io
import json
import unittest

from app.api import create_app
from app.config import Settings


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(Settings(database_path=":memory:", api_token="test-token"))

    def request(self, method, path, payload=None, token=None, headers=None):
        body = json.dumps(payload).encode("utf-8") if payload is not None else b""
        environ = {
            "REQUEST_METHOD": method,
            "PATH_INFO": path.split("?", 1)[0],
            "QUERY_STRING": path.split("?", 1)[1] if "?" in path else "",
            "CONTENT_TYPE": "application/json",
            "CONTENT_LENGTH": str(len(body)),
            "wsgi.input": io.BytesIO(body),
            "REMOTE_ADDR": "127.0.0.1",
        }
        if token:
            environ["HTTP_AUTHORIZATION"] = f"Bearer {token}"
        for key, value in (headers or {}).items():
            environ[key] = value
        captured = {}
        result = self.app(environ, lambda status, response_headers: captured.update(
            status=status, headers=dict(response_headers)
        ))
        return int(captured["status"].split()[0]), json.loads(b"".join(result)), captured["headers"]

    def test_health(self):
        status, payload, _ = self.request("GET", "/healthz")
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "ok")

    def test_mutations_require_token(self):
        status, payload, _ = self.request("POST", "/api/v1/services", {"name": "Tap"})
        self.assertEqual(status, 401)
        self.assertEqual(payload["error"], "unauthorized")

    def test_service_create_verify_and_nearby_search(self):
        payload = {
            "name": "Ward Water Point", "category": "water",
            "latitude": 26.8467, "longitude": 80.9462, "address": "Ward 12",
        }
        status, created, _ = self.request("POST", "/api/v1/services", payload, "test-token")
        self.assertEqual(status, 201)
        status, _, _ = self.request(
            "POST", f"/api/v1/services/{created['id']}/verify", {}, "test-token"
        )
        self.assertEqual(status, 200)
        status, result, _ = self.request(
            "GET", "/api/v1/services?latitude=26.8467&longitude=80.9462&radius_km=2"
        )
        self.assertEqual(status, 200)
        self.assertEqual(result["pagination"]["total"], 1)
        self.assertEqual(result["items"][0]["service"]["name"], "Ward Water Point")

    def test_service_search_paginates_beyond_the_old_500_record_limit(self):
        for index in range(505):
            self.app.catalog.create_service({
                "name": f"Service {index:03d}", "category": "other",
                "latitude": 0, "longitude": 0, "address": f"Location {index}",
            })
        status, result, _ = self.request(
            "GET", "/api/v1/services?page=6&page_size=100", token="test-token"
        )
        self.assertEqual(status, 200)
        self.assertEqual(result["pagination"]["total"], 505)
        self.assertEqual(len(result["items"]), 5)
        self.assertEqual(result["pagination"]["pages"], 6)

    def test_accessibility_filter_is_applied_in_database(self):
        self.app.catalog.create_service({
            "name": "Accessible tap", "category": "water",
            "latitude": 26.8, "longitude": 80.9, "address": "Ward 1",
            "status": "verified",
            "accessibility": {"wheelchair_accessible": True, "step_free_access": True},
        })
        self.app.catalog.create_service({
            "name": "Standard tap", "category": "water",
            "latitude": 26.8, "longitude": 80.9, "address": "Ward 2",
            "status": "verified",
            "accessibility": {"wheelchair_accessible": False},
        })
        status, result, _ = self.request(
            "GET", "/api/v1/services?wheelchair_accessible=true"
        )
        self.assertEqual(status, 200)
        self.assertEqual(result["pagination"]["total"], 1)
        self.assertEqual(result["items"][0]["name"], "Accessible tap")

    def test_nearby_search_handles_antimeridian_crossing(self):
        self.app.catalog.create_service({
            "name": "Eastern facility", "category": "other",
            "latitude": 0, "longitude": 179.9, "address": "East",
            "status": "verified",
        })
        self.app.catalog.create_service({
            "name": "Western facility", "category": "other",
            "latitude": 0, "longitude": -179.9, "address": "West",
            "status": "verified",
        })
        self.app.catalog.create_service({
            "name": "Far facility", "category": "other",
            "latitude": 0, "longitude": 170, "address": "Far",
            "status": "verified",
        })
        status, result, _ = self.request(
            "GET", "/api/v1/services?latitude=0&longitude=179.9&radius_km=50"
        )
        self.assertEqual(status, 200)
        self.assertEqual(result["pagination"]["total"], 2)
        self.assertEqual(
            {item["service"]["name"] for item in result["items"]},
            {"Eastern facility", "Western facility"},
        )

    def test_report_submission_and_moderation(self):
        payload = {
            "name": "Local Pharmacy", "category": "pharmacy",
            "latitude": 26.8, "longitude": 80.9, "address": "Ward 5",
        }
        _, created, _ = self.request("POST", "/api/v1/services", payload, "test-token")
        status, report, _ = self.request(
            "POST", f"/api/v1/services/{created['id']}/reports",
            {"reason": "incorrect_hours", "details": "Hours changed"},
        )
        self.assertEqual(status, 201)
        status, resolved, _ = self.request(
            "POST", f"/api/v1/reports/{report['id']}/review",
            {"status": "resolved"}, "test-token",
        )
        self.assertEqual(status, 200)
        self.assertEqual(resolved["status"], "resolved")

    def test_public_report_submission_is_rate_limited(self):
        payload = {
            "name": "Community Pharmacy", "category": "pharmacy",
            "latitude": 26.8, "longitude": 80.9, "address": "Ward 6",
        }
        _, created, _ = self.request(
            "POST", "/api/v1/services", payload, "test-token"
        )
        for index in range(10):
            status, _, _ = self.request(
                "POST", f"/api/v1/services/{created['id']}/reports",
                {"reason": "incorrect_hours", "details": f"Correction {index}"},
            )
            self.assertEqual(status, 201)
        status, response, headers = self.request(
            "POST", f"/api/v1/services/{created['id']}/reports",
            {"reason": "incorrect_hours", "details": "One more report"},
        )
        self.assertEqual(status, 429)
        self.assertEqual(response["error"], "rate_limited")
        self.assertGreaterEqual(int(headers["Retry-After"]), 1)
        self.assertEqual(headers["RateLimit-Remaining"], "0")

    def test_unknown_fields_are_rejected(self):
        status, payload, _ = self.request(
            "POST", "/api/v1/services",
            {"name": "Tap", "category": "water", "latitude": 0, "longitude": 0,
             "address": "A", "is_admin": True},
            "test-token",
        )
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"], "invalid_request")

    def test_audit_history_is_operator_only_filtered_and_paginated(self):
        payload = {
            "name": "Audit Pharmacy", "category": "pharmacy",
            "latitude": 26.8, "longitude": 80.9, "address": "Ward 9",
        }
        _, created, _ = self.request(
            "POST", "/api/v1/services", payload, "test-token"
        )
        self.request(
            "POST", f"/api/v1/services/{created['id']}/verify", {}, "test-token"
        )

        status, denied, _ = self.request("GET", "/api/v1/audit-events")
        self.assertEqual(status, 401)
        self.assertEqual(denied["error"], "unauthorized")

        status, result, _ = self.request(
            "GET", "/api/v1/audit-events?action=service.verified&page=1&page_size=1",
            token="test-token",
        )
        self.assertEqual(status, 200)
        self.assertEqual(result["pagination"]["total"], 1)
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["action"], "service.verified")
        self.assertEqual(result["items"][0]["entity_type"], "service")

        status, page, _ = self.request(
            "GET", "/api/v1/audit-events?page=2&page_size=1", token="test-token"
        )
        self.assertEqual(status, 200)
        self.assertGreaterEqual(page["pagination"]["total"], 2)
        self.assertEqual(page["pagination"]["page"], 2)
        self.assertEqual(len(page["items"]), 1)

    def test_stale_quality_endpoint_is_operator_only(self):
        status, payload, _ = self.request("GET", "/api/v1/quality/stale")
        self.assertEqual(status, 401)
        self.assertEqual(payload["error"], "unauthorized")

        status, payload, _ = self.request(
            "GET", "/api/v1/quality/stale", token="test-token"
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["older_than_days"], 180)
        self.assertEqual(payload["items"], [])


if __name__ == "__main__":
    unittest.main()
