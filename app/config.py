"""Environment-backed application settings."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _positive_int(name: str, default: int, *, maximum: int | None = None) -> int:
    raw = os.getenv(name)
    try:
        value = int(raw) if raw is not None else default
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc
    if value < 1 or (maximum is not None and value > maximum):
        raise ValueError(f"{name} must be between 1 and {maximum or 'infinity'}")
    return value


@dataclass(frozen=True, slots=True)
class Settings:
    """Runtime configuration; secrets are read only from the environment."""

    database_path: str = "data/nest.sqlite3"
    api_token: str | None = field(default=None, repr=False)
    rate_limit_secret: str | None = field(default=None, repr=False)
    public_report_rate_limit: int = 10
    public_report_rate_window_seconds: int = 3600
    max_request_bytes: int = 1_048_576
    default_page_size: int = 25
    max_page_size: int = 100
    max_search_radius_km: float = 50.0
    stale_after_days: int = 180
    log_level: str = "INFO"

    @classmethod
    def from_env(cls) -> "Settings":
        radius_raw = os.getenv("NEST_MAX_SEARCH_RADIUS_KM", "50")
        try:
            radius = float(radius_raw)
        except ValueError as exc:
            raise ValueError("NEST_MAX_SEARCH_RADIUS_KM must be numeric") from exc
        if not 0 < radius <= 500:
            raise ValueError("NEST_MAX_SEARCH_RADIUS_KM must be greater than 0 and at most 500")
        token = os.getenv("NEST_API_TOKEN") or None
        if token and len(token) < 32:
            raise ValueError("NEST_API_TOKEN must contain at least 32 characters")
        rate_limit_secret = os.getenv("NEST_RATE_LIMIT_SECRET") or token
        if rate_limit_secret and len(rate_limit_secret) < 32:
            raise ValueError("NEST_RATE_LIMIT_SECRET must contain at least 32 characters")
        public_report_rate_limit = _positive_int("NEST_PUBLIC_REPORT_RATE_LIMIT", 10, maximum=1000)
        public_report_rate_window_seconds = _positive_int(
            "NEST_PUBLIC_REPORT_RATE_WINDOW_SECONDS", 3600, maximum=86_400
        )
        max_page_size = _positive_int("NEST_MAX_PAGE_SIZE", 100, maximum=500)
        default_page_size = _positive_int("NEST_DEFAULT_PAGE_SIZE", 25, maximum=100)
        if default_page_size > max_page_size:
            raise ValueError("NEST_DEFAULT_PAGE_SIZE cannot exceed NEST_MAX_PAGE_SIZE")
        return cls(
            database_path=os.getenv("NEST_DATABASE_PATH", "data/nest.sqlite3"),
            api_token=token,
            rate_limit_secret=rate_limit_secret,
            public_report_rate_limit=public_report_rate_limit,
            public_report_rate_window_seconds=public_report_rate_window_seconds,
            max_request_bytes=_positive_int("NEST_MAX_REQUEST_BYTES", 1_048_576, maximum=10_485_760),
            default_page_size=default_page_size,
            max_page_size=max_page_size,
            max_search_radius_km=radius,
            stale_after_days=_positive_int("NEST_STALE_AFTER_DAYS", 180, maximum=3650),
            log_level=os.getenv("NEST_LOG_LEVEL", "INFO").upper(),
        )
