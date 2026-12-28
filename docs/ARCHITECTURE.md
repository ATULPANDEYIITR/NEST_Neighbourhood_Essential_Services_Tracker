# NEST architecture

## Runtime design

NEST is a Python 3.11+ application with a dependency-free domain and persistence core. The HTTP adapter uses WSGI; Gunicorn is the container process manager.

- **Domain (app/models.py):** immutable, validated service listings, accessibility features, verification states, and community reports.
- **Persistence (app/database.py, app/repositories.py):** SQLite schema, transactions, parameterized SQL, foreign keys, indexes, and optimistic version checks.
- **Use cases (app/services/):** service catalogue and moderation policy.
- **Discovery (app/locations.py, app/services/location_matching.py):** Haversine distance, nearby search, and conservative duplicate candidates.
- **Reporting and analytics (app/reports.py, app/analytics/):** report queue and metrics based only on supplied records.
- **HTTP (app/api.py):** JSON request validation, versioned routes, error mapping, request IDs, and security headers.
- **Operations (app/backup.py, app/cli.py):** consistent SQLite backup, database initialization, and a local development server.

## Data lifecycle

New service submissions are pending. Only verified listings appear in public discovery. An operator can verify or reject a listing. Community reports are separate records and do not automatically change listing status. Every application-level creation, update, verification, rejection, and report decision creates an audit event.

## Concurrency and persistence

Each write uses a SQLite BEGIN IMMEDIATE transaction. Service updates use a monotonically increasing version field. API clients may send the current version in If-Match; stale writes return HTTP 409. SQLite uses foreign-key enforcement, a busy timeout, WAL mode for file databases, and indexes for common category/status and report lookups.

## Geographic search

Coordinates are validated as latitude/longitude. Distance is calculated with the Haversine formula. Radius searches are capped by NEST_MAX_SEARCH_RADIUS_KM. The current version loads at most 500 candidate records per search request; use a spatial database or indexed bounding-box query before scaling to very large catalogues.

## Deliberate scope boundaries

The current implementation does not include a browser frontend, external geocoding, push notifications, identity-provider integration, multi-tenant isolation, or a distributed cache. It does not claim to provide live opening-hours data. These require separately selected providers and operational requirements.
