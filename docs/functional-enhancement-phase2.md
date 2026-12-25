# Functional Enhancement Phase 2: Backup and Recovery Hardening

## Implemented

- Moved the JSON snapshot writer and restore implementation into a shared service used by both Admin and Extras. The two screens now share validation and restore behavior.
- Standardized PostgreSQL application backups on JSON snapshots. Previously a successful plain `pg_dump` could be saved with a `.json` extension, even though the restore paths could not read that SQL file.
- JSON restore now parses and validates the complete snapshot structure, table names, column names, and consistent row shapes before deleting or inserting any database rows. The replacement runs in one transaction.
- SQLite restores now check the database integrity and required application `user` table, copy to a temporary file, then atomically replace the live file. Both Admin and Extras use this path.
- Direct upload-and-restore now requires the server to receive `confirm_restore=RESTORE`. Uploading without the auto-restore option remains a save-only action.
- Admin restore now accepts only JSON or SQLite backup formats compatible with the configured database.

## Data and deployment impact

There is no schema change and no automatic restore or migration. Existing backup files remain in place. Existing PostgreSQL SQL dumps that were mislabeled `.json` will be rejected as invalid JSON; create a fresh backup before relying on the restore interface. PostgreSQL snapshots use the application JSON format and can be larger/slower than a native database dump.

## Verification

Phase 2 tests cover invalid JSON rejection before writes, SQLite integrity rejection, a valid SQLite replacement, and the upload restore confirmation requirement. Route-level Phase 0 and Phase 1 tests should also remain green.
