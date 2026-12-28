"""Community report operations and moderation queue summaries."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from app.models import CommunityReport, ReportStatus
from app.repositories import ReportRepository
from app.services import ServiceCatalog


class ReportManager:
    def __init__(self, catalog: ServiceCatalog, repository: ReportRepository) -> None:
        self.catalog = catalog
        self.repository = repository

    def submit(self, service_id: int, reason: str, details: str = "",
               *, reporter_id: str | None = None) -> CommunityReport:
        return self.catalog.report_service(
            service_id, {"reason": reason, "details": details}, reporter_id=reporter_id
        )

    def queue(self, *, status: str = "open", limit: int = 100) -> list[CommunityReport]:
        if not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500")
        return self.repository.list(status=ReportStatus(status), limit=limit)

    def review(self, report_id: int, decision: str, *, actor: str) -> CommunityReport:
        if decision not in {ReportStatus.RESOLVED.value, ReportStatus.DISMISSED.value}:
            raise ValueError("decision must be resolved or dismissed")
        return self.catalog.review_report(report_id, decision, actor=actor)


def report_summary(reports: Iterable[CommunityReport]) -> dict[str, Any]:
    items = list(reports)
    return {
        "total": len(items),
        "by_status": {
            status.value: sum(item.status == status for item in items)
            for status in ReportStatus
        },
        "by_reason": {
            reason: sum(item.reason == reason for item in items)
            for reason in sorted({item.reason for item in items})
        },
    }
