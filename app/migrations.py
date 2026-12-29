"""Versioned, transactional SQLite schema migrations."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from app.database import SCHEMA


MIGRATIONS: tuple[tuple[int, str, str], ...] = (
    (1, "initial service catalogue and community reporting schema", SCHEMA),
    (
        2,
        "privacy-preserving public report rate-limit buckets",
        """
        CREATE TABLE IF NOT EXISTS rate_limit_buckets (
            bucket_key TEXT PRIMARY KEY,
            window_started_at INTEGER NOT NULL,
            request_count INTEGER NOT NULL CHECK (request_count > 0),
            expires_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_rate_limit_buckets_expiry
            ON rate_limit_buckets(expires_at);
        """,
    ),
    (
        3,
        "indexes for operator audit history queries",
        """
        CREATE INDEX IF NOT EXISTS idx_audit_created_id
            ON audit_events(created_at DESC, id DESC);
        CREATE INDEX IF NOT EXISTS idx_audit_action_created_id
            ON audit_events(action, created_at DESC, id DESC);
        CREATE INDEX IF NOT EXISTS idx_audit_actor_created_id
            ON audit_events(actor, created_at DESC, id DESC);
        """,
    ),
    (
        4,
        "composite index for filtered geospatial service discovery",
        """
        CREATE INDEX IF NOT EXISTS idx_services_status_category_geo
            ON services(status, category, latitude, longitude);
        """,
    ),
)


def apply_migrations(connection: sqlite3.Connection) -> list[int]:
    """Apply each unapplied migration once and return the versions applied now."""
    connection.execute(
        """CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            applied_at TEXT NOT NULL
        )"""
    )
    known_versions = {version for version, _, _ in MIGRATIONS}
    applied_versions = {
        int(row[0])
        for row in connection.execute("SELECT version FROM schema_migrations").fetchall()
    }
    unsupported = applied_versions - known_versions
    if unsupported:
        raise RuntimeError(f"database contains unsupported migration versions: {sorted(unsupported)}")

    applied_now: list[int] = []
    for version, name, script in MIGRATIONS:
        if version in applied_versions:
            continue
        applied_at = datetime.now(timezone.utc).isoformat()
        escaped_name = name.replace("'", "''")
        migration_script = (
            "BEGIN IMMEDIATE;\n"
            + script
            + f"\nINSERT INTO schema_migrations(version,name,applied_at) "
              f"VALUES ({version},'{escaped_name}','{applied_at}');\nCOMMIT;"
        )
        try:
            connection.executescript(migration_script)
        except sqlite3.Error:
            if connection.in_transaction:
                connection.execute("ROLLBACK")
            raise
        applied_now.append(version)
    return applied_now
