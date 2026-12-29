# Operations guide

## Local setup

Requires Python 3.11 or newer.

~~~powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m app.cli init-db
python -m unittest discover -s tests -v
~~~

Configure the database with NEST_DATABASE_PATH. Set a random NEST_API_TOKEN for operator access. Configure a separate NEST_RATE_LIMIT_SECRET (at least 32 characters) so rate-limit fingerprints remain stable if the operator token rotates. Public correction reports default to 10 submissions per client per 3600-second window; tune NEST_PUBLIC_REPORT_RATE_LIMIT and NEST_PUBLIC_REPORT_RATE_WINDOW_SECONDS as needed. The limiter is stored in SQLite and works across workers sharing that database, but not across separate hosts. Start the development server with:

~~~powershell
python -m app.cli serve --host 127.0.0.1 --port 8000
~~~

The built-in WSGI server is for development only. Open http://127.0.0.1:8000/ in a browser for the resident discovery interface and operator console. The API is served on the same origin under /api/v1. Geolocation is optional and is requested only when a resident selects Use my location.

## Docker

Set a strong NEST_API_TOKEN in the shell, then run:

~~~sh
docker compose up --build -d
docker compose ps
docker compose logs -f nest
~~~

The container listens on port 8000 and stores SQLite data in the nest-data named volume. Put a TLS reverse proxy in front of the service before exposing it publicly.

## Backups and restore

Create an online backup with:

~~~sh
docker compose exec nest python -c "from app.backup import backup_database; backup_database('/data/nest.sqlite3', '/data/nest-backup.sqlite3')"
~~~

For off-host retention, copy the resulting backup to a separately controlled storage location. Restore by stopping the service, preserving the old database, replacing the database file with a verified backup, then starting the service and checking /healthz. Perform periodic restore drills.

## Diagnostics

- Browser application: GET /
- Health: GET /healthz
- Logs: docker compose logs --tail=200 nest
- CI: inspect the GitHub Actions run for the commit.
- Database: run PRAGMA integrity_check on a protected copy or during a maintenance window.

## Limitations

The current geospatial lookup inspects at most 500 records per request. SQLite is a single-node store. Use PostgreSQL/PostGIS and a background task system when usage, concurrent writes, or spatial query volume exceed this design.
