# UI modernization baseline

## Purpose

Record the current interface before visual changes begin. Keep this baseline for comparison during Phases 1–7. No database or application data changes are part of this phase.

## Current UI stack

- Flask and Jinja templates render the application pages.
- Bootstrap 5, Bootstrap Icons, Chart.js, HTMX and Tom Select are loaded from CDNs in `app/templates/base.html`.
- Shared application layout and navigation live in `app/templates/base.html`.
- Main styling is in `app/static/css/styles.css` (about 2,966 lines) and `app/static/css/bento-v90.css`.
- Shared browser behavior is in `app/static/js/app.js`.
- The project has 49 HTML templates, including shared partials and authentication/error pages.
- Light/dark mode and a PWA manifest/service worker already exist.

## Screen inventory

| Area | Screens to baseline | Main things to inspect |
| --- | --- | --- |
| Home | Dashboard | Page hierarchy, metric cards, chart, quick actions, role differences |
| Academic | Students, student profile, student lifecycle, courses, course detail, tutors, tutor profile, attendance, exams and MCQ flows, leaves | Search/filter placement, tables, record details, forms, status indicators, mobile handling |
| Enquiries | Enquiry list, enquiry kanban, enquiry card/edit modal | Pipeline clarity, follow-up actions, filters, card density, modal usability |
| Finance | Fees, expenses, expense categories, accounts, payroll, funding, salary calculator | Financial totals, table readability, action placement, date filters, confirmation states |
| Operations | Tasks, task response, Google sync | Assignment/status clarity, forms, sync feedback, responsive layout |
| Reporting | Reports | Filters, charts, summaries, exports and chart readability |
| Administration | Admin console, audit log, database import, extras | Navigation within admin, destructive actions, configuration forms, audit readability |
| Authentication | Login, register, forgot password, change password | Form clarity, error feedback, responsive spacing |
| Errors | 403, 404, 500 | Clear explanation and recovery/navigation action |

## Capture checklist

Capture the same screens at these viewport sizes, using the same signed-in role and representative data where possible:

- Desktop: 1440 × 900
- Tablet: 768 × 1024
- Mobile: 390 × 844

Prioritize these screens first: Dashboard, Students, Enquiries, Attendance, Fees, Reports and Admin. For each, capture the initial view and one important interaction state (for example, open filter, open modal, validation error, or empty result). Capture light and dark theme for the shared shell and at least one data-heavy page.

## Baseline review notes

- `base.html` is the shared layout and includes the global sidebar, mobile top bar, global search, theme controls and navigation.
- The UI already has responsive navigation, dark mode, table search/density behavior, loading feedback and several accessibility affordances. Preserve these while modernizing.
- The dashboard contains page-specific inline styles; note these before consolidating styles in Phase 1.
- The stylesheet and template collection are sizable, so changes should be applied by shared pattern and then reviewed across representative screens.
- Multiple templates use inline styles and page-specific scripts. Phase 1 should establish the shared rules first; migration can then happen screen by screen.
- The shared stylesheet includes extensive dark-mode overrides and the second stylesheet is loaded afterward. Review cascade ownership before removing or consolidating either file.
- HTMX is enabled on the body for boosted navigation. Preserve the shared layout and HTMX lifecycle behavior when changing the shell.

## Live visual review

The Render deployment was reviewed read-only at `https://guha.onrender.com/`. It initially returned HTTP 429, then loaded successfully. The logged-out landing path redirected to the login page. After the user completed sign-in, the following primary screens were visually reviewed. No forms were submitted and no records were changed. Screenshots were viewed in-session but were not saved as image files.

| Screen | Desktop review | Mobile review | Baseline observations |
| --- | --- | --- | --- |
| Login | Reviewed | — | Dark branded background, centered sign-in card, inline login feedback. |
| Dashboard | Reviewed at 1440 × 900 | Reviewed at 390 × 844 | Desktop sidebar and mobile top/bottom navigation; greeting and attendance notice; several KPI chips, quick actions, charts and task panels. Dense content and action buttons compete for space on mobile. |
| Students | Reviewed at 1440 × 900 | Reviewed at 390 × 844 | Title and primary enrollment action, multi-control filter row, import panel, summary metrics and a dense ledger table. At mobile width the title wraps beside a large enrollment button, filters stack into a tall block and the table becomes hard to scan. Tablet layout was also reviewed at 768 × 1024. |
| Enquiries | Reviewed at 1440 × 900 | Reviewed at 390 × 844 | Search/filter panel, prominent colored pipeline metric cards and a dense lead ledger. On mobile the title and two primary actions compete for the same row; filters stack cleanly and metric cards become a two-column grid. |
| Attendance | Reviewed at 1440 × 900 | Reviewed at 390 × 844 | Date and tutor filters, scanner action, AI analysis panel and a wide manual attendance grid. On mobile the controls stack and remain visible; the manual grid continues below the fold. |
| Fees | Reviewed at 1440 × 900 | Reviewed at 390 × 844 | Record-payment action, entity selector, export control and a wide billing matrix with many numeric columns. At mobile width the title and description become very narrow, and the entity/payment controls extend beyond the visible content area. |
| Reports | Reviewed at 1440 × 900 | Reviewed at 390 × 844 | Period filters, multiple report tabs, export actions, KPI cards and company breakdown panels. On mobile the filter panel stacks, quick-date options wrap across rows, and report tabs wrap to multiple lines. |
| Admin | Reviewed at 1440 × 900 | — | Tabbed administration with dense configuration panels and side-by-side sections. Keep sensitive configuration values out of baseline notes and screenshots. |

Remaining responsive follow-up: review Admin and the other secondary modules at tablet and mobile widths. Use sanitized/test data for any screenshots stored as project artifacts.
