# NEST | Neighbourhood Essential Services Tracker

NEST is a community-maintained application for discovering and maintaining information about neighbourhood essentials such as drinking-water points, public toilets, pharmacies, healthcare facilities, repair shops, groceries, and shelters.

The current release provides a validated Python domain model, transactional SQLite persistence, verified-only public discovery, proximity search, accessibility filters, community correction reports with privacy-preserving abuse controls, operator verification, duplicate checks, stale-listing review, audit events, coverage analytics, a responsive browser interface, a JSON REST API, database backup, Docker deployment, and GitHub Actions CI.

## Capabilities

- **Service catalogue:** create, read, update, and verify neighbourhood service listings.
- **Location search:** SQL-indexed geographic bounding-box candidate retrieval followed by exact Haversine distance ranking, including antimeridian and polar handling.
- **Accessibility:** wheelchair access, accessible toilets, step-free access, hearing support, and visual support filters.
- **Community corrections:** submit reports about inaccurate or outdated listings and process an operator moderation queue.
- **Trust and quality:** pending/verified/rejected states, conservative duplicate candidates, stale-listing checks, completeness scoring, audit events, and a paginated operator activity feed.
- **Analytics:** category counts, verification rate, accessibility coverage, and report status summaries.
- **Security:** bearer-token protection for operator operations, constant-time token comparison, privacy-preserving SQLite-backed public-report rate limiting, input validation, size limits, parameterized SQL, safe error responses, and optimistic concurrency.
- **Operations:** SQLite online backup, health endpoint, non-root Docker image, Compose configuration, and CI tests.

## Requirements

- Python 3.11 or newer.
- Docker Engine and Docker Compose for container deployment.
- Gunicorn is installed from requirements.txt for the container runtime. The application domain and tests use the Python standard library.

## Run locally

~~~powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m app.cli init-db
python -m unittest discover -s tests -v
$env:NEST_API_TOKEN = [Convert]::ToBase64String((1..48 | ForEach-Object { Get-Random -Maximum 256 }))
python -m app.cli serve --host 127.0.0.1 --port 8000
~~~

The built-in WSGI server is for local development. Use Gunicorn behind TLS termination for deployment.

## Docker deployment

Set NEST_API_TOKEN to a strong secret in the shell or deployment secret manager:

~~~sh
export NEST_API_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
docker compose up --build -d
docker compose ps
~~~

The application is available at http://localhost:8000. Persisted data lives in the nest-data volume. Do not expose the service directly to the public internet without TLS, network restrictions, secret management, backups, and monitoring.

## API quick reference

- GET /healthz
- GET /api/v1/services
- GET /api/v1/services/{id}
- POST /api/v1/services (operator token)
- PATCH /api/v1/services/{id} (operator token)
- POST /api/v1/services/{id}/verify (operator token)
- POST /api/v1/services/{id}/reports
- GET /api/v1/reports (operator token)
- POST /api/v1/reports/{id}/review (operator token)
- GET /api/v1/analytics/coverage
- GET /api/v1/quality/stale (operator token)
- GET /api/v1/audit-events (operator token, filters and pagination)

See the API documentation for request payloads, filters, status codes, and authentication.

## Project layout

~~~text
app/
  accessibility/       Accessibility discovery filters
  analytics/           Service coverage metrics
  services/            Catalogue and moderation use cases
  api.py               Versioned WSGI JSON API
  backup.py             Consistent SQLite backup
  config.py             Environment-backed settings
  database.py           SQLite schema and transaction manager
  locations.py          Geographic distance and bounding-box helpers
  models.py             Validated domain entities
  quality.py            Staleness and completeness checks
  reports.py            Community report workflow
  repositories.py       Persistence and audit repositories
  security.py           Bearer-token validation
  rate_limiting.py      HMAC-fingerprinted SQLite rate limiting
  cli.py                Operational commands
  static.py             Allow-listed static file middleware
  web.py                Combined browser and API WSGI entry point
web/                    Responsive browser client and service worker
tests/                  Unit and WSGI integration tests
docs/                   Architecture, API, security, operations
.github/workflows/      CI checks
~~~

## Quality checks

~~~sh
python -m compileall -q app tests
python -m unittest discover -s tests -v
ruff check app tests
~~~

GitHub Actions runs the test and lint suite on Python 3.11 and 3.13.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| NEST_DATABASE_PATH | data/nest.sqlite3 | SQLite database path |
| NEST_API_TOKEN | unset | Required for operator writes; fallback HMAC key for rate-limit fingerprints |
| NEST_RATE_LIMIT_SECRET | NEST_API_TOKEN | Optional dedicated secret for rate-limit fingerprints (minimum 32 characters) |
| NEST_PUBLIC_REPORT_RATE_LIMIT | 10 | Public correction reports per client per window |
| NEST_PUBLIC_REPORT_RATE_WINDOW_SECONDS | 3600 | Fixed rate-limit window in seconds |
| NEST_MAX_REQUEST_BYTES | 1048576 | Maximum JSON request body |
| NEST_DEFAULT_PAGE_SIZE | 25 | Default page size |
| NEST_MAX_PAGE_SIZE | 100 | API page-size ceiling |
| NEST_MAX_SEARCH_RADIUS_KM | 50 | Maximum permitted discovery radius |
| NEST_STALE_AFTER_DAYS | 180 | Staleness policy setting |
| NEST_LOG_LEVEL | INFO | Python logging level |

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Prioritized engineering roadmap](docs/ROADMAP.md)
- [API reference](docs/API.md)
- [Security controls](docs/SECURITY.md)
- [Operations and backup guide](docs/OPERATIONS.md)
- [Development guide](CONTRIBUTING.md)
- [Security reporting](SECURITY.md)

## Current limitations

NEST currently has no external geocoding provider, identity-provider integration, per-user RBAC, cross-host distributed rate limiter, notifications, or PostGIS backend. Coverage and stale-listing analytics still use bounded 500-record samples and should be converted to database aggregates for very large catalogues. Opening hours are community-supplied rather than live. Production deployment requires TLS, managed secrets, network restrictions, monitoring, off-host backups, and restore testing.

## License

MIT. See LICENSE.
