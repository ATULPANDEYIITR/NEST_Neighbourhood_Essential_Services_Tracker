# NEST engineering roadmap

This roadmap is based on the repository implementation and documented operational limits as of 2026-12-29. It preserves the current Python/WSGI, SQLite, and browser architecture until measured scale or product requirements justify a larger change.

## Completed on the current development branch

- [x] Privacy-preserving fixed-window throttling for public correction reports, backed by SQLite and keyed HMAC fingerprints.
- [x] Operator-only filtered and paginated audit-history API and activity panel.
- [x] Indexed SQLite service discovery with database-side category/accessibility/status filters and exact result counts.
- [x] Geographic bounding-box candidate lookup with exact Haversine ranking, including antimeridian and polar handling.
- [x] Tests and documentation for these features; see the branch commits and CI run.

## Prioritized next milestones

### P0 — Security, identity, and data governance

1. **Per-user authentication:** replace the shared operator bearer token with an OIDC-compatible identity provider and short-lived sessions.
2. **Role-based access control:** define resident, contributor, verifier, moderator, operator, and administrator permissions; enforce authorization per route and use case.
3. **Auditable actor identity:** record stable internal actor IDs and role context, avoid using untrusted reporter-supplied identifiers as privileged audit identities, and define actor data retention.
4. **Distributed abuse controls:** move rate-limit counters to a shared store if the application spans multiple hosts; add adaptive abuse signals and reviewable policy controls.
5. **Privacy lifecycle:** document data classification, consent, retention, deletion, export, and incident response for reporter and operator data.
6. **Audit integrity and retention:** add tamper-evident event chaining or external append-only archival, retention controls, and integrity verification.

### P1 — Backend reliability and API quality

7. **Idempotent writes:** support Idempotency-Key on service submissions and community reports to protect clients from retries and duplicate records.
8. **Cursor pagination:** add stable keyset pagination for high-volume feeds and audit history when offset pagination becomes expensive.
9. **Transactional outbox:** record notification work in the same database transaction as business changes, then process delivery asynchronously with retries.
10. **API schema contract:** publish an OpenAPI document, validate request/response contracts, and generate a compatibility check in CI.
11. **Structured observability:** emit structured request logs, latency/error metrics, correlation IDs, and readiness/liveness signals without logging secrets or personal data.
12. **Database operations:** add explicit WAL/checkpoint policy, busy/lock telemetry, integrity checks, migration rollback guidance, and restore verification.

### P1 — Data and geographic capabilities

13. **Geocoding abstraction:** add provider interfaces, address normalization, confidence scores, and operator review; do not silently substitute geocoded coordinates.
14. **PostgreSQL/PostGIS path:** define a tested migration plan for larger catalogues, spatial indexes, concurrent writers, and multi-host operation. Adopt only when measured demand justifies it.
15. **Structured opening hours:** store timezone-aware weekly schedules, exceptional closures, and holiday overrides rather than relying only on free-text descriptions.
16. **Listing freshness workflow:** add confirmed-at timestamps, owner/operator revalidation prompts, expiry states, and freshness metrics distinct from ordinary edits.
17. **Duplicate-resolution workflow:** improve candidate ranking with normalized names, address similarity, category-specific rules, and an operator merge/reject process that preserves provenance.

### P2 — Resident and operator experience

18. **Map-based discovery:** introduce a keyboard-accessible map with clustered results, list/map synchronization, and a no-map fallback.
19. **Offline-safe resident experience:** cache only public catalogue content, support offline drafts for corrections, and synchronize them with explicit conflict handling; never cache operator credentials or private endpoints.
20. **Accessibility assurance:** add automated accessibility checks and manual screen-reader, keyboard, contrast, zoom, and mobile-device verification.
21. **Localization:** support Hindi and English message catalogs, translated service categories, and locale-aware dates and numbers.
22. **Resident preferences:** add optional saved areas, favorite services, and notification preferences with explicit consent and deletion controls.
23. **Operational reporting:** provide CSV exports and filtered dashboards for service coverage, verification backlog, report resolution time, and data freshness.

### P2 — Delivery, security assurance, and scale

24. **Supply-chain controls:** pin third-party GitHub Actions to reviewed commit SHAs, generate an SBOM, enable dependency update automation, and add repository secret scanning.
25. **Security analysis:** add CodeQL or an equivalent static analysis workflow, focused API security tests, and periodic dependency/license review.
26. **Deployment hardening:** document and automate TLS reverse proxy configuration, managed secrets, non-public database volume access, host patching, and least-privilege network rules.
27. **Backup resilience:** automate encrypted off-host backups, retention rotation, restore drills, and an auditable recovery-point/recovery-time objective.
28. **Performance validation:** add repeatable synthetic datasets and load tests for discovery, moderation, audit history, SQLite lock contention, and backup impact.
29. **Release governance:** introduce versioned releases, migration compatibility checks, staged deployment, rollback procedures, and a release checklist.
30. **Operational alerting:** define service-level indicators for availability, 5xx rate, request latency, queue age, database health, backup age, and disk capacity.

## Suggested sequence

| Order | Milestone | Exit criteria |
|---|---|---|
| 1 | Per-user identity and RBAC | Route and service-level authorization tests cover every privileged action |
| 2 | Idempotency and transactional outbox | Retries do not duplicate writes; notification delivery is recoverable |
| 3 | Structured observability and database operations | Dashboards/alerts and a successful documented restore drill |
| 4 | Listing freshness and structured hours | Revalidation and closure rules are testable and visible to operators |
| 5 | Geocoding and duplicate resolution | Provider confidence and merge provenance are retained |
| 6 | PostGIS evaluation | Benchmark evidence demonstrates SQLite limits have been reached |
| 7 | Map, localization, and offline improvements | Accessibility and browser/device test gates pass |
| 8 | Supply-chain and release governance | Reproducible release pipeline, SBOM, security scan, and rollback drill |

## Delivery principles

- Keep the current working architecture until evidence supports a change.
- Ship each milestone on a separate development branch or clearly separated pull request.
- Require tests and migration validation before merging.
- Never place secrets, authentication tokens, raw reporter network addresses, or private operator data in logs or fixtures.
- Treat a green CI run as necessary but not sufficient for production readiness.
- Do not describe NEST as production-ready until TLS, managed secrets, identity/RBAC, monitoring, off-host backups, restore drills, and operational ownership are in place.
