# Functional Enhancement Phase 4: Searchable Audit Trail

## Implemented

- Added a shared audit-event writer for privileged actions that are not ordinary ORM row changes. Admin console actions and database backup operations use the shared writer.
- Admin and Extras backup creation, backup deletion, backup upload, and successful restore operations now produce audit entries with the acting username and compact file/format details.
- Expanded the Admin Audit Log filters to include action, entity, username, free-text search across user/entity/ID/change details, and inclusive date range.
- CSV export uses the same filters as the on-screen log. Pagination preserves active filters and sorts by timestamp plus ID for stable ordering.
- Added labels and action choices based on the available audit data, including database backup and restore events.

## Data and schema impact

No schema change. New events use the existing `audit_log` table. Audit writes remain best-effort so a logging issue does not block a backup or restore operation. Restore events are recorded after a successful restore.

## Verification

Tests cover combined user/text/date filtering, filtered CSV export, backup event capture, existing Admin audit behavior, and the Phase 2 and Phase 3 regression suites.
