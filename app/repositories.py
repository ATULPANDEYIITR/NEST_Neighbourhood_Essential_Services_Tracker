"""Persistence repositories; SQL is parameterized and writes are transactional."""

from __future__ import annotations

import json
from typing import Any

from app.database import SQLiteDatabase
from app.models import (
    AccessibilityFeatures, CommunityReport, ReportStatus, ServiceCategory,
    ServiceListing, VerificationStatus, utc_now,
)

_ACCESSIBILITY_FILTER_FIELDS = frozenset({
    "wheelchair_accessible", "accessible_toilet", "step_free_access",
    "hearing_support", "visual_support",
})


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
        with self.database.transaction() as connection:
            cursor = connection.execute(
                """INSERT INTO services
                (name,category,description,address,latitude,longitude,phone,opening_hours,
                 accessibility,status,created_at,updated_at,verified_at,created_by,version)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (listing.name, listing.category.value, listing.description, listing.address,
                 listing.latitude, listing.longitude, listing.phone, listing.opening_hours,
                 json.dumps(listing.accessibility.to_dict(), separators=(",", ":"), sort_keys=True),
                 listing.status.value, listing.created_at, listing.updated_at, listing.verified_at,
                 listing.created_by, listing.version),
            )
            listing_id = int(cursor.lastrowid)
        return self.get(listing_id)  # type: ignore[return-value]

    def get(self, listing_id: int) -> ServiceListing | None:
        with self.database.read() as connection:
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
        with self.database.read() as connection:
            rows = connection.execute(
                f"SELECT * FROM services{where} ORDER BY updated_at DESC, id DESC LIMIT ? OFFSET ?",
                params,
            ).fetchall()
        return [self._from_row(row) for row in rows]

    def search(
        self,
        *,
        category: ServiceCategory | None = None,
        status: VerificationStatus | None = None,
        accessibility: tuple[str, ...] = (),
        latitude_bounds: tuple[float, float] | None = None,
        longitude_ranges: tuple[tuple[float, float], ...] | None = None,
        limit: int | None = 25,
        offset: int = 0,
    ) -> tuple[list[ServiceListing], int]:
        """Search in SQLite, optionally returning every spatial bounding-box candidate."""
        if (limit is not None and not 1 <= limit <= 500) or offset < 0:
            raise ValueError("search limit must be 1..500 and offset must be non-negative")
        if limit is None and offset:
            raise ValueError("offset cannot be used without a search limit")
        unknown_features = set(accessibility) - _ACCESSIBILITY_FILTER_FIELDS
        if unknown_features:
            raise ValueError(f"unsupported accessibility filters: {', '.join(sorted(unknown_features))}")

        clauses: list[str] = []
        params: list[Any] = []
        if category is not None:
            clauses.append("category = ?")
            params.append(category.value)
        if status is not None:
            clauses.append("status = ?")
            params.append(status.value)
        for feature in accessibility:
            clauses.append("json_extract(accessibility, ?) = 1")
            params.append(f"$.{feature}")
        if latitude_bounds is not None:
            min_latitude, max_latitude = latitude_bounds
            clauses.append("latitude BETWEEN ? AND ?")
            params.extend((min_latitude, max_latitude))
        if longitude_ranges is not None:
            if not longitude_ranges:
                raise ValueError("longitude_ranges must not be empty")
            longitude_clauses = []
            for west, east in longitude_ranges:
                longitude_clauses.append("longitude BETWEEN ? AND ?")
                params.extend((west, east))
            clauses.append("(" + " OR ".join(longitude_clauses) + ")")

        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.database.read() as connection:
            total = int(
                connection.execute(f"SELECT COUNT(*) FROM services{where}", params).fetchone()[0]
            )
            sql = (
                "SELECT * FROM services"
                + where
                + " ORDER BY updated_at DESC, id DESC"
            )
            query_params = list(params)
            if limit is not None:
                sql += " LIMIT ? OFFSET ?"
                query_params.extend((limit, offset))
            rows = connection.execute(sql, query_params).fetchall()
        return [self._from_row(row) for row in rows], total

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
        with self.database.read() as connection:
            row = connection.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        return self._from_row(row) if row else None

    def list(self, *, status: ReportStatus | None = None, limit: int = 100) -> list[CommunityReport]:
        with self.database.read() as connection:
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


    def list(
        self,
        *,
        actor: str | None = None,
        action: str | None = None,
        entity_type: str | None = None,
        entity_id: str | None = None,
        limit: int = 25,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        """Return a filtered audit page and its total count."""
        if not 1 <= limit <= 500 or offset < 0:
            raise ValueError("audit limit must be 1..500 and offset must be non-negative")
        clauses: list[str] = []
        params: list[Any] = []
        for column, value in (
            ("actor", actor),
            ("action", action),
            ("entity_type", entity_type),
            ("entity_id", entity_id),
        ):
            if value is not None:
                clauses.append(f"{column} = ?")
                params.append(value)
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.database.read() as connection:
            total = int(
                connection.execute(
                    f"SELECT COUNT(*) FROM audit_events{where}", params
                ).fetchone()[0]
            )
            rows = connection.execute(
                f"""SELECT id, actor, action, entity_type, entity_id, metadata, created_at
                    FROM audit_events{where}
                    ORDER BY id DESC LIMIT ? OFFSET ?""",
                [*params, limit, offset],
            ).fetchall()
        events: list[dict[str, Any]] = []
        for row in rows:
            events.append({
                "id": int(row["id"]),
                "actor": row["actor"],
                "action": row["action"],
                "entity_type": row["entity_type"],
                "entity_id": row["entity_id"],
                "metadata": json.loads(row["metadata"]),
                "created_at": row["created_at"],
            })
        return events, total


class ConcurrentUpdateError(RuntimeError):
    """Raised when optimistic locking detects a stale update."""
