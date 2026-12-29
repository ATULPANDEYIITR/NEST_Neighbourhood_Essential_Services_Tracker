# NEST REST API

Base path: /api/v1. Responses are UTF-8 JSON. The health endpoint is GET /healthz.

## Authentication

Read-only verified-listing discovery is public. All operator actions require an Authorization header using a Bearer token:

    Authorization: Bearer <NEST_API_TOKEN>

Set a strong random token in the process environment. If no token is configured, write operations return HTTP 503 and remain disabled. Never commit the token.

## Endpoints

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | /services | Public | Browse verified listings |
| GET | /services/{id} | Public for verified listing; operator for all | Retrieve a listing |
| POST | /services | Operator | Submit a listing (created as pending) |
| PATCH | /services/{id} | Operator | Update a listing |
| POST | /services/{id}/verify | Operator | Verify after duplicate checks |
| POST | /services/{id}/reports | Public, rate limited | Submit a community correction report |
| GET | /reports?status=open | Operator | Read moderation queue |
| POST | /reports/{id}/review | Operator | Resolve or dismiss a report |
| GET | /analytics/coverage | Public summary; operator sees all statuses and reports | Coverage metrics |
| GET | /quality/stale | Operator | Find listings beyond the configured freshness threshold |
| GET | /audit-events | Operator | Search and paginate immutable audit events |

## Discovery parameters

GET /services?category=pharmacy&page=1&page_size=25

Service discovery applies category, accessibility, and status filters in SQLite and returns exact result totals for the selected filter set. Page limits are applied in the database rather than truncating the catalogue at 500 rows.

Nearby search requires both coordinates. NEST first uses indexed geographic bounding boxes to retrieve candidates, then applies exact Haversine distance filtering and distance ordering. Antimeridian-crossing searches use split longitude ranges; polar searches include all longitudes.

GET /services?latitude=26.8467&longitude=80.9462&radius_km=5

Accessibility filters use boolean parameters: wheelchair_accessible, accessible_toilet, step_free_access, hearing_support, and visual_support. Multiple enabled filters use AND semantics. Public discovery returns verified records only.

Operators can review the audit trail with GET /audit-events?page=1&page_size=25. Optional exact-match filters are actor, action, entity_type, and entity_id. Audit history is newest-first and includes the structured metadata recorded with each event. Operators can review stale records with GET /quality/stale. The response includes the configured older_than_days threshold and the matching listing records. The threshold is controlled by NEST_STALE_AFTER_DAYS.

## Create a service

Send a JSON object with name, category, latitude, longitude, and address. Optional fields are description, phone, opening_hours, and accessibility. Categories: water, public_toilet, pharmacy, healthcare, repair, grocery, shelter, other.

Example:

~~~json
{
  "name": "Ward water point",
  "category": "water",
  "latitude": 26.8467,
  "longitude": 80.9462,
  "address": "Ward 12",
  "accessibility": {
    "wheelchair_accessible": true,
    "step_free_access": true
  }
}
~~~

## Errors and concurrency

Errors return an error code and a safe message. Common status codes: 400 invalid input, 401 missing/invalid token, 404 missing resource, 409 concurrent update or moderation conflict, 413 oversized request, 429 public report rate limit exceeded, 503 write API not configured. Public report responses include RateLimit-Limit, RateLimit-Remaining, and RateLimit-Reset; rejected requests include Retry-After. Responses include an X-Request-ID.

Public correction reports are limited by NEST_PUBLIC_REPORT_RATE_LIMIT (default 10) per NEST_PUBLIC_REPORT_RATE_WINDOW_SECONDS (default 3600). The WSGI REMOTE_ADDR value is HMAC-fingerprinted; raw client addresses are not persisted. The application does not trust X-Forwarded-For. Configure the WSGI server and trusted reverse proxy so REMOTE_ADDR represents the actual client. Set a dedicated NEST_RATE_LIMIT_SECRET of at least 32 characters for stable fingerprints; NEST_API_TOKEN is used as a fallback.

Updates return an ETag containing the listing version. Send that value in If-Match on a subsequent PATCH to detect stale edits.
