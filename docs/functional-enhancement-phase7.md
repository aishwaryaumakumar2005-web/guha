# Functional Enhancement Phase 7: Deployment Readiness

## Implemented

- Added a public liveness probe at `GET /health/live`. It confirms the application process responds without requiring a database connection.
- Added a readiness probe at `GET /health/ready`. It checks database connectivity and returns `503` with a generic unavailable status if the database cannot be reached.
- Health responses use `Cache-Control: no-store` and expose no credentials, database URL, or exception text.
- Documented how to configure the probes in the deployment guide.

## Data and schema impact

No database schema or stored data changes. The readiness check runs a read-only `SELECT 1`.

## Verification

Tests verify process-only liveness, ready and unavailable database states, and that readiness failures do not expose internal database errors.
