# Bulk Actions on the Candidates List

Date: 2026-12-18

## Problem

Changing the status of several candidates (for example all interviewed today, or all
selected) and removing test records one by one through the Actions menu is slow.

## Behaviour

- Every row on the Candidates list has a tick box (checkbox `sel` = Sr. No.); the heading
  has "select all rows on this page" (shown only when JavaScript works).
- A bulk bar above the table (shown for Admin / HR only) offers:
  - **Interview status** dropdown + "Set interview status" button.
  - **Final status** dropdown + "Set final status" button.
  - **Delete selected** button (Admin only).
- Ticked rows are kept in the web address (`?sel=1&sel=3`, repeatable), so a reload keeps
  the ticks. The form posts to `POST /candidates/bulk/` with `action`, the ticked `sel`
  values and `next` (the list page to come back to).
- Status change: every ticked candidate still existing gets the chosen status; rows that
  already have it are counted and reported as "already ..."; nothing else changes. Each
  changed row writes its own audit entry (`candidate_status`, suffix "(bulk)").
- Delete: Admin only. Without confirmation the POST shows a confirmation page listing the
  ticked candidates and their document counts; only the red button (POST with
  `confirmed=1` and the CSRF token) deletes the candidates and all their documents, one
  audit entry per candidate (`candidate_delete`, prefix "Bulk delete:"). The Sr. No.
  counter is never lowered.
- Validation: role checked (`Admin`/`HR` for status, `Admin` for delete); action must be
  known; status value checked by `clean_status_value`; an empty tick list or missing
  candidates give a clear message and change nothing. `next` must start with
  `/candidates/` (safe return URL); `sel` and `n` are removed from it before returning.
- Viewer (read-only) gets no bulk form, no tick boxes and 403 on the endpoint.

## Implementation

- `tracker/services.py` -> `selected_sr_nos`, `build_candidates_context` adds
  `selected_sr_nos`
- `tracker/views.py` -> `candidates_bulk`, `_bulk_return_url`
- `tracker/urls.py` -> `POST /candidates/bulk/` (`candidates_bulk`)
- `templates/tracker/candidates.html` -> tick column, bulk bar, wrapped form
- `templates/tracker/candidates_bulk_delete.html` -> delete confirmation page
- `static/css/candidates.css` -> `col-sel`, bulk bar styles
- `static/js/candidates.js` -> tick count, select all on page, empty-selection hint
- `tests/run_checks.py` (`check_list`), `tests/db_checks.py` (`check_auth`)
