"""Data-quality checks for stale and incomplete community listings."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from collections.abc import Iterable

from app.models import ServiceListing


def stale_listings(
    listings: Iterable[ServiceListing],
    *,
    older_than_days: int = 180,
    now: datetime | None = None,
) -> list[ServiceListing]:
    if isinstance(older_than_days, bool) or older_than_days < 1:
        raise ValueError("older_than_days must be a positive integer")
    reference = now or datetime.now(timezone.utc)
    if reference.tzinfo is None:
        reference = reference.replace(tzinfo=timezone.utc)
    cutoff = reference - timedelta(days=older_than_days)
    stale: list[ServiceListing] = []
    for listing in listings:
        try:
            updated = datetime.fromisoformat(listing.updated_at.replace("Z", "+00:00"))
        except ValueError:
            stale.append(listing)
            continue
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=timezone.utc)
        if updated < cutoff:
            stale.append(listing)
    return sorted(stale, key=lambda item: (item.updated_at, item.id or 0))


def listing_completeness(listing: ServiceListing) -> dict[str, object]:
    checks = {
        "name": bool(listing.name.strip()),
        "category": bool(listing.category),
        "address": bool(listing.address.strip()),
        "coordinates": listing.latitude is not None and listing.longitude is not None,
        "description": bool(listing.description.strip()),
        "phone": bool(listing.phone),
        "opening_hours": bool(listing.opening_hours),
    }
    completed = sum(checks.values())
    return {
        "score_pct": round(completed * 100 / len(checks), 2),
        "completed_fields": completed,
        "total_fields": len(checks),
        "checks": checks,
    }
