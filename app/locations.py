"""Geographic helpers using the Haversine great-circle distance."""

from __future__ import annotations

import math


EARTH_RADIUS_KM = 6371.0088


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return great-circle distance in kilometres between two valid coordinates."""
    values = (lat1, lon1, lat2, lon2)
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) for value in values):
        raise ValueError("coordinates must be finite numbers")
    if not -90 <= lat1 <= 90 or not -90 <= lat2 <= 90:
        raise ValueError("latitude must be between -90 and 90")
    if not -180 <= lon1 <= 180 or not -180 <= lon2 <= 180:
        raise ValueError("longitude must be between -180 and 180")
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = math.sin(delta_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(min(1.0, a)))



def geographic_bounds(
    latitude: float, longitude: float, radius_km: float
) -> tuple[tuple[float, float], tuple[tuple[float, float], ...]]:
    """Return a conservative latitude/longitude box for a radius search.

    Longitude ranges are split when the search crosses the antimeridian. If the
    search circle reaches a pole, all longitudes are included to avoid false negatives.
    Exact inclusion is still decided by the Haversine distance calculation.
    """
    haversine_km(latitude, longitude, latitude, longitude)
    if (
        isinstance(radius_km, bool)
        or not isinstance(radius_km, (int, float))
        or not math.isfinite(radius_km)
        or not 0 < radius_km <= 500
    ):
        raise ValueError("radius_km must be finite, greater than 0 and at most 500")

    angular_distance = radius_km / EARTH_RADIUS_KM
    center_latitude = math.radians(latitude)
    min_latitude = max(-math.pi / 2, center_latitude - angular_distance)
    max_latitude = min(math.pi / 2, center_latitude + angular_distance)
    latitude_bounds = (math.degrees(min_latitude), math.degrees(max_latitude))

    if min_latitude <= -math.pi / 2 or max_latitude >= math.pi / 2:
        longitude_ranges = ((-180.0, 180.0),)
    else:
        ratio = math.sin(angular_distance) / math.cos(center_latitude)
        longitude_delta = math.degrees(math.asin(min(1.0, max(-1.0, ratio))))
        west = longitude - longitude_delta
        east = longitude + longitude_delta
        if west < -180.0:
            longitude_ranges = ((west + 360.0, 180.0), (-180.0, east))
        elif east > 180.0:
            longitude_ranges = ((west, 180.0), (-180.0, east - 360.0))
        else:
            longitude_ranges = ((west, east),)
    return latitude_bounds, longitude_ranges
