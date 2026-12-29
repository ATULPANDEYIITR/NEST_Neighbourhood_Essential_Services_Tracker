"""Application services coordinating domain rules and persistence."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from app.models import (
    CommunityReport, ReportStatus, ServiceCategory, ServiceListing,
    VerificationStatus, utc_now,
)
from app.repositories import AuditRepository, ReportRepository, ServiceRepository


class NotFoundError(LookupError):
    pass


class ServiceCatalog:
    """Use-case layer for service listings, reports, and auditable moderation."""

    def __init__(self, services: ServiceRepository, reports: ReportRepository,
                 audit: AuditRepository) -> None:
        self.services = services
        self.reports = reports
        self.audit = audit

    def create_service(self, payload: dict[str, Any], *, actor: str = "community") -> ServiceListing:
        data = dict(payload)
        data["created_by"] = actor
        listing = ServiceListing(**data)
        created = self.services.create(listing)
        self.audit.record(actor=actor, action="service.created", entity_type="service",
                          entity_id=created.id or 0, metadata={"category": created.category.value})
        return created

    def get_service(self, service_id: int) -> ServiceListing:
        listing = self.services.get(service_id)
        if listing is None:
            raise NotFoundError(f"Service {service_id} was not found")
        return listing

    def list_services(self, *, category: str | None = None, status: str | None = None,
                      limit: int = 25, offset: int = 0) -> list[ServiceListing]:
        if not 1 <= limit <= 500 or offset < 0:
            raise ValueError("limit must be 1..500 and offset must be non-negative")
        parsed_category = ServiceCategory(category) if category else None
        parsed_status = VerificationStatus(status) if status else None
        return self.services.list(category=parsed_category, status=parsed_status,
                                  limit=limit, offset=offset)

    def search_services(
        self,
        *,
        category: str | None = None,
        status: str | None = None,
        accessibility: tuple[str, ...] = (),
        latitude_bounds: tuple[float, float] | None = None,
        longitude_ranges: tuple[tuple[float, float], ...] | None = None,
        limit: int | None = 25,
        offset: int = 0,
    ) -> tuple[list[ServiceListing], int]:
        """Return an exact-count database search or spatial candidate set."""
        if limit is not None and not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500")
        if offset < 0 or (limit is None and offset):
            raise ValueError("offset must be non-negative and requires a page limit")
        parsed_category = ServiceCategory(category) if category else None
        parsed_status = VerificationStatus(status) if status else None
        return self.services.search(
            category=parsed_category,
            status=parsed_status,
            accessibility=accessibility,
            latitude_bounds=latitude_bounds,
            longitude_ranges=longitude_ranges,
            limit=limit,
            offset=offset,
        )

    def update_service(self, service_id: int, changes: dict[str, Any],
                       *, actor: str = "operator", expected_version: int | None = None) -> ServiceListing:
        current = self.get_service(service_id)
        allowed = {"name", "category", "description", "address", "latitude", "longitude",
                   "phone", "opening_hours", "accessibility"}
        unknown = set(changes) - allowed
        if unknown:
            raise ValueError(f"Fields cannot be updated: {', '.join(sorted(unknown))}")
        if expected_version is not None and current.version != expected_version:
            from app.repositories import ConcurrentUpdateError
            raise ConcurrentUpdateError("listing version does not match")
        updated = replace(current, **changes, updated_at=utc_now(), version=current.version + 1)
        saved = self.services.save(updated, expected_version=current.version)
        self.audit.record(actor=actor, action="service.updated", entity_type="service",
                          entity_id=service_id, metadata={"version": saved.version})
        return saved

    def verify_service(self, service_id: int, *, actor: str) -> ServiceListing:
        current = self.get_service(service_id)
        updated = replace(current, status=VerificationStatus.VERIFIED,
                          verified_at=utc_now(), updated_at=utc_now(), version=current.version + 1)
        saved = self.services.save(updated, expected_version=current.version)
        self.audit.record(actor=actor, action="service.verified", entity_type="service",
                          entity_id=service_id)
        return saved

    def report_service(self, service_id: int, payload: dict[str, Any],
                       *, reporter_id: str | None = None) -> CommunityReport:
        self.get_service(service_id)
        report = CommunityReport(service_id=service_id, reporter_id=reporter_id, **payload)
        created = self.reports.create(report)
        self.audit.record(actor=reporter_id or "anonymous", action="report.created",
                          entity_type="report", entity_id=created.id or 0,
                          metadata={"service_id": service_id, "reason": created.reason})
        return created

    def review_report(self, report_id: int, status: str, *, actor: str) -> CommunityReport:
        parsed = ReportStatus(status)
        if parsed == ReportStatus.OPEN:
            raise ValueError("a reviewed report must be resolved or dismissed")
        report = self.reports.set_status(report_id, parsed)
        if report is None:
            raise NotFoundError(f"Report {report_id} was not found")
        self.audit.record(actor=actor, action=f"report.{parsed.value}", entity_type="report",
                          entity_id=report_id)
        return report
