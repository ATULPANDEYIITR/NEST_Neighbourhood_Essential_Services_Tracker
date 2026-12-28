"""Consistent SQLite backups with an integrity check and atomic replacement."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path


def backup_database(source: str, destination: str) -> Path:
    source_path = Path(source).expanduser()
    destination_path = Path(destination).expanduser()
    if source_path.resolve() == destination_path.resolve():
        raise ValueError("backup destination must differ from the source database")
    if not source_path.exists():
        raise FileNotFoundError(f"source database does not exist: {source_path}")
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination_path.with_name(destination_path.name + ".tmp")
    if temporary.exists():
        temporary.unlink()
    try:
        with sqlite3.connect(str(source_path), timeout=10) as source_connection:
            with sqlite3.connect(str(temporary), timeout=10) as target_connection:
                source_connection.backup(target_connection)
                result = target_connection.execute("PRAGMA integrity_check").fetchone()
                if not result or result[0] != "ok":
                    raise sqlite3.DatabaseError("backup integrity check failed")
        os.replace(temporary, destination_path)
    except Exception:
        if temporary.exists():
            temporary.unlink()
        raise
    return destination_path
