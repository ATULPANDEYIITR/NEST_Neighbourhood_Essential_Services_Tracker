"""Evidence-based service coverage summaries for dashboards and exports."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from typing import Any

from app.accessibility.service_filters import accessibility_coverage
from app.models import CommunityReport, ServiceListing, VerificationStatus


def coverage_summary(
    listings: Iterable[ServiceListing],
    reports: Iterable[CommunityReport] = (),
    *,
    area_km2: float | None = None,
    population: int | None = None,
) -> dict[str, Any]:
    """Calculate coverage metrics from supplied records; never invent area or population."""
    services = list(listings)
    report_items = list(reports)
    total = len(services)
    verified = sum(item.status == VerificationStatus.VERIFIED for item in services)
    category_counts = Counter(item.category.value for item in services)
    result: dict[str, Any] = {
        "total_services": total,
        "verified_services": verified,
        "pending_services": sum(item.status == VerificationStatus.PENDING for item in services),
        "rejected_services": sum(item.status == VerificationStatus.REJECTED for item in services),
        "verification_rate_pct": round(verified * 100 / total, 2) if total else 0.0,
        "category_counts": dict(sorted(category_counts.items())),
        "accessibility": accessibility_coverage(services),
        "reports": {
            "total": len(report_items),
            "open": sum(item.status.value == "open" for item in report_items),
            "resolved": sum(item.status.value == "resolved" for item in report_items),
            "dismissed": sum(item.status.value == "dismissed" for item in report_items),
        },
    }
    if area_km2 is not None:
        if isinstance(area_km2, bool) or area_km2 <= 0:
            raise ValueError("area_km2 must be greater than zero")
        result["services_per_km2"] = round(total / area_km2, 3)
    if population is not None:
        if isinstance(population, bool) or not isinstance(population, int) or population <= 0:
            raise ValueError("population must be a positive integer")
        result["services_per_1000_residents"] = round(total * 1000 / population, 3)
    return result
