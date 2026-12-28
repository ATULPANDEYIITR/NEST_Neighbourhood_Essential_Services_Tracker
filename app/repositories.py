"""Persistence repositories; SQL is parameterized and writes are transactional."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

from app.database import SQLiteDatabase
from app.models import (
    AccessibilityFeatures, CommunityReport, ReportStatus, ServiceCategory,
    ServiceListing, VerificationStatus, utc_now,
)


class ServiceRepository:
    def __init__(self, database: SQLiteDatabase) -> None:
        self.database = database

    @staticmethod
    def _from_row(row: Any) -> ServiceListing:
        return ServiceListing(
            id=row["id"], name=row["name"], category=ServiceCategory(row["category"]),
            description=row["description"], address=row["address"],
            latitude=row["latitude"], longitude=row["longitude"], phone=row["phone"],
            opening_hours=row["opening_hours"],
            accessibility=AccessibilityFeatures.from_value(json.loads(row["accessibility"])),
            status=VerificationStatus(row["status"]), created_at=row["created_at"],
            updated_at=row["updated_at"], verified_at=row["verified_at"],
            created_by=row["created_by"], version=row["version"],
        )

    def create(self, listing: ServiceListing) -> ServiceListing:
        values = listing
        with self.database.transaction() as connection:
            cursor = connection.execute(
                """INSERT INTO services
                (name,category,description,address,latitude,longitude,phone,opening_hours,
                 accessibility,status,created_at,updated_at,verified_at,created_by,version)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (values.name, values.category.value, values.description, values.address,
                 values.latitude, values.longitude, values.phone, values.opening_hours,
                 json.dumps(values.accessibility.to_dict(), separators=(",", ":"), sort_keys=True),
                 values.status.value, values.created_at, values.updated_at, values.verified_at,
                 values.created_by, values.version),
            )
            listing_id = int(cursor.lastrowid)
        return self.get(listing_id)  # type: ignore[return-value]

    def get(self, listing_id: int) -> ServiceListing | None:
        with self.database.transaction() as connection:
            row = connection.execute("SELECT * FROM services WHERE id = ?", (listing_id,)).fetchone()
        return self._from_row(row) if row else None

    def list(self, *, category: ServiceCategory | None = None,
             status: VerificationStatus | None = None, limit: int = 25,
             offset: int = 0) -> list[ServiceListing]:
        clauses: list[str] = []
        params: list[Any] = []
        if category is not None:
            clauses.append("category = ?")
            params.append(category.value)
        if status is not None:
            clauses.append("status = ?")
            params.append(status.value)
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        params.extend((limit, offset))
        with self.database.transaction() as connection:
            rows = connection.execute(
                f"SELECT * FROM services{where} ORDER BY updated_at DESC, id DESC LIMIT ? OFFSET ?",
                params,
            ).fetchall()
        return [self._from_row(row) for row in rows]

    def save(self, listing: ServiceListing, *, expected_version: int) -> ServiceListing:
        with self.database.transaction() as connection:
            cursor = connection.execute(
                """UPDATE services SET name=?,category=?,description=?,address=?,latitude=?,
                longitude=?,phone=?,opening_hours=?,accessibility=?,status=?,updated_at=?,
                verified_at=?,created_by=?,version=?
                WHERE id=? AND version=?""",
                (listing.name, listing.category.value, listing.description, listing.address,
                 listing.latitude, listing.longitude, listing.phone, listing.opening_hours,
                 json.dumps(listing.accessibility.to_dict(), separators=(",", ":"), sort_keys=True),
                 listing.status.value, listing.updated_at, listing.verified_at,
                 listing.created_by, listing.version, listing.id, expected_version),
            )
            if cursor.rowcount != 1:
                raise ConcurrentUpdateError("listing changed or no longer exists")
        return self.get(listing.id)  # type: ignore[arg-type,return-value]

    def delete(self, listing_id: int) -> bool:
        with self.database.transaction() as connection:
            cursor = connection.execute("DELETE FROM services WHERE id = ?", (listing_id,))
        return cursor.rowcount == 1


class ReportRepository:
    def __init__(self, database: SQLiteDatabase) -> None:
        self.database = database

    @staticmethod
    def _from_row(row: Any) -> CommunityReport:
        return CommunityReport(
            id=row["id"], service_id=row["service_id"], reporter_id=row["reporter_id"],
            reason=row["reason"], details=row["details"], status=ReportStatus(row["status"]),
            created_at=row["created_at"], resolved_at=row["resolved_at"],
        )

    def create(self, report: CommunityReport) -> CommunityReport:
        with self.database.transaction() as connection:
            cursor = connection.execute(
                """INSERT INTO reports(service_id,reporter_id,reason,details,status,created_at,resolved_at)
                VALUES (?,?,?,?,?,?,?)""",
                (report.service_id, report.reporter_id, report.reason, report.details,
                 report.status.value, report.created_at, report.resolved_at),
            )
            report_id = int(cursor.lastrowid)
        return self.get(report_id)  # type: ignore[return-value]

    def get(self, report_id: int) -> CommunityReport | None:
        with self.database.transaction() as connection:
            row = connection.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        return self._from_row(row) if row else None

    def list(self, *, status: ReportStatus | None = None, limit: int = 100) -> list[CommunityReport]:
        with self.database.transaction() as connection:
            if status is None:
                rows = connection.execute(
                    "SELECT * FROM reports ORDER BY created_at DESC, id DESC LIMIT ?", (limit,)
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT * FROM reports WHERE status = ? ORDER BY created_at DESC, id DESC LIMIT ?",
                    (status.value, limit),
                ).fetchall()
        return [self._from_row(row) for row in rows]

    def set_status(self, report_id: int, status: ReportStatus) -> CommunityReport | None:
        resolved_at = utc_now() if status != ReportStatus.OPEN else None
        with self.database.transaction() as connection:
            cursor = connection.execute(
                "UPDATE reports SET status=?, resolved_at=? WHERE id=?",
                (status.value, resolved_at, report_id),
            )
        return self.get(report_id) if cursor.rowcount else None


class AuditRepository:
    def __init__(self, database: SQLiteDatabase) -> None:
        self.database = database

    def record(self, *, actor: str, action: str, entity_type: str,
               entity_id: str | int, metadata: dict[str, Any] | None = None) -> None:
        with self.database.transaction() as connection:
            connection.execute(
                """INSERT INTO audit_events(actor,action,entity_type,entity_id,metadata,created_at)
                VALUES (?,?,?,?,?,?)""",
                (actor, action, entity_type, str(entity_id),
                 json.dumps(metadata or {}, separators=(",", ":"), sort_keys=True), utc_now()),
            )


class ConcurrentUpdateError(RuntimeError):
    """Raised when optimistic locking detects a stale update."""
