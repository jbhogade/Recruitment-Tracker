# Activity trail (audit history)

Date: 2026-12-15

## Problem

Logins and roles exist, but nobody can see who changed a candidate, a master
list value, a setting or a login. The HR team needs an answer after a wrong
phone number or a deleted document.

## Behaviour

- A new Admin-only page **Activity** (`/activity/`) lists the recorded changes,
  newest first, 50 per page. It shows when, who (username and role), what kind
  of change, a short summary and the candidate number (a link to that person).
- Search covers the summary, the target value and the username. A second control
  shows only one change type.
- The candidate details page shows its own latest 30 changes as **Change history**
  (the full list stays on the Admin page).
- Recorded: candidate add / edit / delete, quick status change, interview update,
  document add / delete, import, master list add / rename / merge / delete,
  settings save, login add / edit, SQL `.bak` backup, backup zip download.
- Each row keeps the old and the new value as JSON. The list shows a short text
  (`Department IT -> HR; Final Status Pending -> Selected`), not the raw JSON.
- The username and the role are copied into the row as text, so the history stays
  readable after a login is removed.
- Writing history never blocks the real save. A database problem is logged and
  the candidate / setting / login is saved as usual.
- The trail is on only when the portal uses SQL Server and login is enabled
  (`RT_DB_ENGINE=none` or `RT_AUTH=0` records nothing). Requires migration
  `0005_auditentry`.

## Implementation

- `tracker/models.py` -> `AuditEntry` (actor FK nullable, actor_name, actor_role,
  action, sr_no, target, summary, changes text, created_at; indexes on action +
  time and Sr. No. + time). `action_label` / `role_label` read the label maps.
- `tracker/audit.py` -> `record`, `diff`, `summarize`, `for_candidate`, `search`,
  `enabled`, `ACTION_LABELS`, `FIELD_LABELS`, `PER_PAGE`.
- `tracker/views.py` -> `activity` and `audit.record(...)` calls in the existing
  save views; candidate detail gets `history`.
- `tracker/urls.py`, `templates/partials/_sidebar.html` (Admin only),
  `templates/tracker/activity.html`, History panel in
  `templates/tracker/candidate_detail.html`.

## Tests

- `tests/db_checks.py` (auth): candidate add, quick status, master add, login add
  and settings save create rows; search and change-type filter narrow the page;
  Activity is Admin only; candidate detail shows its history; a database error
  while writing history still saves the candidate.
- `tests/run_checks.py` counts the extra database checks.

## Not included

- No automatic clean-up / retention limit for old entries.
- No restore or undo from history, no per-field diff page, no export of history.
- History is not shown on the Reports or Interviews pages.
