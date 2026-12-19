# Design: Admin Report / Log Report (2026-12-19)

## Goal

A permanent record of every portal activity kept in the database (who did
what, when, from which IP address), visible only to Admin and downloadable
(CSV / XLSX / XLS), never cleared, changed or deleted from the portal.

## Behaviour

- `tracker/models.py` `PortalLog` (migration `0008_portal_log.py`): `created_at`,
  `actor` (FK nullable `SET_NULL`, survives a deleted login), `actor_name`,
  `actor_role`, `ip` (45), `action`, `category` (sign_in / candidates /
  documents / master_lists / settings / users / backup / security / other),
  optional `sr_no`, `target`, `summary`, `changes` (JSON text); four indexes
  (created_at; action + created_at; actor_name + created_at; category + created_at).
  `save()` refuses any change to an existing row, `delete()` raises.
- `tracker/log_report.py`: `enabled()` needs `AUTH_ENABLED` + `USE_SQL_STORAGE`;
  `record(request, action, summary, sr_no=..., target=..., changes=...,
  category=...)` adds a row and logs (never raises) on a database error;
  labels for actions and categories; `search(params, page)` and `export_rows`
  with the same filters (search q, category, action, date_from, date_to; wrong
  dates ignored); `EXPORT_HEADINGS` / `query_string`.
- `tracker/audit.py`: every Activity change is mirrored 1:1 into `PortalLog`
  with the IP address, so the Admin Report is a superset of Activity.
- Direct recordings: `login` / `logout` / `login_failed` / `login_locked`
  (`auth_views.py`), `admin_recovery` (`recovery.py`), `profile_save`
  (`views.py` Profile save), `access_denied` (`access.require_roles` and bulk
  delete), `log_report_download` (every export).
- `tracker/views.py`: `/admin-report/` (`log_report_page`) and
  `/admin-report/download/` (`log_report_export`), both `@require_roles("Admin")`,
  redirect to the Dashboard when login is disabled. The page: filter form,
  Download report menu (CSV / XLSX / XLS via `import_export.write_table`), table
  of rows (50 per page, newest first) with Sr. No. links to the candidate
  (except deleted candidates). No view, URL or button changes, clears or deletes
  rows. Sidebar item "Admin Report" inside the Admin-only menu block.
- Templates / styles: `templates/tracker/log_report.html`,
  `static/css/log_report.css` (reuses `candidates.css` / `base.css`).
- Tests: `tests/run_checks.py` `check_log_report` (offline fallback redirects,
  nothing recorded) and `tests/db_checks.py` `check_auth` (role denials, rows
  for login / logout / failed / locked / recovery / Activity mirror / refused
  action / Profile / download, filters, CSV / XLSX contents, immutability, a
  failing `PortalLog` table never blocks a save).
- Default unchanged: offline JSON fallback (`RT_DB_ENGINE=none`) records
  nothing and redirects away from the page.
