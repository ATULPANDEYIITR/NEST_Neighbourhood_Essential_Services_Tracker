"""Atomic, privacy-preserving rate limiting for public correction reports."""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import time
from dataclasses import dataclass

from app.database import SQLiteDatabase


@dataclass(frozen=True, slots=True)
class RateLimitDecision:
    allowed: bool
    limit: int
    remaining: int
    retry_after: int
    reset_at: int


class RateLimitExceeded(RuntimeError):
    """Raised when a public request exceeds its configured submission window."""

    def __init__(self, retry_after: int, limit: int, reset_at: int) -> None:
        super().__init__("public report rate limit exceeded")
        self.retry_after = max(1, int(retry_after))
        self.limit = int(limit)
        self.reset_at = int(reset_at)


class PublicReportRateLimiter:
    """SQLite-backed fixed-window limiter keyed by HMAC client fingerprints.

    The WSGI server supplies REMOTE_ADDR. Forwarded headers are deliberately ignored:
    proxy trust must be configured at the server boundary, not inferred from user input.
    """

    def __init__(
        self,
        database: SQLiteDatabase,
        *,
        secret: str | bytes,
        limit: int = 10,
        window_seconds: int = 3600,
    ) -> None:
        if not secret:
            raise ValueError("rate-limit secret must not be empty")
        if limit < 1:
            raise ValueError("rate limit must be positive")
        if window_seconds < 1:
            raise ValueError("rate-limit window must be positive")
        self.database = database
        self.secret = secret.encode("utf-8") if isinstance(secret, str) else secret
        self.limit = int(limit)
        self.window_seconds = int(window_seconds)

    def _fingerprint(self, client_address: str) -> str:
        try:
            normalized = ipaddress.ip_address(client_address.strip()).compressed
        except ValueError:
            normalized = "unknown"
        return hmac.new(
            self.secret, normalized.encode("utf-8"), hashlib.sha256
        ).hexdigest()

    def consume(self, client_address: str, *, now: int | None = None) -> RateLimitDecision:
        """Atomically consume one request and return its remaining allowance."""
        current = int(time.time()) if now is None else int(now)
        window_start = current - (current % self.window_seconds)
        reset_at = window_start + self.window_seconds
        fingerprint = self._fingerprint(client_address)

        with self.database.transaction() as connection:
            connection.execute(
                "DELETE FROM rate_limit_buckets WHERE expires_at <= ?", (current,)
            )
            row = connection.execute(
                "SELECT window_started_at, request_count FROM rate_limit_buckets "
                "WHERE bucket_key = ?",
                (fingerprint,),
            ).fetchone()
            if row is not None and int(row["window_started_at"]) == window_start:
                count = int(row["request_count"]) + 1
            else:
                count = 1
            connection.execute(
                """INSERT INTO rate_limit_buckets
                   (bucket_key, window_started_at, request_count, expires_at)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(bucket_key) DO UPDATE SET
                     window_started_at=excluded.window_started_at,
                     request_count=excluded.request_count,
                     expires_at=excluded.expires_at""",
                (fingerprint, window_start, count, reset_at + self.window_seconds),
            )

        allowed = count <= self.limit
        return RateLimitDecision(
            allowed=allowed,
            limit=self.limit,
            remaining=max(0, self.limit - count),
            retry_after=max(1, reset_at - current),
            reset_at=reset_at,
        )
