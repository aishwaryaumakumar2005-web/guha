# Functional Enhancement Phase 3: Core Workflow Reliability

## Implemented

- Tutor student authorization now uses one shared active-roster calculation across direct, single-mark, bulk-mark, and QR attendance paths. It requires an active student, an active course assignment, and an enrollment that is not dropped or completed.
- Archived enquiries can no longer be converted into student records. The convert endpoint returns a conflict response and leaves both the enquiry and student data unchanged.
- Updated the enquiry regression expectation to match the application’s archive behavior: the lead is retained as Archived, and its lifecycle is audited as an update rather than a hard delete.
- Added end-to-end checks for enquiry conversion into an enrolled student with an enrollment date and agreed-fee snapshot, archived-lead conversion rejection, and inactive-student attendance rejection across single and bulk tutor actions.

Existing fee workflows already prevent editing or re-voiding voided transactions and preserve the original record with actor and reason. Phase 3 keeps that behavior and runs its existing fee regression coverage alongside the workflow tests.

## Data and schema impact

No schema or stored data changes. The attendance rule only prevents new tutor marks outside the active roster; existing attendance remains untouched. The enquiry change prevents new conversions from archived leads.
