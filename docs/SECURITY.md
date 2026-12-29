# Security controls and deployment expectations

## Implemented controls

- Operator write and moderation routes use a bearer token read from NEST_API_TOKEN.
- Token comparison uses Python's constant-time hmac.compare_digest.
- Unconfigured authentication disables writes rather than leaving them open.
- Input is UTF-8 JSON with a configurable body-size limit; unknown listing fields are rejected.
- SQL uses bound parameters. Foreign-key constraints and database checks protect stored state.
- Public listing reads expose verified listings only.
- Error responses avoid stack traces and include request IDs; unexpected exceptions are logged server-side.
- Public correction-report submissions use an atomic SQLite fixed-window rate limiter. Client addresses are HMAC-fingerprinted and raw addresses are not stored.
- The audit-history endpoint is operator-only and uses parameterized filters, bounded pagination, and indexed query paths.
- Rate-limit identity uses WSGI REMOTE_ADDR only; the application never trusts unvalidated X-Forwarded-For values.
- API and rate-limit secrets are excluded from the Settings dataclass representation.
- Responses include X-Content-Type-Options: nosniff and Cache-Control: no-store.
- The container runs as a non-root user and persists data in a named volume.

## Required before internet-facing production

1. Terminate TLS at a maintained reverse proxy or managed ingress.
2. Generate and rotate a high-entropy API token through a secret manager.
3. Restrict operator access at the network layer; the shared bearer token is not per-user identity.
4. Configure backups, retention, off-host copies, and restore drills.
5. Monitor application logs, process health, storage capacity, and 5xx rates.
6. Add per-user identity, RBAC, cross-host rate limiting, abuse detection, and audit retention policies before broad public exposure.
7. Review privacy obligations before collecting contact details or reporter identifiers.

For multi-worker deployments sharing one SQLite database, configure the same dedicated NEST_RATE_LIMIT_SECRET on every worker. The API token is the fallback key. For multiple application hosts, replace or front this SQLite limiter with a shared distributed limiter.

Do not put secrets in source control, image layers, logs, query strings, or issue reports.
