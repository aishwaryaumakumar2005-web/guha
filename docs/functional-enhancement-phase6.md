# Functional Enhancement Phase 6: Google Sheets Sync Reliability

## Implemented

- When a previously imported Google Forms response changes, sync now updates the enquiry linked to that source row instead of creating a duplicate and repointing the ledger.
- Converted and archived enquiries are protected from later sheet edits. The source hash is acknowledged and the row is reported as skipped, while conversion status and student linkage remain intact.
- Updated sheet notes are appended as a Google Form update note, preserving existing advisor notes instead of replacing them.
- Added regression coverage for changed response updates, stable source-to-enquiry linkage, and protection of converted leads.

## Data and schema impact

No schema change. Existing GoogleSyncRow records and enquiries are reused. No external Google credentials or live sheets are contacted by tests; the Sheets client is stubbed.

## Operational note

Stable row identity depends on the Google Form response providing a `Timestamp` or `Response ID`. If neither field exists, the importer falls back to the row number, which can change when a sheet is reordered.
