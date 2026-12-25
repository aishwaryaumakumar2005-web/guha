# Functional Enhancement Phase 5: Secure Notification Automation

## Implemented

- Scheduled email and WhatsApp notification endpoints no longer fall back to a built-in secret. They return `503` and skip all notification work when `CRON_SECRET` is unset or still a documented placeholder.
- Secret comparison uses constant-time comparison. Cron callers can send `X-Cron-Secret` or `Authorization: Bearer ...`; the existing `?key=` form remains available while deployments migrate.
- Successful scheduled runs return their completion timestamp and results, and write a `NOTIFY` audit event with the channel and counts.
- Manual all-notifications runs from the Admin Console and notification page also write an audit event.
- Updated deployment and workflow documentation to prefer request headers and require a real environment secret.

## Deployment note

Configure a unique `CRON_SECRET` in the deployment environment before the scheduled jobs run. Existing jobs using the query-string key continue to work, but headers keep the secret out of URL logs.

## Verification

Tests cover missing and placeholder secrets, header authentication, Bearer authentication, audit capture, and the Phase 3–4 regression suites.
