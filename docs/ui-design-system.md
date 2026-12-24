# UI design system

Phase 1 introduces a shared CSS foundation for the existing Flask/Jinja UI. It is a compatibility layer: existing template classes and legacy CSS variables continue to work while later phases adopt the `--ui-*` tokens.

## Token groups

- `--ui-color-*`: brand, surface, text, border and status colors.
- `--ui-space-*`: the spacing scale from 4px through 40px.
- `--ui-radius-*`: shared control, card, panel and pill radii.
- `--ui-shadow-*`: restrained card and focus shadows.
- `--ui-font-*` and `--ui-motion-*`: shared type and interaction timing.

## Usage

Use the shared token in new or edited UI rules instead of adding another one-off literal. Existing page-specific styling remains in place for now; migrate it as each page is modernized in later phases. Keep legacy `--bg-*`, `--accent-*`, `--text-*` and `--font-*` variables until the template migration is complete.

## Phase 1 scope

The foundation applies shared typography, control radii, focus treatment and calmer card motion/shadows. It does not change routes, forms, JavaScript behavior, permissions or database code.

## Phase 2 shell classes

- `app-shell-topbar`, `app-global-search` and `app-user-chip` define the desktop utility bar.
- `app-brand` and `mobile-brand` define the desktop and mobile brand treatments.
- `app-breadcrumbs` keeps page context visible on narrow screens.
- `app-page-heading`, `app-page-title`, `app-page-description` and `app-page-actions` standardize the heading row on the dashboard, students, fees and reports screens.
- Sidebar accordion controls expose expanded state and keyboard activation; mobile menu and search buttons expose their state to assistive technology.

## Phase 3 workflow pages

The dashboard and high-use student, enquiry, attendance, fee and expense pages now share the app page heading pattern where needed. Student, enquiry, fee and expense filters use `workflow-filter-panel` for consistent surfaces, labels and control sizing. Attendance filter controls wrap on narrow screens. Existing route targets, query names, forms, modal triggers, table content and empty-state behavior are preserved.

## Phase 4 reporting and analytics

Reports use the shared filter panel styling for period and company controls. The report category tabs remain single-line and horizontally scrollable on small screens, keeping every report reachable without compressing tab labels. Existing report parameters, export URLs, chart data and role-specific content are unchanged.

## Phase 5 secondary workflows and administration

Courses, tutors, tasks, exams, the admin console, audit log and Google sync now use the shared responsive page heading. Course, task, exam and audit filters use the shared filter panel. Admin tabs scroll horizontally on narrow screens so all sections remain reachable. Existing role checks, route targets, form fields, task actions, exam scoring and admin controls are unchanged.

## Phase 6 authentication and recovery

Authentication screens retain their existing CSRF fields, endpoints, validation attributes and password visibility behavior. Shared styles improve input sizing and visible keyboard focus. The 403, 404 and 500 pages use a centered recovery panel while preserving their existing dashboard return link.

## Phase 7 final polish

The final shared pass strengthens keyboard focus visibility, improves touch scrolling for wide tables, and honors reduced-motion preferences across animated components. The modernization phases remain presentation-layer changes; application routes, database schema and stored records are outside this UI work.

## Table display improvements

The main student, enquiry, tutor and expense ledgers use a responsive card layout on phones. Wide fee matrices keep horizontal scrolling and indicate when more columns are available. Sticky headers and edge columns support horizontal scanning, and explicit numeric columns align amounts and counts. Shared table behavior applies clearer keyboard-accessible sort indicators and removable active-filter chips to marked filter forms.

## Modern table appearance

Core enquiry, tutor, expense and fee tables use a unified search, row-count, density and export toolbar, including when a list fits on one page. Primary row actions stay visible while secondary actions remain available in a menu. Long expense descriptions truncate with the full text available through the title attribute.

## Laptop table fit

On laptop-sized viewports, shared tables with up to eight columns fit the available content width. The fee billing and balance matrices keep their full values available in expandable row details while secondary columns collapse. Wider tables retain their scrollable layout where a fixed grid would make values hard to read.
## Shared visual refinements

The shared visual refinement layer reduces strong card glow and movement, aligns heading, form and modal spacing, and keeps component contrast coherent in both saved theme states. Responsive adjustments preserve larger touch targets on mobile.
