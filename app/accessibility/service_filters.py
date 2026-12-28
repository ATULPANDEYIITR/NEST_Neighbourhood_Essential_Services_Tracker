"""Composable accessibility filters for service discovery."""

from __future__ import annotations

from collections.abc import Iterable

from app.models import AccessibilityFeatures, ServiceListing, VerificationStatus


FEATURE_NAMES = frozenset(AccessibilityFeatures.__dataclass_fields__)


def filter_accessible_services(
    listings: Iterable[ServiceListing],
    *,
    wheelchair_accessible: bool = False,
    accessible_toilet: bool = False,
    step_free_access: bool = False,
    hearing_support: bool = False,
    visual_support: bool = False,
    verified_only: bool = True,
) -> list[ServiceListing]:
    """Apply AND semantics to requested features; unspecified features do not constrain results."""
    requirements = {
        "wheelchair_accessible": wheelchair_accessible,
        "accessible_toilet": accessible_toilet,
        "step_free_access": step_free_access,
        "hearing_support": hearing_support,
        "visual_support": visual_support,
    }
    if any(not isinstance(value, bool) for value in requirements.values()) or not isinstance(verified_only, bool):
        raise ValueError("accessibility requirements and verified_only must be booleans")
    selected: list[ServiceListing] = []
    for listing in listings:
        if verified_only and listing.status != VerificationStatus.VERIFIED:
            continue
        if all(not required or getattr(listing.accessibility, name) for name, required in requirements.items()):
            selected.append(listing)
    return selected


def accessibility_coverage(listings: Iterable[ServiceListing]) -> dict[str, dict[str, int | float]]:
    """Summarize declared feature counts and percentages without assuming missing means accessible."""
    items = list(listings)
    total = len(items)
    return {
        name: {
            "count": count,
            "percentage": round((count / total) * 100, 2) if total else 0.0,
        }
        for name in sorted(FEATURE_NAMES)
        for count in [sum(bool(getattr(item.accessibility, name)) for item in items)]
    }
