"""Validated domain models for neighbourhood services and community reports."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from typing import Any


class ServiceCategory(StrEnum):
    WATER = "water"
    PUBLIC_TOILET = "public_toilet"
    PHARMACY = "pharmacy"
    HEALTHCARE = "healthcare"
    REPAIR = "repair"
    GROCERY = "grocery"
    SHELTER = "shelter"
    OTHER = "other"


class VerificationStatus(StrEnum):
    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"


class ReportStatus(StrEnum):
    OPEN = "open"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _text(value: str, name: str, maximum: int, *, required: bool = False) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{name} must be a string")
    normalized = value.strip()
    if required and not normalized:
        raise ValueError(f"{name} is required")
    if len(normalized) > maximum:
        raise ValueError(f"{name} must be at most {maximum} characters")
    return normalized


@dataclass(frozen=True, slots=True)
class AccessibilityFeatures:
    wheelchair_accessible: bool = False
    accessible_toilet: bool = False
    step_free_access: bool = False
    hearing_support: bool = False
    visual_support: bool = False

    def __post_init__(self) -> None:
        for key, value in asdict(self).items():
            if not isinstance(value, bool):
                raise ValueError(f"{key} must be a boolean")

    @classmethod
    def from_value(cls, value: dict[str, Any] | None) -> "AccessibilityFeatures":
        if value is None:
            return cls()
        allowed = set(cls.__dataclass_fields__)
        unknown = set(value) - allowed
        if unknown:
            raise ValueError(f"Unknown accessibility features: {', '.join(sorted(unknown))}")
        return cls(**value)

    def to_dict(self) -> dict[str, bool]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class ServiceListing:
    name: str
    category: ServiceCategory
    latitude: float
    longitude: float
    address: str
    description: str = ""
    phone: str | None = None
    opening_hours: str | None = None
    accessibility: AccessibilityFeatures = field(default_factory=AccessibilityFeatures)
    status: VerificationStatus = VerificationStatus.PENDING
    id: int | None = None
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)
    verified_at: str | None = None
    created_by: str | None = None
    version: int = 1

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", _text(self.name, "name", 160, required=True))
        object.__setattr__(self, "address", _text(self.address, "address", 300, required=True))
        object.__setattr__(self, "description", _text(self.description, "description", 2000))
        if not isinstance(self.category, ServiceCategory):
            try:
                object.__setattr__(self, "category", ServiceCategory(self.category))
            except (ValueError, TypeError) as exc:
                raise ValueError("category is not supported") from exc
        if not isinstance(self.status, VerificationStatus):
            try:
                object.__setattr__(self, "status", VerificationStatus(self.status))
            except (ValueError, TypeError) as exc:
                raise ValueError("status is not supported") from exc
        for field_name, value in (("latitude", self.latitude), ("longitude", self.longitude)):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"{field_name} must be a finite number")
        if not -90 <= self.latitude <= 90:
            raise ValueError("latitude must be between -90 and 90")
        if not -180 <= self.longitude <= 180:
            raise ValueError("longitude must be between -180 and 180")
        if self.phone is not None:
            phone = _text(self.phone, "phone", 40)
            if phone and len(phone) < 5:
                raise ValueError("phone must contain at least 5 characters")
            object.__setattr__(self, "phone", phone or None)
        if self.opening_hours is not None:
            object.__setattr__(self, "opening_hours", _text(self.opening_hours, "opening_hours", 300) or None)
        if not isinstance(self.accessibility, AccessibilityFeatures):
            object.__setattr__(self, "accessibility", AccessibilityFeatures.from_value(self.accessibility))
        if self.id is not None and (isinstance(self.id, bool) or self.id < 1):
            raise ValueError("id must be a positive integer")
        if self.version < 1:
            raise ValueError("version must be positive")
        if self.created_by is not None:
            object.__setattr__(self, "created_by", _text(self.created_by, "created_by", 120) or None)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["category"] = self.category.value
        data["status"] = self.status.value
        data["accessibility"] = self.accessibility.to_dict()
        return data


@dataclass(frozen=True, slots=True)
class CommunityReport:
    service_id: int
    reason: str
    details: str = ""
    reporter_id: str | None = None
    id: int | None = None
    status: ReportStatus = ReportStatus.OPEN
    created_at: str = field(default_factory=utc_now)
    resolved_at: str | None = None

    def __post_init__(self) -> None:
        if isinstance(self.service_id, bool) or self.service_id < 1:
            raise ValueError("service_id must be a positive integer")
        object.__setattr__(self, "reason", _text(self.reason, "reason", 80, required=True))
        object.__setattr__(self, "details", _text(self.details, "details", 2000))
        if self.reporter_id is not None:
            object.__setattr__(self, "reporter_id", _text(self.reporter_id, "reporter_id", 120) or None)
        if not isinstance(self.status, ReportStatus):
            try:
                object.__setattr__(self, "status", ReportStatus(self.status))
            except (ValueError, TypeError) as exc:
                raise ValueError("report status is not supported") from exc

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "service_id": self.service_id,
            "reason": self.reason,
            "details": self.details,
            "reporter_id": self.reporter_id,
            "status": self.status.value,
            "created_at": self.created_at,
            "resolved_at": self.resolved_at,
        }
