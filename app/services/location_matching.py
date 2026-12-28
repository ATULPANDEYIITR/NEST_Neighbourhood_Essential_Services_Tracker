"""Distance-aware discovery and nearby duplicate matching."""

from __future__ import annotations

from app.locations import haversine_km
from app.models import ServiceListing


def nearby_services(listings: list[ServiceListing], *, latitude: float, longitude: float,
                    radius_km: float = 5.0, verified_only: bool = True) -> list[tuple[ServiceListing, float]]:
    if isinstance(radius_km, bool) or not 0 < radius_km <= 500:
        raise ValueError("radius_km must be greater than 0 and at most 500")
    matches: list[tuple[ServiceListing, float]] = []
    for listing in listings:
        if verified_only and listing.status.value != "verified":
            continue
        distance = haversine_km(latitude, longitude, listing.latitude, listing.longitude)
        if distance <= radius_km:
            matches.append((listing, distance))
    return sorted(matches, key=lambda item: (item[1], item[0].name.casefold()))


def find_potential_duplicates(candidate: ServiceListing, listings: list[ServiceListing],
                              *, radius_km: float = 0.15) -> list[tuple[ServiceListing, float]]:
    """Find same-category listings with similar names close to a candidate."""
    candidate_name = " ".join(candidate.name.casefold().split())
    matches: list[tuple[ServiceListing, float]] = []
    for listing in listings:
        if listing.id == candidate.id or listing.category != candidate.category:
            continue
        other_name = " ".join(listing.name.casefold().split())
        if candidate_name != other_name:
            continue
        distance = haversine_km(candidate.latitude, candidate.longitude,
                                listing.latitude, listing.longitude)
        if distance <= radius_km:
            matches.append((listing, distance))
    return sorted(matches, key=lambda item: item[1])
