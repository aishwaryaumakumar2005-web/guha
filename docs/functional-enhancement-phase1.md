# Functional Enhancement Phase 1: Role and Permission Consistency

## Implemented

- Centralized business administrator role recognition in `operation_admin()`. It recognizes Admin, Operation, and the legacy Operator spelling consistently, including case and surrounding whitespace.
- Applied the shared policy to student/course creation, fee-entry permission checks, invoice access, lifecycle administrative controls, and finance summary visibility.
- Kept the existing boundary in `admin_required`: Admin can access privileged administration features; Operation/Operator can access delegated business domains but remain blocked from Admin, Extras, and Google Sync.
- Added regression coverage for a legacy Operator creating a student and remaining blocked from the Admin Console.

## Permission behavior

| Role | Business workflows | Admin Console, Extras, Google Sync | Staff-scoped records |
| --- | --- | --- | --- |
| Admin | Full access | Allowed | Full business visibility |
| Operation / Operator | Delegated business administration | Blocked | Full business visibility |
| Staff | Tutor and assigned-work workflows | Blocked | Limited to assigned courses/students |

This phase changes authorization decisions only. It does not alter the database schema or persisted records. Existing stored `Operator` users are supported without a data migration.

## Follow-up

Some routes still contain their own role checks. Continue converting those checks to the shared policy, then expand role-by-route tests for reports, attendance, exams, tasks, finance exports, and lifecycle actions. Review whether each business action should be allowed to Operation/Operator before extending the shared policy to additional routes.
