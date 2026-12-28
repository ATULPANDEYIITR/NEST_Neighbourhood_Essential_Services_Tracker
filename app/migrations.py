"""Versioned, transactional SQLite schema migrations."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from app.database import SCHEMA


MIGRATIONS: tuple[tuple[int, str, str], ...] = (
    (1, "initial service catalogue and community reporting schema", SCHEMA),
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
