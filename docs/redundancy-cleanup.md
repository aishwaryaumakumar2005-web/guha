# Redundant Functionality Cleanup

## Consolidated

- Course archival now has one public endpoint: `/courses/archive/<id>`. The course list uses it, and the duplicate `/courses/delete/<id>` route was removed. Archival continues to preserve enrollments, exams, scores, and enquiry links.
- Backup management now has one operational interface in Extras. The unused Admin create/list/restore endpoints and dead Admin backup-list script were removed. The Admin overview still shows the latest backup timestamp.
- Manual notification actions now use one POST endpoint per action. The Admin form no longer dispatches a second copy of email, SMS, or WhatsApp batch logic through `admin_console`; notification POSTs use the shared Admin CSRF token.
- Google Sync configuration now uses `GoogleSyncConnection` as its source of truth. Legacy `SystemSetting` configuration is promoted into a connection on first use, then new saves update only the connection. The unused `enquiry_synced_ids` read was removed.

## Compatibility

Internal templates and tests now use the canonical archive route and Extras backup center. Direct clients using the removed `/courses/delete/<id>` or `/admin/backup*` URLs must switch to `/courses/archive/<id>` and the Extras backup endpoints.

No database schema or stored data changed. Legacy Google Sync settings are retained for compatibility and read only when a connection has not yet been created.

## Kept intentionally

- The two single-attendance endpoints have different authorization scopes: the general endpoint handles the signed-in tutor or an administrator, while the tutor-ID endpoint lets an administrator act on a selected tutor roster. Their shared roster checks remain centralized.
- Cron notification endpoints remain separate from manual notification actions because they authenticate scheduled jobs with `CRON_SECRET` and return machine-readable results.
