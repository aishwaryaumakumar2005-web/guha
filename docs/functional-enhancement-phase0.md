# Functional Enhancement Phase 0: Reliability Baseline

## Scope

Phase 0 reviews the existing role boundaries, backup and restore paths, and core enquiry, enrolment, fee, and attendance workflows. It adds regression coverage for a restore safety fix. It does not change the database schema or persisted application data.

## Findings

### Roles and access

- Admin has access to administration and operational features.
- Operation and Operator roles can use the delegated business workflows, while administration, Extras, and Google Sync are restricted by the shared `admin_required` helper.
- Staff access is narrower and includes scoped student, course, attendance, and assigned-work paths.
- Some routes make their own role checks instead of using one shared policy. Role names are not fully consistent across those checks (for example, `Operator` is handled by shared helpers but omitted by some individual checks). This creates a risk of inconsistent access and should be consolidated in a later permissions phase.
- There is no full student or guardian self-service portal in the current role model.

### Backup, restore, and audit

- The application has overlapping backup interfaces in Admin and Extras, increasing maintenance and recovery complexity.
- Admin restore already uses POST and server-side typed confirmation. Extras restore previously accepted GET and trusted confirmation enforced only in the browser.
- Extras restore now accepts POST only and requires `confirm_restore=RESTORE` on the server. It also rejects non-file paths. The restore dialog submits that confirmation.
- Audit logging exists across routes and models, but coverage and presentation are distributed. A single searchable audit trail and a documented recovery drill remain useful follow-up work.
- Restore remains a high-impact operation. The current change closes the missing confirmation and GET-trigger issue; it does not add a staged preview or automated post-restore integrity verification.

### Core workflows

- Enquiries validate required input and check duplicate phone or email values. Conversion to a student is represented in the workflow documentation. Archive behavior is used to retain history.
- Students are archived on removal and duplicate contact checks are available. Historical records are intended to remain available for audit and reporting.
- Fee entries validate student association and amounts. Voiding records the actor and reason, preserving transaction history.
- Attendance is roster-scoped for tutor accounts; a tutor without matching roster entries receives no student list. Role and date handling are implemented in the attendance routes.
- These workflows have existing tests, but several legacy expectations conflict with current archive/void behavior and should be brought into alignment as part of the relevant workflow phase.

## Regression coverage added

`tests/test_phase0_reliability.py` checks that Extras restore rejects GET, refuses POST without server confirmation, and accepts a confirmed POST. The tests use a temporary backup file and a stub restore function, so they do not alter the configured database.

## Recommended follow-up order

1. Consolidate role checks into a documented permission matrix and test each role against each sensitive route.
2. Select one backup and restore service, document retention and recovery steps, and add integrity checks after restore.
3. Align stale workflow tests with archive and void semantics, then add end-to-end checks for enquiry-to-enrolment, fee lifecycle, and tutor attendance scope.
4. Add a unified audit view for sensitive actions and restore events.
