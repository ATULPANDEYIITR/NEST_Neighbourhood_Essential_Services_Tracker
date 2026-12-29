# NEST architecture

## Runtime design

NEST is a Python 3.11+ application with a dependency-free domain and persistence core. The API is WSGI; Gunicorn is the container process manager.

- **Domain (app/models.py):** immutable, validated service listings, accessibility features, verification states, and community reports.
- **Persistence (app/database.py, app/repositories.py, app/migrations.py):** SQLite schema, versioned migrations, transactions, parameterized SQL, foreign keys, indexes, and optimistic version checks.
- **Use cases (app/services/):** catalogue operations, moderation and duplicate policy.
- **Discovery (app/locations.py, app/services/location_matching.py):** indexed SQLite bounding-box candidate selection, exact Haversine distance ranking, antimeridian/polar handling, and conservative duplicate candidates.
- **Catalogue queries (app/repositories.py, app/services/__init__.py):** parameterized SQL filters, exact count queries, accessibility JSON predicates, and database-side pagination.
- **Reporting and analytics (app/reports.py, app/analytics/):** moderation queue and metrics based only on supplied records.
- **HTTP (app/api.py):** JSON request validation, versioned routes, error mapping, request IDs and security headers.
- **Abuse controls (app/rate_limiting.py):** atomic SQLite fixed-window counters keyed by HMAC fingerprints of WSGI client addresses; raw network addresses are not stored.
- **Audit operations (app/repositories.py, app/api.py):** indexed, parameterized audit filtering with bounded pagination and an operator-only activity feed.
- **Browser app (web/, app/static.py, app/web.py):** responsive client served from the same origin; the service worker caches only static application-shell files and never caches API responses.
- **Operations (app/backup.py, app/cli.py):** consistent SQLite backup, database initialization and a local development server.

## Data lifecycle

New service submissions are pending. Only verified listings appear in public discovery. An operator can verify or reject a listing. Community reports are separate records and do not automatically change listing status. Application-level creation, update, verification, rejection, and report decisions create audit events.

## Migrations, concurrency and persistence

Migrations are numbered in app/migrations.py and recorded in schema_migrations. New databases apply every migration once; known applied versions are skipped on startup. Each write uses a SQLite BEGIN IMMEDIATE transaction. Service updates use a monotonically increasing version field. API clients may send the current version in If-Match; stale writes return HTTP 409. SQLite uses foreign-key enforcement, a busy timeout, WAL mode for file databases, and indexes for common catalogue and report lookups.

## Geographic search

Coordinates are validated as latitude/longitude. Distance is calculated with the Haversine formula. Radius searches are capped by NEST_MAX_SEARCH_RADIUS_KM. The current version loads at most 500 candidate records per request; use a spatial database or indexed bounding-box query before scaling to very large catalogues.

## Deliberate scope boundaries

The current implementation does not include external geocoding, push notifications, identity-provider integration, multi-tenant isolation, a distributed cache, or PostGIS. It does not claim to provide live opening-hours data. The operator console uses a shared bearer secret, not per-user RBAC. These require separately selected providers and operational requirements.
