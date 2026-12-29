"""Dependency-free WSGI API for NEST."""

from __future__ import annotations

import json
import logging
import re
import secrets
import uuid
from http import HTTPStatus
from typing import Any, Callable
from urllib.parse import parse_qs

from app.analytics.service_coverage import coverage_summary
from app.config import Settings
from app.database import SQLiteDatabase
from app.locations import geographic_bounds
from app.models import ReportStatus
from app.quality import stale_listings
from app.repositories import (
    AuditRepository, ConcurrentUpdateError, ReportRepository, ServiceRepository,
)
from app.rate_limiting import PublicReportRateLimiter, RateLimitExceeded
from app.reports import ReportManager
from app.security import is_authorized
from app.services import NotFoundError, ServiceCatalog
from app.services.location_matching import nearby_services
from app.services.verification import (
    DuplicateListingError, VerificationError, VerificationService,
)

LOGGER = logging.getLogger("nest.api")


class RequestTooLargeError(RuntimeError):
    pass


class ConfigurationError(RuntimeError):
    pass


class NestApplication:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or Settings.from_env()
        self.database = SQLiteDatabase(self.settings.database_path)
        rate_limit_secret = (
            self.settings.rate_limit_secret
            or self.settings.api_token
            or secrets.token_bytes(32)
        )
        self.report_rate_limiter = PublicReportRateLimiter(
            self.database,
            secret=rate_limit_secret,
            limit=self.settings.public_report_rate_limit,
            window_seconds=self.settings.public_report_rate_window_seconds,
        )
        service_repository = ServiceRepository(self.database)
        report_repository = ReportRepository(self.database)
        audit_repository = AuditRepository(self.database)
        self.audit_repository = audit_repository
        self.catalog = ServiceCatalog(service_repository, report_repository, audit_repository)
        self.report_repository = report_repository
        self.reports = ReportManager(self.catalog, report_repository)
        self.verification = VerificationService(self.catalog)

    def _operator(self, environ: dict[str, Any]) -> None:
        if not self.settings.api_token:
            raise ConfigurationError("write operations are disabled until NEST_API_TOKEN is configured")
        if not is_authorized(environ, self.settings.api_token):
            raise PermissionError("valid bearer authentication is required")

    def _read_json(self, environ: dict[str, Any], *, allow_empty: bool = False) -> dict[str, Any]:
        raw_length = environ.get("CONTENT_LENGTH") or "0"
        try:
            length = int(raw_length)
        except (TypeError, ValueError) as exc:
            raise ValueError("Content-Length must be a valid integer") from exc
        if length < 0:
            raise ValueError("Content-Length cannot be negative")
        if length > self.settings.max_request_bytes:
            raise RequestTooLargeError("request body exceeds the configured limit")
        if length == 0 and allow_empty:
            return {}
        content_type = str(environ.get("CONTENT_TYPE", "")).split(";", 1)[0].strip().lower()
        if content_type != "application/json":
            raise ValueError("Content-Type must be application/json")
        stream = environ.get("wsgi.input")
        if stream is None:
            raise ValueError("request body is unavailable")
        raw = stream.read(length)
        if len(raw) != length:
            raise ValueError("request body length does not match Content-Length")
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("request body must be valid UTF-8 JSON") from exc
        if not isinstance(payload, dict):
            raise ValueError("request body must be a JSON object")
        return payload

    @staticmethod
    def _query(environ: dict[str, Any]) -> dict[str, str]:
        parsed = parse_qs(str(environ.get("QUERY_STRING", "")), keep_blank_values=False)
        return {key: values[-1] for key, values in parsed.items() if values}

    @staticmethod
    def _bool(query: dict[str, str], name: str) -> bool:
        raw = query.get(name, "false").casefold()
        if raw in {"1", "true", "yes"}:
            return True
        if raw in {"0", "false", "no"}:
            return False
        raise ValueError(f"{name} must be true or false")

    @staticmethod
    def _int(query: dict[str, str], name: str, default: int) -> int:
        try:
            return int(query.get(name, str(default)))
        except ValueError as exc:
            raise ValueError(f"{name} must be an integer") from exc

    @staticmethod
    def _only_fields(payload: dict[str, Any], allowed: set[str]) -> None:
        unknown = set(payload) - allowed
        if unknown:
            raise ValueError(f"unsupported fields: {', '.join(sorted(unknown))}")

    def dispatch(self, environ: dict[str, Any]) -> tuple[int, dict[str, Any], list[tuple[str, str]]]:
        method = str(environ.get("REQUEST_METHOD", "GET")).upper()
        path = str(environ.get("PATH_INFO", "/"))
        query = self._query(environ)

        if method == "GET" and path == "/healthz":
            with self.database.read() as connection:
                connection.execute("SELECT 1").fetchone()
            return 200, {"status": "ok", "database": "ok"}, []

        if method == "GET" and path == "/api/v1/services":
            operator = is_authorized(environ, self.settings.api_token)
            status = query.get("status") if operator else "verified"
            category = query.get("category")
            page = self._int(query, "page", 1)
            page_size = self._int(query, "page_size", self.settings.default_page_size)
            if page < 1 or not 1 <= page_size <= self.settings.max_page_size:
                raise ValueError("page must be positive and page_size must be within the configured limit")
            accessibility_filters = tuple(
                name for name in (
                    "wheelchair_accessible", "accessible_toilet", "step_free_access",
                    "hearing_support", "visual_support",
                )
                if self._bool(query, name)
            )
            offset = (page - 1) * page_size
            if "latitude" in query or "longitude" in query:
                if "latitude" not in query or "longitude" not in query:
                    raise ValueError("latitude and longitude must be supplied together")
                latitude, longitude = float(query["latitude"]), float(query["longitude"])
                radius = float(query.get("radius_km", "5"))
                if radius > self.settings.max_search_radius_km:
                    raise ValueError("radius_km exceeds the configured maximum")
                latitude_bounds, longitude_ranges = geographic_bounds(latitude, longitude, radius)
                candidates, _ = self.catalog.search_services(
                    category=category,
                    status=status,
                    accessibility=accessibility_filters,
                    latitude_bounds=latitude_bounds,
                    longitude_ranges=longitude_ranges,
                    limit=None,
                )
                nearby = nearby_services(
                    candidates, latitude=latitude, longitude=longitude,
                    radius_km=radius, verified_only=not operator,
                )
                total = len(nearby)
                items = [
                    {"service": item.to_dict(), "distance_km": round(distance, 3)}
                    for item, distance in nearby[offset:offset + page_size]
                ]
            else:
                services, total = self.catalog.search_services(
                    category=category,
                    status=status,
                    accessibility=accessibility_filters,
                    limit=page_size,
                    offset=offset,
                )
                items = [item.to_dict() for item in services]
            return 200, {
                "items": items,
                "pagination": {
                    "page": page, "page_size": page_size, "total": total,
                    "pages": (total + page_size - 1) // page_size,
                },
            }, []

        service_match = re.fullmatch(r"/api/v1/services/(\d+)", path)
        if method == "GET" and service_match:
            service_id = int(service_match.group(1))
            listing = self.catalog.get_service(service_id)
            if listing.status.value != "verified" and not is_authorized(environ, self.settings.api_token):
                raise NotFoundError(f"Service {service_id} was not found")
            return 200, listing.to_dict(), [("ETag", f'"{listing.version}"')]

        if method == "POST" and path == "/api/v1/services":
            self._operator(environ)
            payload = self._read_json(environ)
            self._only_fields(payload, {
                "name", "category", "latitude", "longitude", "address", "description",
                "phone", "opening_hours", "accessibility",
            })
            created = self.catalog.create_service(payload, actor="api-operator")
            return 201, created.to_dict(), [("Location", f"/api/v1/services/{created.id}")]

        if method == "PATCH" and service_match:
            self._operator(environ)
            payload = self._read_json(environ)
            raw_version = environ.get("HTTP_IF_MATCH")
            expected_version = None
            if raw_version:
                try:
                    expected_version = int(str(raw_version).strip('"'))
                except ValueError as exc:
                    raise ValueError("If-Match must contain the listing version") from exc
            updated = self.catalog.update_service(
                int(service_match.group(1)), payload, actor="api-operator",
                expected_version=expected_version,
            )
            return 200, updated.to_dict(), [("ETag", f'"{updated.version}"')]

        verify_match = re.fullmatch(r"/api/v1/services/(\d+)/verify", path)
        if method == "POST" and verify_match:
            self._operator(environ)
            payload = self._read_json(environ, allow_empty=True)
            self._only_fields(payload, {"allow_duplicates"})
            allow_duplicates = payload.get("allow_duplicates", False)
            if not isinstance(allow_duplicates, bool):
                raise ValueError("allow_duplicates must be a boolean")
            verified = self.verification.verify(
                int(verify_match.group(1)), actor="api-operator",
                allow_duplicates=allow_duplicates,
            )
            return 200, verified.to_dict(), []

        report_match = re.fullmatch(r"/api/v1/services/(\d+)/reports", path)
        if method == "POST" and report_match:
            decision = self.report_rate_limiter.consume(str(environ.get("REMOTE_ADDR", "")))
            rate_headers = [
                ("RateLimit-Limit", str(decision.limit)),
                ("RateLimit-Remaining", str(decision.remaining)),
                ("RateLimit-Reset", str(decision.reset_at)),
            ]
            if not decision.allowed:
                raise RateLimitExceeded(decision.retry_after, decision.limit, decision.reset_at)
            payload = self._read_json(environ)
            self._only_fields(payload, {"reason", "details", "reporter_id"})
            reason = payload.get("reason")
            if not isinstance(reason, str):
                raise ValueError("reason is required and must be a string")
            report = self.reports.submit(
                int(report_match.group(1)), reason, str(payload.get("details", "")),
                reporter_id=payload.get("reporter_id"),
            )
            return 201, report.to_dict(), rate_headers

        if method == "GET" and path == "/api/v1/reports":
            self._operator(environ)
            status = query.get("status", ReportStatus.OPEN.value)
            reports = self.reports.queue(status=status, limit=self._int(query, "limit", 100))
            return 200, {"items": [item.to_dict() for item in reports]}, []

        review_match = re.fullmatch(r"/api/v1/reports/(\d+)/review", path)
        if method == "POST" and review_match:
            self._operator(environ)
            payload = self._read_json(environ)
            self._only_fields(payload, {"status"})
            status = payload.get("status")
            if not isinstance(status, str):
                raise ValueError("status is required")
            report = self.reports.review(int(review_match.group(1)), status, actor="api-operator")
            return 200, report.to_dict(), []

        if method == "GET" and path == "/api/v1/audit-events":
            self._operator(environ)
            page = self._int(query, "page", 1)
            page_size = self._int(query, "page_size", self.settings.default_page_size)
            if page < 1 or not 1 <= page_size <= self.settings.max_page_size:
                raise ValueError("page must be positive and page_size must be within the configured limit")
            filters: dict[str, str] = {}
            for name in ("actor", "action", "entity_type", "entity_id"):
                value = query.get(name)
                if value is not None:
                    if len(value) > 160:
                        raise ValueError(f"{name} filter must not exceed 160 characters")
                    filters[name] = value
            items, total = self.audit_repository.list(
                **filters,
                limit=page_size,
                offset=(page - 1) * page_size,
            )
            return 200, {
                "items": items,
                "pagination": {
                    "page": page,
                    "page_size": page_size,
                    "total": total,
                    "pages": (total + page_size - 1) // page_size,
                },
            }, []

        if method == "GET" and path == "/api/v1/analytics/coverage":
            operator = is_authorized(environ, self.settings.api_token)
            services = self.catalog.list_services(
                status=None if operator else "verified", limit=500, offset=0
            )
            reports = self.report_repository.list(limit=500) if operator else []
            return 200, coverage_summary(services, reports), []

        if method == "GET" and path == "/api/v1/quality/stale":
            self._operator(environ)
            listings = self.catalog.list_services(limit=500, offset=0)
            stale = stale_listings(
                listings, older_than_days=self.settings.stale_after_days
            )
            return 200, {
                "older_than_days": self.settings.stale_after_days,
                "items": [item.to_dict() for item in stale],
            }, []

        return 404, {"error": "route_not_found", "message": "The requested route does not exist"}, []

    def __call__(self, environ: dict[str, Any], start_response: Callable[..., Any]) -> list[bytes]:
        request_id = uuid.uuid4().hex
        try:
            status, payload, extra_headers = self.dispatch(environ)
        except RateLimitExceeded as exc:
            status, payload = 429, {
                "error": "rate_limited",
                "message": "Too many correction reports were submitted. Try again later.",
                "retry_after_seconds": exc.retry_after,
            }
            extra_headers = [
                ("Retry-After", str(exc.retry_after)),
                ("RateLimit-Limit", str(exc.limit)),
                ("RateLimit-Remaining", "0"),
                ("RateLimit-Reset", str(exc.reset_at)),
            ]
        except RequestTooLargeError as exc:
            status, payload, extra_headers = 413, {"error": "payload_too_large", "message": str(exc)}, []
        except ConfigurationError as exc:
            status, payload, extra_headers = 503, {"error": "service_unavailable", "message": str(exc)}, []
        except PermissionError as exc:
            status, payload, extra_headers = 401, {"error": "unauthorized", "message": str(exc)}, []
        except NotFoundError as exc:
            status, payload, extra_headers = 404, {"error": "not_found", "message": str(exc)}, []
        except (ValueError, TypeError) as exc:
            status, payload, extra_headers = 400, {"error": "invalid_request", "message": str(exc)}, []
        except (ConcurrentUpdateError, DuplicateListingError, VerificationError) as exc:
            status, payload, extra_headers = 409, {"error": "conflict", "message": str(exc)}, []
        except Exception:
            LOGGER.exception("Unhandled request error", extra={"request_id": request_id})
            status, payload, extra_headers = 500, {
                "error": "internal_error", "message": "An unexpected error occurred",
            }, []
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        headers = [
            ("Content-Type", "application/json; charset=utf-8"),
            ("Content-Length", str(len(body))),
            ("Cache-Control", "no-store"),
            ("X-Content-Type-Options", "nosniff"),
            ("X-Request-ID", request_id),
        ] + extra_headers
        status_line = f"{status} {HTTPStatus(status).phrase}"
        start_response(status_line, headers)
        return [body]


def create_app(settings: Settings | None = None) -> NestApplication:
    return NestApplication(settings)

