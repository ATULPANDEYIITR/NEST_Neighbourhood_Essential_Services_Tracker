"""Moderation policy, duplicate safeguards, and verification audit trail."""

from __future__ import annotations

from dataclasses import replace

from app.models import ServiceListing, VerificationStatus, utc_now
from app.services import ServiceCatalog
from app.services.location_matching import find_potential_duplicates


class VerificationError(RuntimeError):
    pass


class DuplicateListingError(VerificationError):
    def __init__(self, duplicate_ids: list[int]) -> None:
        self.duplicate_ids = duplicate_ids
        super().__init__(f"Potential duplicate listings exist: {', '.join(map(str, duplicate_ids))}")


class VerificationService:
    def __init__(self, catalog: ServiceCatalog, *, duplicate_radius_km: float = 0.15) -> None:
        if not 0 < duplicate_radius_km <= 5:
            raise ValueError("duplicate_radius_km must be greater than 0 and at most 5")
        self.catalog = catalog
        self.duplicate_radius_km = duplicate_radius_km

    def verify(self, service_id: int, *, actor: str, allow_duplicates: bool = False) -> ServiceListing:
        actor = actor.strip()
        if not actor:
            raise ValueError("verifier identity is required")
        listing = self.catalog.get_service(service_id)
        if listing.status == VerificationStatus.VERIFIED:
            return listing
        if listing.status != VerificationStatus.PENDING:
            raise VerificationError("only pending listings can be verified")
        candidates = self.catalog.list_services(limit=500, status=None)
        active_candidates = [item for item in candidates if item.status != VerificationStatus.REJECTED]
        duplicates = find_potential_duplicates(
            listing, active_candidates, radius_km=self.duplicate_radius_km
        )
        duplicate_ids = [item.id for item, _ in duplicates if item.id is not None]
        if duplicate_ids and not allow_duplicates:
            raise DuplicateListingError(duplicate_ids)
        return self.catalog.verify_service(service_id, actor=actor)

    def reject(self, service_id: int, *, actor: str, reason: str) -> ServiceListing:
        actor = actor.strip()
        reason = reason.strip()
        if not actor or not reason:
            raise ValueError("actor and rejection reason are required")
        listing = self.catalog.get_service(service_id)
        if listing.status == VerificationStatus.VERIFIED:
            raise VerificationError("verified listings must be reviewed through a correction workflow")
        updated = replace(
            listing, status=VerificationStatus.REJECTED, verified_at=None,
            updated_at=utc_now(), version=listing.version + 1,
        )
        saved = self.catalog.services.save(updated, expected_version=listing.version)
        self.catalog.audit.record(
            actor=actor, action="service.rejected", entity_type="service",
            entity_id=service_id, metadata={"reason": reason},
        )
        return saved
