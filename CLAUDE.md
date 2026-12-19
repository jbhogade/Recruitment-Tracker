# CLAUDE.md - Recruitment Tracker

Project guide for Claude (and any developer). Read this first.
**Keep this file up to date after EVERY update** (see "Rules for working on this project" at the bottom).

**Last updated:** 2026-12-19 (after: SQL Server backup reliability fix - full pyodbc result draining, msdb confirmation, service-account hints, fallback to the instance default backup folder when the project folder refuses writes)

---

## 1. What this project is

A **local web portal for the company HR team** to record and track recruitment: candidates, interviews, statuses and expected CTC. It replaces the Excel sheet the HR team uses today.

- Owner / developer: Jai (IT administration / development).
- Users: HR team, opening the portal in a browser on the office network.
- Base folder: `D:\Recruitment_Tracker_v1-0` (may change later; nothing in the code depends on the folder path).
- Language of the UI: English. Dates are day-first (India). Money is Expected CTC in **lakh per annum (LPA)**.

## 2. Stack

| Part | Choice |
|---|---|
| Language | Python 3.12 (3.10 or newer works) |
| Framework | Django 5.2 LTS (`Django>=5.2,<6.0`) |
| Database | **SQL Server** `RecruitmentTracker-v1-0` via `mssql-django` 1.8 + `pyodbc` 5.3 + ODBC Driver 18 (Windows authentication by default, SQL login if `RT_DB_USER` is set). JSON files (`data/candidates.json` / `options.json`) remain only as the offline fallback (`RT_DB_ENGINE=none`) used by the self-check |
| Login | Django auth + sessions, roles in `tracker.models.UserProfile` (stored Admin / HR / Viewer; shown as Admin / Operator (HR) / Viewer Only / Auditor). Enabled automatically with a database; `RT_AUTH=0` only for the offline self-check |
| Files | `openpyxl` (.xlsx read/write), `xlrd` (.xls read), `xlwt` (.xls write), `csv` (standard library) |
| Front end | Plain HTML templates + hand-written CSS + small vanilla JavaScript. **No CDN, no external fonts, no chart or UI libraries** (fast, works offline) |
| Platform | Windows PCs; started with `run_server.bat` or `python manage.py runserver 0.0.0.0:<port>` (user tests with port 8012) |

## 3. Status: is it complete?

**All planned steps are built.** Steps 1-8 are confirmed by the user. Step 9 (SQL Server + login / roles) is code complete and self-checked with SQLite; it must be run once against the office SQL Server to confirm the real connection. Pages are built one at a time; the next page starts only after the user confirms the previous one.

| Step | Page / feature | Status |
|---|---|---|
| 1 | Dashboard | Confirmed by user |
| 2 | Candidates list (16 Excel columns + Referred By, search, 9 filters, sorting, paging) | Confirmed by user |
| 3 | Add candidate form, Import, Export, Template (CSV / XLSX / XLS), (+) button for dropdown choices, Referred By (Employee) for Employee Referral, **candidate documents** (PDF / images / Word) with a Candidate details page | Accepted by user (moved on to the next step) |
| 4 | Edit candidate (all fields) and delete candidate (with its documents), conflict protection. Also the Actions menu + quick status change and the full-width layout for all pages | Accepted by user (asked to move to the next master) |
| 5 | Interviews: Agenda + Calendar, filters, quick Update of one interview | Accepted by user (moved on to step 4) |
| 6 | Master Lists: Departments, Positions, Education, Reference / Source, Interviewers, Referring employees (add, rename, merge, delete unused, search, sort, unused-only view) | Complete (user asked to continue to the next step) |
| 7 | Reports: period + filters, key numbers, hiring funnel, bar chart, table grouped by department / office / position / source / interviewer / referring employee / month with sortable columns, export CSV / XLSX / XLS, print | Complete (user asked to continue to the next step) |
| 8 | Settings: portal name, team name, default theme, rows per page; data overview + full backup download; system facts | **Complete (user confirmed 2026-12-09)** |
| 9 | SQL Server storage, login / Admin-HR-Viewer roles, setup file, DB/auth self-check, Admin recovery with forced password change | **Code complete 2026-12-09 (needs one run on the office SQL Server)** |
| 10 | Users: Admin-only list / add / edit logins (`/users/`); UI labels Admin, Operator (HR), Viewer Only / Auditor | **Code complete 2026-12-13** |
| 11 | Full Name on Users; own Profile (`/profile/`) for name + password; top bar shows Full Name | **Code complete 2026-12-13** |
| 12 | Settings: Admin-only button to create a compressed SQL Server `.bak` in `SQL-DB-Backup/` at the project root (own panel under Saved data and backup) | **Code complete 2026-12-14; panel moved 2026-12-19** |
| 13 | Login hardening: 5 wrong passwords per username + IP lock that pair for 15 minutes; 8-hour session ends at browser close (`RT_SESSION_HOURS`) | **Code complete 2026-12-15** |
| 14 | Rotating `logs/portal.log` in the data folder (errors and sign-in warnings) | **Code complete 2026-12-15** |
| 15 | Activity trail: Admin page + candidate History, records candidate / document / master / settings / user / backup changes with old / new values | **Code complete 2026-12-15** |
| 16 | Office / Location field: optional dropdown after Department, on forms, list, Import / Export / Template, Reports and Master Lists | **Code complete 2026-12-15** |
| 17 | Database indexes on Candidate list / filter columns and AuditEntry time; snapshot v2 + atomic `restore_snapshot()`; restore tool confirmation and JSON document-list cleanup | **Code complete 2026-12-18** |
| 18 | SQL Server `.bak` retention: newest `SQL_BACKUP_KEEP` (default 14) kept, older portal backups removed after a successful backup | **Code complete 2026-12-18** |
| 19 | Bulk actions on the Candidates list: tick rows, bulk Interview / Final status (Admin / HR), bulk delete with confirmation (Admin only) | **Code complete 2026-12-18** |
| 20 | Reports: comparison panel with the previous period (same length of time before, same filters) | **Code complete 2026-12-18** |
| 21 | Optional virus scan hook for uploaded documents (`RT_AV_SCAN_CMD`, `RT_AV_SCAN_TIMEOUT`, `RT_AV_FAIL_OPEN`) | **Code complete 2026-12-18** |
| 22 | Admin Report / Log Report: permanent `PortalLog` table (sign-ins, refusals, every Activity change + IP address), Admin-only read-only page `/admin-report/`, CSV / XLSX / XLS download, model refuses change / delete | **Code complete 2026-12-19** |

Sidebar menu: Dashboard, Candidates, Interviews, Master Lists (URL /departments/), Reports, Activity (Admin only), Admin Report (Admin only), Users (Admin only) and Settings are all live.

**Known limits / not done yet**
- - **Documents hold personal data** (CVs, certificates) and the portal now needs a login. Still tell the user to keep the PC / port on the office network, use a Viewer account where people may only look, and not share the Admin login. Documents are plain files in `data/documents/` (not encrypted).
- **The real SQL Server connection is not tested yet** (no SQL Server / ODBC Driver 18 in the build environment). The ORM code is exercised through SQLite in `tests/db_checks.py`; run `database\Setup-RecruitmentTracker-v1-0.bat` once on the office PC and confirm sign-in, add, edit and a document upload.
- Delete is permanent (no recycle bin / undo); the confirmation page says so and the user must back up the database. Deleting a candidate also deletes all of the candidate's documents (`documents.delete_all_for_candidate`).
- Import / Export do not carry documents.
- TIFF images can be stored and downloaded but browsers cannot display them (no View button). HEIC (iPhone photos) is not allowed.
- The Interviews page "Update" changes only 4 fields (interview date / status / interviewer / final status); the Edit page changes everything. The candidate page shows its recent change history (Admin Activity page has the full list).
- **Documents are optionally virus-scanned** when `RT_AV_SCAN_CMD` is set (see README 'Optional virus scanning'); default off. `RT_AV_SCAN_TIMEOUT` (30 s) and `RT_AV_FAIL_OPEN=1`.
- **No interview time field** (the HR Excel sheet has only a date), so the schedule is per day, not per hour. One interview per candidate record: a re-interview is a new record (the duplicate rule allows the same person on a different date). Adding a time field would be a new field: ask first. Until it exists, demo "Employee Referral" candidates saved before the Referred By field existed show "-" as the employee; `python tools/reset_demo_data.py` recreates demo data with employee names (and deletes test data).
- **Change history is kept** in the `AuditEntry` table (see Activity trail below); it is not shown on every page and has no automatic clean-up yet. The **Admin Report** (`PortalLog` table) keeps every portal activity permanently (download only, no clear / delete).
- **Admin recovery** runs when the sign-in page is opened after every active Admin was deleted. It creates one Admin with a random temporary password in `data/admin_recovery.txt` (never a fixed password in the code) and forces a new password at the first sign-in. An Admin whose password is only forgotten is not recreated: run `python manage.py ensure_admin --force`.
- The portal is a single Django process on one PC (fine for the HR team). SQL Server can be on the same PC or in the office network.
- Only the Windows development setup was considered; the code was tested on Linux with Django's test client and a headless browser, not yet reported back from the user's PC for steps after 2. Step 9 still needs the real SQL Server test.
- Office / location (Solapur, Pune, Mumbai HO, Virar) is now the optional **Office / Location** field (Step 16). Not built: an office count / bar on the Dashboard and an office filter on Interviews.

## 4. Decisions made (and why)

**Virus scan (optional)**
- `tracker/antivirus.py` runs `RT_AV_SCAN_CMD <file>` on every uploaded candidate document before it is attached (on a temporary copy in `data/tmp/` that keeps the cleaned original file name / extension for the scanner; removed after the scan or refusal). Exit 0 = clean, exit 1 (or a detection word in the output, ignoring "no viruses found") = infected (refused and deleted), any other exit code / missing tool / timeout = error (refused unless `RT_AV_FAIL_OPEN=1`; fail-open still refuses infected files). `RT_AV_SCAN_TIMEOUT` default 30 s clamped 5-120. Default off (no `RT_AV_SCAN_CMD`). The Settings page System facts show whether the scanner is on, its command and timeout; infected / error refusals go to the activity trail (`document_infected` / `document_scan_error`, no file content) and the portal log (infected). Tests use `tests/fake_av.sh` in `check_documents` and `check_auth`.

**Scope and process**
- Build **page by page**; confirm each page before the next (avoids duplicates and rework). After confirmation, link the page in the sidebar and update Dashboard links.
- **Step 1-8 were built with JSON files first** (fast, page-by-page). Step 9 added SQL Server; the JSON store remains as the offline fallback (`RT_DB_ENGINE=none`), so the self-check needs no SQL Server.
- Start from the HR team's current **Excel fields**: Sr. No., Candidate Name, Education, Department, Position, Fresher / Experienced, Contact No., Date of Interview, Interview Status, Interviewer Name, Reference/Source, Month & Year, Remark, Final Status, Expected CTC. New fields only after discussion.
- **Added field (user request): `referred_by` = "Referred By (Employee)"**, placed right after Reference / Source in the table, Export, Template and Import.
- **Added field (user request): `office` = "Office / Location"**, placed right after Department in the table, form, Export, Template and Import. Optional (blank allowed for old records). Shared dropdown (four starting offices: Solapur, Pune, Mumbai HO, Virar) with the same (+) button as the other lists; changes in `candidate_rules.DEFAULT_OPTIONS`, the JSON options file or Master Lists > Offices.

**Design**
- Dark / grey look to reduce load and eye strain, with good visuals. **5 themes:** Dark (default), Grey, Lite (light), Blue, Emerald. Chosen theme is remembered in the browser (`localStorage`). Colours live only in `static/css/themes.css`.
- Speed first: system font stack, no CDN, charts are plain CSS.
- Sidebar navigation, pipeline bar as the Dashboard's main element, status colours consistent everywhere (chips use the status colour variables).

**Data and rules** (all in `tracker/candidate_rules.py`; the Add form and Import use the same function `clean_candidate`)
- Interview Status: `Scheduled, Rescheduled, Completed, No Show` (blank = Scheduled).
- Final Status: `Pending, On Hold, Selected, Joined, Rejected` (blank = Pending).
- Fresher / Experienced: `Fresher, Experienced`.
- Contact: 10-digit Indian mobile starting 6-9, stored as `98765 43210`; `+91`, spaces, dashes accepted.
- Dates read **day-first** (25-Oct-2026, 25/10/2026, also 2026-10-25). Expected CTC: number in LPA (`3.5`, `3.5 LPA`, `2,5` accepted).
- Blank Interviewer = "Not assigned", blank Source = "Not specified".
- **Referral rule:** when Source = `Employee Referral` (any spelling of it is stored as exactly that), `referred_by` is **required** (dropdown with (+) on the Add form, shown only for that source; required column value in Import). For any other source it is cleared / ignored. Chosen so HR always knows which employee referred the candidate; the "required" part is easy to relax in `clean_candidate()` if HR wants it optional.
- **Duplicate rule:** same contact number + same interview date = duplicate (blocked on Add, skipped on Import). Same person on a different date is allowed (re-interview).
- **Office / Location:** optional, any value from the shared office list (no required rule); blank stays blank for old records. Four starting offices (Solapur, Pune, Mumbai HO, Virar) come from `DEFAULT_OPTIONS` / migration `0006` / Master Lists > Offices.
- Sr. No. is automatic (highest + 1). Month & Year is calculated from the interview date. Both are ignored in import files.

**Import / Export / Template**
- Every one of these supports **CSV, .xlsx and .xls** (user requirement). File type is detected from the file's first bytes, not only the extension.
- Import is **two steps**: check + preview (nothing saved), then confirm. Problem rows are listed with row number and reason; valid rows can still be imported. Checked rows wait in `data/import_staging/` (deleted after 24 h).
- Export contains **all rows matching the current search / filters / sorting** (not only the visible page).
- Template: headings only; Excel versions add an "Instructions" sheet; .xlsx also has drop-downs.
- Cells starting with `= + - @` are exported with a leading apostrophe (prevents Excel formula injection); Import removes it.
- Limits: 5 MB, 2000 rows per import (`config/settings.py`).

**Dropdown (+) button** (user requirement)
- Education, Department, Office / Location, Position, Reference / Source, Interviewer and Referred by (employee) are dropdowns with a (+) button that adds a missing value on the spot (saved, selected, no page change). Duplicates in another spelling (BCA / B.C.A.) reuse the existing value.
- Fresher/Experienced, Interview Status and Final Status are deliberately **fixed** (Dashboard colours and counts depend on them). Adding a status needs Dashboard work too.

**Candidate documents** (user requirement: multiple documents per candidate; only PDF, images, MS Word)
- Types: CV / Resume, 10th, 12th, Graduation, Post-Graduation, Other (list in `tracker/documents.py` -> `DOCUMENT_TYPES`). Several documents of the same type are allowed.
- Allowed: `.pdf .jpg .jpeg .png .gif .bmp .webp .tif .tiff .doc .docx`. The **content** is checked (magic bytes; `.docx` must contain `word/document.xml` and no macros; `.doc` must be a real Word file or RTF), not just the extension. SVG, `.docm`, executables and everything else are refused.
- Limits: 10 MB per file, 10 files per upload, 30 per candidate (`config/settings.py`).
- Storage: `data/documents/<6-digit Sr. No.>/<random id>.<ext>` + list in `data/documents.json`; document ids are random hex and a document is only served through its own candidate's URL (wrong candidate / bad id = 404). PDFs and images open in the browser (`inline`), Word and TIFF are downloads; `X-Content-Type-Options: nosniff`.
- Where: optional "Documents" section on the Add form (rows named `doc_type_<n>`, `doc_title_<n>`, `doc_file_<n>`; candidate data is saved first, so a rejected file never loses typed data), and the **Candidate details** page (`/candidates/<Sr. No.>/`) to view, download, delete and add more. Candidate names in the list link to it; the list has a Documents column (count).
- Messages after redirects (saved / refused files) are one-time notices kept in `data/notices/` (token in the address), not text typed in the address.
- Delete asks for confirmation in the browser and needs POST + CSRF token.

**Edit and delete candidate** (step 4)
- **Edit** (`/candidates/<Sr. No.>/edit/`): the Add form, pre-filled, same rules (`clean_candidate`) and the same (+) dropdowns. Sr. No. never changes; Month & Year is recalculated. Documents are NOT on this page (managed on the details page). Buttons: details page -> "Edit candidate"; list -> **Actions** button at the end of every row (see below).
- Duplicate rule on edit ignores the candidate itself (same contact + date as ANOTHER candidate is refused; same contact on a different date is allowed).
- Old records that miss a required value (for example Employee Referral without `referred_by`) can be fixed here: the form asks for the missing value.
- **Edit conflict protection:** the form carries a hidden `version` (fingerprint of the saved record, `data_store.record_version`). If someone else changed the record (for example an interview update) after the form was opened, the save is refused with an explanation and the typed values stay on screen. Nothing is silently overwritten.
- **Delete** (`/candidates/<Sr. No.>/delete/`): GET shows a confirmation page (all details + the documents that will go); only a POST with the CSRF token deletes. It removes the candidate and every document (files, folder, list entries). Hard delete, no undo.
- **Sr. No. is never reused:** `data/candidates.json` keeps `next_sr_no` (only grows; older files without it are handled), so a deleted number cannot point to a new person or to old document folders.
- Messages after Edit / Delete use one-time notices (`notices.py`). Edit uses `data_store.update_candidate`; Delete uses `data_store.delete_candidate`.
- Not built (not asked): an in-portal restore button (restore stays a tool); change history was added in Step 15; bulk actions were added in Step 19 (see below).

**Page width (all pages)** (user request: only the Candidates page looked good)
- **Every page uses the full width of the screen** with the same 24 px side space on the title bar and the content (`.content` / `.topbar` in `base.css`). There is no 1280 px cap and no page-specific "wide" switch any more (the earlier cap left a blank strip on the right of every page except Candidates on screens wider than about 1580 px).
- Multi-column areas adapt instead of stretching: forms (`.form__grid`) and the details / delete pages (`.details`) go from 3 to **4 columns at 1500 px and wider** (the name field then needs only one column); Dashboard monthly bars and pipeline bar grow on wide screens; tables scroll inside their panel (`.content > * { min-width: 0 }`).
- Checked at 1920, 1536, 1366, 1024 and 390 px on every page: same content width everywhere, no sideways page scrolling, nothing overflowing. When adding a page: do not set `max-width` on `.content`, and add a `@media (min-width: 1500px)` rule if the page has a multi-column grid.

**Master Lists** (page title "Master Lists", sidebar "Master Lists", URL `/departments/`; logic in `tracker/masters.py`; changes in `tracker/data_store.py`)
- Six tabs: **Departments & Positions** (two panels side by side), **Education**, **Offices**, **Reference / Source**, **Interviewers**, **Referring employees**. They are the SAME lists as the Add / Edit form dropdowns (values used by saved candidates + values in `data/options.json`). Each name shows candidates using it (link to the filtered Candidates list), in process (Final Status Pending / On Hold), joined, and where it is used. **Positions are not tied to a department** (no dependent dropdown): a decision to raise with the user if HR wants it.
- Controls: **Sort** (name A-Z, most candidates, fewest candidates), **Show** (all / unused only), a client-side **search box** above each list, an **Unused** tag on names no candidate uses, an "N unused" badge on tabs. Actions return to the tab they came from.
- Operations (all POST, CSRF, one-time notice afterwards): **Add** (same as the + button, spelling variants refused), **Rename** (changes ALL candidates that use it and the options.json entry; an existing name is refused: use Merge; case-only rename allowed), **Merge** into another existing name (moves all candidates, removes the old name; JavaScript asks for confirmation), **Delete** (only if NO candidate uses the name).
- **Protected name:** the source `Employee Referral` cannot be renamed, merged away, merged into, or deleted (`data_store._is_protected`, shown as a note in its Manage row), because it switches on the Referred By rule.
- Functions: `data_store.rename_option_value / merge_option_values / delete_option_value` work for any list in `OPTION_FIELDS`; the page lists are `MASTER_LISTS` / `TABS` in `masters.py` (add a line + a tab entry for one more list).
- The Candidates list has **Position**, **Education** and **Office / Location** filters and an **Interview date from / to** range (`date_from`, `date_to`; wrong dates are ignored; the range also applies to Export). Not built: stored department-position relationship, history of renames. Bulk actions added in Step 19 (see below).

**Reports** (`/reports/`, logic in `tracker/reports.py`)
- **Period** (by interview date): All dates, This month, Last month, Last 30 days, This quarter, This year, Custom dates (from / to; from after to = message and all dates). **Filters:** department, office, source. Everything is in the web address (bookmarkable).
- **Key numbers** for every candidate of the period and filters: Candidates, Interviewed (Interview Status Completed), Selected, Joined, Rejected, In process (Pending + On Hold), Selection rate = (Selected + Joined) / (Selected + Joined + Rejected) (same rule as the Dashboard, a test checks they agree), Join rate = Joined / (Selected + Joined). A dash = nothing to divide. **Hiring funnel**: Candidates > Interviewed > Selected or joined > Joined.
- **One table, seven groupings** (tabs): department, office, position, source, interviewer, referring employee (only candidates that came through an employee referral), month (time order). Columns: Candidates, Interviewed, No-show, Selected, Joined, Rejected, On hold, Pending, Selection rate (%), Join rate (%), Average expected CTC (LPA), plus a **Total** row. Each name (and Total) links to the Candidates list with the same group value, period dates and filters, so the list shows exactly the counted candidates (a test verifies it for every group).
- **Export** (CSV / XLSX / XLS, same three formats as everywhere): the table on screen with a Total row (`reports.export_table`, `Report_<group>_<date>_<time>.<ext>`). **Print**: a print layout (white paper, no menu / controls, heading with period and filters) via `@media print` in `reports.css`.
- **Sorting:** every column heading sorts (`?sort=<key>&dir=asc|desc`; months sort by time; a dash counts as lowest); the sort is kept when the period / filters change and is used by the export. **Bar chart** (same rows as the table, first 12, latest 12 months): Candidates bar with the Joined part in green; names link to the candidates.
- **Previous period comparison (2026-12-18):** under the key numbers a panel **Compared with the previous period** shows Candidates, Interviewed, Selected, Joined, Rejected, Selection rate, Join rate and Average expected CTC for this period, the previous period (same number of days, ending the day before this period starts; same department / office / source filters) and the change (`+5`, `-2 pts`, `-0.4`, or `–` when either side has no value). Hidden for All dates and for a custom range without both dates or with from after to. Logic: `previous_range()` and `comparison_rows()` in `tracker/reports.py`; page only, not in Export.
- Not built (not asked): saved / scheduled reports, reports of documents or interviews per day.

**Candidates list: roomier rows and Actions menu** (user request after step 4)
- Rows are roomier (`.cand-table` padding / 15 px text). The Sr. No. and Candidate Name columns stay at the left and the **Actions** column stays at the right while the table is scrolled sideways (sticky).
- **Actions** button on every row opens ONE shared menu (`#row-menu`, `static/js/candidates.js`): View details, Edit candidate, Documents (count), **Interview Status** (4 choices), **Final Status** (5 choices), Delete candidate. The menu is `position: fixed` and placed by JavaScript (below, else above, else beside the button) so the table's scroll area never cuts it off; Esc / arrows / outside click / scroll close it. Without JavaScript the plain Edit / Delete links in the cell stay visible.
- **Quick status change:** choosing a status posts to `POST /candidates/<Sr. No.>/status/` (`candidate_status`): only `interview_status` or `final_status`, value checked by `clean_status_value`; nothing else changes; returns to the same list page (search / filters / page kept; `next` must start with `/candidates/` or `/interviews/`); result in a one-time notice ("old -> new"). The two statuses are NOT linked automatically (for example setting Final Status to Joined does not change Interview Status).
- Not built (not asked): collapsing the filter panel. Bulk status change / bulk delete added in Step 19 (see below).

**Bulk actions on the Candidates list** (Step 19, 2026-12-18; spec `docs/superpowers/specs/2026-12-18-bulk-actions-design.md`)
- Every row has a tick box (`name="sel"`, value = Sr. No.); the heading box ticks all rows on the page (shown only with JavaScript). Ticked rows are kept in the web address (`?sel=1&sel=3`), so reload and pagination links keep them; `selected_sr_nos()` in `tracker/services.py` reads them safely (digits only, no repeats).
- Bulk bar above the table (Admin / HR only; a Viewer gets no form, no boxes and 403 on the POST): **Set interview status**, **Set final status** (validated by `clean_status_value`), **Delete selected** (Admin only).
- `POST /candidates/bulk/` (`views.candidates_bulk`, CSRF, `@require_roles("Admin","HR")`): `action` = `interview_status` / `final_status` / `delete`, `sel` list, `next` (must start with `/candidates/`; `sel` and `n` are stripped before returning). Status change updates every ticked row that differs, counts rows already at the value, writes one `candidate_status` audit entry per row with "(bulk)". Delete without `confirmed=1` shows `candidates_bulk_delete.html` (ticked candidates + document counts, red button posts `confirmed=1` + `sel`); with confirmation it deletes each candidate and its documents (`documents.delete_all_for_candidate`), writes one `candidate_delete` audit entry per row ("Bulk delete: ..."), and never lowers the Sr. No. counter. Empty selection / unknown action / invalid status / missing rows give a clear message and change nothing.
- Delete permission is checked explicitly with `is_admin(request.user)` (so `RT_AUTH=0` allows it); HR gets 403 on bulk delete.
- `tests/run_checks.py` `check_list` and `tests/db_checks.py` `check_auth` cover the bulk flows (tick persistence, status, delete confirm/cancel/CSRF, roles, viewer markup).

**Interviews page** (`/interviews/`, logic in `tracker/interviews.py`)
- Two views: **Agenda** (grouped by day, 40 per page) and **Calendar** (one month, Monday first, up to 3 names per day then "+n more", day number links to that day's agenda). Filters (interviewer, department, interview status) apply to both.
- Ranges: Upcoming (default), Today, Next 7 days, This month, Needs update, Awaiting decision, Last 30 days, All (+ one chosen `date`). Oldest first, except Last 30 days / All (newest first).
- Definitions: **Next 7 days** = date today..today+7 and status Scheduled / Rescheduled (identical to the Dashboard "next 7 days" number, so the two always agree; note that is 8 calendar days counting today). **Needs update** = date before today and status Scheduled / Rescheduled. **Awaiting decision** = Interview Status Completed and Final Status Pending.
- **Update** (`POST /interviews/<Sr. No.>/update/`): validates ONLY interview date, interview status, interviewer, final status (`clean_interview_update`), then `data_store.update_candidate()`. It deliberately does not re-validate other fields, so older records (for example an Employee Referral without a name) can still be updated. Moving to a date where the same contact already has an interview is refused. After saving it returns to the page the user came from (`next` must start with `/interviews/`; anything else is replaced, so no open redirect). Result messages use one-time notices.
- `data_store.update_candidate(sr_no, changes)` is the write-to-existing-record function; the Edit page reuses it.

**Safety, settings and small options added by the full recheck (2026-10-29)**
- **Never overwrite unreadable data:** if `candidates.json` is damaged or empty, `data_store` raises `DataFileError`; `DataFileErrorMiddleware` shows `data_error.html` (HTTP 503) with the restore steps and does NOT reseed or overwrite the file (a missing file is different: demo data is created). `options.json` / `documents.json` that cannot be read are ignored (treated as empty) because they hold only choices and the document list.
- **Daily safety copies** (`backups.snapshot`, called before every write of the three JSON files): first change of the day copies the old file to `data/backups/<name>_<date>.json`, newest 14 kept; a failed copy never blocks saving. Document FILES are not in these copies: `tools/backup_data.py` zips everything (skips temporary folders); `tools/restore_backup.py` restores candidates.json from a daily copy (keeps `.damaged`), removes document-list rows of candidates not in the restored file, and leaves files on disk.
- **SQL restore + indexes (2026-12-18):** `export_snapshot()` writes version 2 (candidates, true `next_sr_no` from `Sequence`, `option_values`, `documents` metadata; v1 still imports). `restore_snapshot()` validates the whole snapshot first, then atomically replaces Candidate / OptionValue / Document / Sequence; a document row is restored only when its file exists under `data/documents/<6-digit Sr. No.>/` (missing files counted and skipped, files never deleted). `tools/restore_backup.py` prints the counts, asks for `YES` in SQL mode and reports restored / skipped. Candidate indexes: education, department, office, position, source, interviewer, referred_by, interview_date; AuditEntry index on created_at.
- **Environment settings** (read in `config/settings.py`): `RT_DEBUG=0` (friendly error pages; CSS/JS then served by an extra route in `config/urls.py`), `RT_DATA_DIR` (data outside the project; also used by the tools), `RT_SECRET_KEY`, `RT_ALLOWED_HOSTS`. Defaults are unchanged (debug on, data in the project).
- **Friendly pages:** `404.html` (inside the layout), `500.html` and `403_csrf.html` (stand-alone, no database access). Inline SVG favicon in `base.html` (no `/favicon.ico` request).
- **Start scripts:** `run_server.bat` checks that Python exists, local (127.0.0.1:8000) or `network` mode (0.0.0.0:8012, prints this PC's IPv4 addresses); it stops with a clear message if the database has not been set up (and skips that check when `RT_DB_ENGINE=none`). `run_server_network.bat` calls it. The first-time database setup is `database\Setup-RecruitmentTracker-v1-0.bat`.
- **Add form:** "Save and add another" (saves, then an empty Add form with the "added" message; documents attached are saved too). **Candidates list:** "Rows per page" 15 / 25 / 50 / 100 (`per_page`, default 15 not written in addresses; export ignores it). **Dashboard:** candidate names link to details; department / source / fresher-experienced bars link to the filtered list.
- Checked and found fine: every internal link (crawl of ~120 pages: no 4xx / 5xx, duplicate ids, unlabelled fields, console errors), empty portal (no candidates), Marathi / Hindi text (forms, search, CSV / XLSX / XLS export and import, document file names, (+) lists, rename), maximum-length values.
- Still open / for the user to decide: dependent Position-by-Department dropdown; an interview time field.

**Settings** (`/settings/`, logic in `tracker/app_settings.py` and `tracker/system_info.py`)
- Editable (saved in `data/app_settings.json`, daily safety copy like the other files, a missing / damaged / wrong file = standard values): **portal name** (menu, tab title, print heading; default "Recruitment Tracker"), **team name** (default "HR Team"), **default theme** (written into the `<html data-theme>` of every page; a theme the person chose in the browser (`localStorage rt_theme`) still wins; a button forgets that choice), **standard rows per page** (15 / 25 / 50 / 100, used by the Candidates list; `?per_page=` still overrides; export is never limited). Names max 40 characters; nothing is saved while any value is wrong; context processor `themes()` gives every template `APP_NAME`, `TEAM_NAME`, `APP_INITIALS`, `DEFAULT_THEME`.
- Read-only: data overview (data folder, counts, document size, free disk space, daily copies) and system facts (`PORTAL_VERSION` in `config/settings.py`, Python / Django / openpyxl / xlrd / xlwt versions, time zone, debug mode warning, allowed hosts, limits). Limits stay in `config/settings.py` (restart needed); data folder / debug / secret key are RT_ environment settings.
- **Full backup download** (`POST /settings/backup/`, zip via `backups.write_backup_zip`, temporary files skipped). Only an Admin can open Settings. With SQL Server it adds a JSON export of the database tables (documents files are in the zip too); it contains personal data (see known limits).
- **SQL Server `.bak`** (`POST /settings/sql-backup/`, `tracker/sql_backup.py`): Admin only. Own **SQL Database Backup** container on `/settings/` directly below the "Saved data and backup" panel (2026-12-19; previously a row in System). Runs `BACKUP DATABASE ... TO DISK` with `COMPRESSION, CHECKSUM, STATS = 10` (no `INIT`, so an existing file is never overwritten; retried without `COMPRESSION` if the edition refuses it). Saved to `<project>/SQL-DB-Backup/Recruitment-Tracker-v1-0-<ddmmyyyy>-<hhmmss>.bak` (folder created if missing); SQL Server writes the file, so its service account needs write access. **Reliability (2026-12-19):** `_run()` steps every pyodbc result set (`nextset()`) so a real SQL Server error is never hidden; if the project folder refuses the write (for example the project sits under OneDrive, where the SQL Server service account has no permission), the backup is made in the instance's default backup folder (`SERVERPROPERTY('InstanceDefaultBackupPath')`) with the same file name and moved into `SQL-DB-Backup/`; when no file appears, `msdb.dbo.backupset` confirms whether SQL Server wrote it somewhere else (notice says it is on the SQL Server PC) or not at all, and the notice names the service account (`sys.dm_server_services`) and SQL login (`SUSER_SNAME()`). Panel shows "Not available: the portal is not using SQL Server." without SQL Server. `SQL-DB-Backup/` (and the old `RT-v1-SQL-DB-BACKUP/`) is in `.gitignore`. **Retention (2026-12-18):** after a new backup succeeds, `sql_backup.prune_old()` removes older portal `.bak` files beyond the newest `SQL_BACKUP_KEEP` (default 14 in `config/settings.py`); only names matching the portal pattern are considered, other files are untouched, a removal failure never breaks the backup, and the notice / audit line report how many old files were removed.
- Not built (not asked): editing the status lists, limits or users on the page; a restore button (restoring stays a tool: `tools/restore_backup.py`); choosing the `.bak` folder, downloading the `.bak` in the browser or scheduled backups. Old `.bak` files are now removed automatically beyond 14 (see `.bak` retention above).

**SQL Server storage, login and roles (Step 9, built 2026-12-09)**
- **Switch by environment** (`config/settings.py`): `RT_DB_ENGINE` = `sqlserver` (default) / `sqlite` (self-check) / `none` (JSON fallback). `RT_DB_SERVER` (empty = read `data/db_server.txt`, else localhost), `RT_DB_NAME` (default `RecruitmentTracker-v1-0`), `RT_DB_USER` (empty = Windows Trusted_Connection), `RT_DB_PASSWORD` (never saved), `RT_DB_DRIVER` (ODBC Driver 18), `RT_DB_TRUST_CERT`, `RT_DB_CONNECT_TIMEOUT`. `DATABASES` keeps the AMS `conn_string` style. `USE_SQL_STORAGE` and `AUTH_ENABLED` follow the engine; `RT_AUTH=0` disables login for the JSON self-check. `RT_SESSION_HOURS` (default 8, 1-168) sets the session length; `SESSION_EXPIRE_AT_BROWSER_CLOSE = True`.
- **Two stores, one API:** `tracker/data_store.py` keeps the original JSON functions and, when a database is configured, forwards every public function to `tracker/data_store_sql.py` via `globals().update({...})`. Pages, Import / Export, Master Lists, Reports and the tools are unchanged. Dictionary keys and meanings are identical.
- **Models** (`tracker/models.py`, migrations `0001_initial` + `0002_userprofile_must_change_password` + `0003_userprofile_full_name` + `0004_loginattempt` + `0005_auditentry` + `0006_candidate_office`): `Sequence` (Sr. No. counter, `select_for_update`, never reused), `Candidate` (unique `sr_no`, index on contact + date; optional `office`), `OptionValue` (dropdown extras), `Document` (FK to Candidate by `sr_no`, file stays on disk), `UserProfile` (role + `must_change_password` + `full_name`; `signals.py` creates a Viewer row for every new user), `LoginAttempt` (wrong passwords per username + IP; locked pair and index on `locked_until`), `AuditEntry` (activity trail, see below). `Candidate` has named indexes on education, department, office, position, source, interviewer, referred_by and interview_date; `AuditEntry` has an index on created_at too (migration `0007_candidate_indexes`). `TrackerConfig.default_auto_field = BigAutoField`.
- **Documents:** the file layout is unchanged (`data/documents/<6-digit Sr. No.>/`); the list comes from the `Document` table when SQL is used (`documents._read_all` etc. branch on `settings.USE_SQL_STORAGE`), else `data/documents.json`.
- **Login / roles:** `access.py` (`role_of`, `can_edit`, `is_admin`, `require_roles`), `auth_views.py` (`/login/`, POST-only `/logout/`, `/password-change/` redirects to Profile, safe `next`), `login_guard.py` (5 wrong passwords per username + IP lock the pair for 15 minutes; counters in `LoginAttempt`; a correct sign-in clears them; `DatabaseError` never stops the page), `middleware.LoginRequiredMiddleware` (allowlist `/login/`, `/static/`, `/favicon.ico`, `/health/`) and `middleware.PasswordChangeMiddleware` (blank Full Name or `must_change_password` sends the person to `/profile/`), `context_processors.access` (flags + `display_name` for templates). Mutating views carry `@require_roles("Admin","HR")` (delete / settings = Admin only). Templates hide the buttons and show a read-only note; the Settings menu link is Admin only. `RT_AUTH=0` = everything allowed. Sessions end after `RT_SESSION_HOURS` (default 8, 1-168) or when the browser closes (`SESSION_EXPIRE_AT_BROWSER_CLOSE`).
- **Admin recovery:** `recovery.ensure_admin_account()` (one Admin only when no active Admin remains; random temporary password in `data/admin_recovery.txt`, mode 600 where supported; `UserProfile.must_change_password=True`; file deleted after the change and skipped by every backup zip) and `python manage.py ensure_admin [--username NAME] [--password P] [--force]` for manual recovery. The sign-in page calls the same helper, so deleting every Admin row in SQL Server is repaired at the next sign-in page. No hidden or fixed-password accounts; the recovered Admin finishes Full Name and a new password on `/profile/`.
- **Setup / accounts:** `database\Setup-RecruitmentTracker-v1-0.bat` (creates venv packages, database, tables, first Admin), `database\RecruitmentTracker-v1-0.sql` (DBA version), `tools/create_database.py` (probes `localhost` / `.\SQLEXPRESS` / `(local)`, writes `data/db_server.txt`), `python manage.py migrate`, `python manage.py initdb` (`RT_ADMIN_USER` / `RT_ADMIN_PASSWORD`; random password printed if unset; `--demo` / `RT_SEED_DEMO=1`), `python manage.py add_user <name> --role HR|Admin|Viewer`, `python manage.py ensure_admin` (recovery; `--force` resets). The first Admin must choose a Full Name and a new password at first sign-in.
- **Friendly database page:** `DBErrorMiddleware` catches `OperationalError` / `InterfaceError` and shows `templates/tracker/db_error.html` (503) with the setup steps; nothing is written while the database is down.
- **Tools:** `backup_data.py` adds a JSON database export (`candidates_export_<date>_<time>.json`) before zipping; `restore_backup.py` restores from that export with `restore_snapshot()` after typing `YES` when SQL is used (v1 exports still restore candidates), otherwise from the daily JSON copy and prunes orphan document-list rows; `reset_demo_data.py` clears the tables via `data_store.reset()`.
- **Users page** (`/users/`, `tracker/users.py`): Admin only. List of logins (username A-Z, Full Name, display role, Active / Off, last sign-in), Add form on the same page, Edit at `/users/<username>/edit/`. Full Name is required on add and edit. Stored roles stay `Admin` / `HR` / `Viewer`; the UI shows Admin, Operator (HR), Viewer Only / Auditor. New and reset passwords set `must_change_password`. Last active Admin cannot be demoted or switched Off; an Admin cannot switch themselves Off. No account delete (Off is enough). Operator and Viewer get 403 and do not see the menu item.
- **Profile** (`/profile/`, `tracker/profile.py`): every signed-in role. Username read-only; Full Name required; optional own password change; no role field. Top bar shows Full Name (link to Profile) and the role chip. `/password-change/` redirects here. Blank Full Name or `must_change_password` blocks other pages until Profile is saved. `initdb` / recovery / `add_user` leave Full Name blank.
- **Not built:** deleting logins from the page, moving documents to the agreed candidate-name / timestamp folders (see the separate decision below). **Lockout / session built 2026-12-14** (see Models and Login / roles). **Activity trail built 2026-12-15** (see below).

**Activity trail** (`/activity/`, `tracker/audit.py`; migration `0005_auditentry.py`)
- Admin only (`@require_roles("Admin")`), hidden in offline mode (`AUTH_ENABLED` false). `AuditEntry` keeps who (username + role as text, so it survives a deleted login), when, action, summary, target, optional Sr. No. and a JSON of old / new values; indexes on action + time and Sr. No. + time. `audit.record(request, action, summary, sr_no=..., target=..., changes=...)` is called after candidate add / edit / delete, quick status, interview update, document add / delete, import, master add / rename / merge / delete, settings save, login add / edit, SQL `.bak` and backup zip; a database failure is logged and never blocks the save. `audit.diff` / `summarize` build the old -> new text; `audit.enabled()` needs `AUTH_ENABLED` + `USE_SQL_STORAGE`.
- The page searches summary / target / username and filters by change type (50 per page, newest first). The candidate details page shows its latest 30 entries under "Change history". `AuditEntry.action_label` / `role_label` use `audit.ACTION_LABELS` / `access.role_label`.

**Deleted candidate links (2026-12-19):** on `/activity/` and `/admin-report/` the Candidate column links to `/candidates/<Sr. No.>/` only while that Sr. No. still exists (`data_store.candidate_sr_nos()`; `views.activity` / `views.log_report_page` pass `existing_sr_nos`). After a candidate is deleted the number is shown as plain text, so no dead link is left in the history.

**Admin Report / Log Report** (`/admin-report/` + `/admin-report/download/`, `tracker/log_report.py`; migration `0008_portal_log.py`)
- Admin only (`@require_roles("Admin")`), hidden in offline mode (`log_report.enabled()` needs `AUTH_ENABLED` + `USE_SQL_STORAGE`; the page redirects to the Dashboard). `PortalLog` keeps `created_at`, `actor` (FK nullable `SET_NULL`, survives a deleted login), `actor_name`, `actor_role`, `ip` (45), `action`, `category` (sign_in / candidates / documents / master_lists / settings / users / backup / security / other), optional `sr_no`, `target`, `summary`, `changes` (JSON text) and four indexes (created_at; action + created_at; actor_name + created_at; category + created_at).
- `log_report.record(request, action, summary, sr_no=..., target=..., changes=..., category=...)` adds a row; a database error is logged to `tracker.log_report` and never blocks the save. `audit.record()` mirrors every Activity change into `PortalLog` with the IP address; sign-in / sign-out / wrong password / lock / Admin recovery / Profile saved / refused action (`access_denied` in `require_roles` and bulk delete) / Admin Report download are recorded directly. Row labels: `PortalLog.action_label`, `category_label`, `role_label`.
- **Permanent, download only:** `PortalLog.save()` refuses any change to an existing row and `PortalLog.delete()` raises; there is no view, URL or button to edit, clear or delete records. The page shows the rows (50 per page, newest first) with When, User, Role, IP address, Category, Activity, Details, Target, Candidate (Sr. No. links to the candidate, except deleted candidates) and a **Download report** menu (CSV / XLSX / XLS, all matching rows via `log_report.export_rows` / `import_export.write_table`). Filters: search (summary / target / username / IP), category, activity and date from / to (wrong dates ignored). Every download records a `log_report_download` row in the report itself.
- Tests: `run_checks.py` `check_log_report` (offline fallback) and `db_checks.py` `check_auth` (role denials, rows for login / logout / failed / locked / recovery / Activity mirror / refused action / Profile / download, filters, CSV / XLSX / XLS contents, immutability, failing table never blocks a save).

**Self-check script** (`tests/run_checks.py`, user-visible: README "Checking the portal")
- Runs the whole portal on a temporary data folder with Django's test client (no extra packages): 330 checks in sections pages, candidates, files, unicode, documents, masters, interviews, reports, settings, dashboard, tools, security, safety, logreport, conventions, database, auth. `python tests/run_checks.py [--quiet] [section words]`. It was added after a reset of the working environment lost all earlier ad-hoc test scripts.
- The normal checks force `RT_DB_ENGINE=none` / `RT_AUTH=0` so they stay independent of SQL Server. `check_database` and `check_auth` start `tests/db_checks.py` in a separate process with a temporary SQLite database (`RT_DB_ENGINE=sqlite`), so the whole ORM storage and the role checks run without a real SQL Server (48 + 147 checks, including indexes, snapshot v2 / restore, restore tool confirmation, Users, Profile, Admin recovery, forced password change, wrong-password lockout, session length, the activity trail and the Admin Report).
- **When you add a feature, add a `check_...` function and list it in `SECTIONS`** (keep the comment-block convention). A check should compare with an independent calculation where possible, and it must be able to fail (try breaking the code once to see it fail).

**Second recheck (2026-11-28): what was found and fixed**
- **Rules from the first message are now enforced by a check** (`check_conventions`): every code file (`.py .css .js .html .bat`) must have equal numbers of `Start Code for` and `End of the code` comment blocks; README / CLAUDE.md must mention every module, tool and page template. (All files already complied.)
- **Colour contrast:** text, dim text, links and button text passed 4.5:1 in all themes, but the small tinted **status chips** did not in Grey, Lite and Blue (Pending / Selected / Joined / Rejected, down to 3.7:1). The five status colours of those themes were adjusted (same hue, lighter on dark themes, darker on Lite). A check recomputes the ratios from `themes.css`: **when changing a theme colour run the self-check**.
- **Old browsers:** `color-mix()` (19 uses) has plain-colour fallbacks in `base.css` (`@supports not ...`); every `requestSubmit()` has a `submit()` fallback. Batch files must keep **Windows (CRLF) line endings** (a check enforces it; do not save them with Unix endings).
- **Tools:** `reset_demo_data.py` now follows `RT_DATA_DIR` like the other tools and also removes `app_settings.json`. All three tools are exercised by `check_tools` (backup zip contents, restore keeps `.damaged`, reset only on YES).
- **Dashboard alert strip** (`attention` in `build_dashboard_context`): shown above the pipeline only when (a) interviews are past their date but still Scheduled / Rescheduled, (b) interviewed candidates still have Final Status Pending; each line links to the matching Interviews list (`range=overdue` / `range=awaiting`).
- Code hygiene (`pyflakes`): one unused import and one duplicate import removed. CSS classes used in templates but not styled are only markers / dynamic prefixes (no styling gaps).
- **Not done, for the user to decide:** an office count / bar on the Dashboard and an office filter on Interviews (the Office / Location field itself is built in Step 16); an interview time field; dependent Position-by-Department dropdown. (Login and user roles were built in Step 9.)

**Hardening + CI (2026-12-09)**
- **Portal log:** `LOGGING` in `config/settings.py` writes warnings / errors to `<data folder>/logs/portal.log` with `tracker.logging_utils.DataFolderFileHandler` (5 MB, 5 old files kept; follows `settings.DATA_DIR`, so the self-check writes to its temporary folder). `tracker` logger = INFO (signed-in, wrong password, lock); `django.request` = ERROR. Friendly error pages stay friendly, but the technical detail is kept for the Admin. The log holds usernames / IP addresses of sign-in attempts.
- **Safety headers** in `config/settings.py`: `SECURE_CONTENT_TYPE_NOSNIFF`, `X_FRAME_OPTIONS = "DENY"`, `SECURE_REFERRER_POLICY = "same-origin"` and `CSRF_COOKIE_HTTPONLY = True` are set explicitly, so every page tells the browser not to guess file types, cannot be framed by another site, does not leak its address, and the page's JavaScript never needs the CSRF cookie (forms carry a hidden token). Safe over plain office HTTP; `check_security` verifies the response headers and the settings.
- **SECRET_KEY:** `RT_SECRET_KEY` still wins. When it is not set, `_secret_key()` creates one long random key and saves it in `<data folder>/secret_key.txt` (mode 600) once, so open forms keep working after a restart and every install has a different key. The old weak built-in default is gone (Django's `security.W009` warning no longer appears). The file sits in `data/`, which `.gitignore` already excludes.
- **Damaged temporary files no longer crash a page:** `notices.take` (one-time messages) and `import_export.load_staged` (staged import rows) catch a bad / unreadable JSON file and behave as "nothing there" (empty notice / expired import) instead of a 500. `check_security` covers both. The real data file keeps its stricter behaviour (`DataFileError`, 503 help page, never overwritten).
- **`config/urls.py`:** the static-files route (used when `RT_DEBUG=0`) passes the document root as text, which is the safest form for `django.views.static.serve`.
- **GitHub Actions:** `.github/workflows/checks.yml` runs `python tests/run_checks.py --quiet` on every push and Pull Request on Python 3.10 / 3.11 / 3.12, so a broken rule / page is caught before merge. Nothing is deployed; it only runs the self-check.
- **Left as-is on purpose** (`manage.py check --deploy` still warns): `SECURE_HSTS_SECONDS`, `SECURE_SSL_REDIRECT` and `CSRF_COOKIE_SECURE` need HTTPS, but the portal runs over plain office HTTP; `DEBUG` stays on by default for the developer and is switched off for the HR team with `RT_DEBUG=0`.

**GitHub** (repository `jbhogade/Recruitment-Tracker`, owner: the user)
- The repository holds the program only. `.gitignore` excludes `data/` (real candidates, documents, settings, daily copies = personal data), `Backups/`, `venv/`, `*.zip`, `.env`, `__pycache__/`; `.gitattributes` forces LF for text and CRLF for `.bat`. `check_conventions` verifies both files (and, if Git is installed, that `data/candidates.json` really is ignored). Never remove these lines; run `git status` before every commit.
- **Credentials:** the user once pasted GitHub access tokens into the chat so Claude could push. Rules: use a token only for the task asked, through a temporary credential helper (never in a remote URL, in `.git/config`, in a file of the project, in the memory notes, or in a commit); delete the temporary files afterwards; remind the user to **revoke tokens that were shown in a chat** (GitHub > Settings > Developer settings > Personal access tokens). Never ask for tokens; the safe default is to give the user the commands (README section 5h).
- Updates go to the repository as a branch + Pull Request and are merged only when the user asked for it; no force-push, no deleting files that are not part of the project.
- **State (2026-12-18):** PR #5 merged `update-2026-12-15-hardening` into `main` (commit `5f24c83`): Office / Location field, indexes + snapshot v2, `.bak` retention (newest 14), bulk actions, report previous-period comparison, optional virus scan hook (`RT_AV_SCAN_CMD`). `main` passes 319 run_checks + 48 data + 104 auth checks on Python 3.10 / 3.11 / 3.12 (GitHub Actions). Still to confirm on the office PC: apply migrations `0006` / `0007` / `0008`, real SQL Server `.bak` + retention, restore tool, browsing the new pages (incl. Admin Report).
- **State (2026-12-04):** the repository `jbhogade/Recruitment-Tracker` is **public** (recommend the user makes it private: GitHub > Settings > General > Danger Zone > Change visibility). First upload (2 commits "Add files via upload", 2026-10-25 / 27) was an early version. **Pull Request #1** (branch `update-2026-11-29`, merge commit `cc9975b`) brought it to v1.0: 79 files; `data/` (34 built-in demo candidates, no real people; checked) and `__pycache__` are no longer tracked but **remain in the history of the two earlier commits**. Removing them from history would need a history rewrite + force-push: do it only if the user asks. Files that belong to the user and are not part of the program (`Recruitment_Tracker.docx`, `Recruitment_Tracker_Updated - Copy.xlsx`) were left untouched.
- A fine-grained token that can only read cannot push (HTTP 403); a classic token with the `repo` scope worked. A fresh anonymous clone of `main` passes the whole self-check (276 checks after Step 16). Every push / Pull Request is also checked automatically by GitHub Actions (`.github/workflows/checks.yml`).

**Network**
- `ALLOWED_HOSTS` is detected automatically at start-up (localhost, PC name, all IPv4 addresses of the PC) so the portal opens on any PC without editing; extra names via the `RT_ALLOWED_HOSTS` environment variable. `"*"` is only for quick tests with dummy data.

**Decided for the SQL Server phase (user instruction - storage is built, this document folder layout is NOT)**
- When candidates move to SQL Server, documents must be stored in **folders named with the candidate's name**, inside the project, in this layout (user's wording: `Project -> Candidate Documents -> [dd-mmmm-yyyy_hh-mm-ss]`):
  - Base folder: `<project>/Candidate Documents/`
  - Candidate folder: named with the **Candidate Name**.
  - Timestamp folder: named **`dd-mmmm-yyyy_hh-mm-ss`** (day, full month name, year, 24-hour time), for example `26-October-2026_14-35-20`.
  - Claude's reading of the layout (use this unless the user corrects it): `Candidate Documents/<Candidate Name>/<dd-mmmm-yyyy_hh-mm-ss>/<document files>`.
- **Confirm with the user before building** (not asked yet, the user said only to note it): (1) what the timestamp is: when the candidate was created, or each upload batch; (2) whether the timestamp folder sits inside the candidate-name folder (as read above) or the other way round; (3) how to handle two candidates with the same name (the Sr. No. / database id may need to be added to the folder name); (4) moving the existing files from the Phase 1 layout `data/documents/<Sr. No.>/` (and updating `data/documents.json` entries or the new SQL table); (5) invalid Windows folder characters and long names must be cleaned (`\ / : * ? " < > |`), and the base path may change later like the project folder.
- Today the layout is still `data/documents/<6-digit Sr. No.>/<random id>.<ext>`; the file list is in the `Document` table (or `data/documents.json` in the fallback). Only `tracker/documents.py` knows these paths, so the new layout will be a change in that file plus the `Document` table.

## 5. Project map

```
Recruitment_Tracker_v1-0/
|-- CLAUDE.md, README.md, CHANGELOG.md   documentation (keep all three current)
|-- manage.py, requirements.txt
|-- database/      Setup-RecruitmentTracker-v1-0.bat (database + tables + first Admin), RecruitmentTracker-v1-0.sql (DBA version)
|-- run_server.bat (local; "network" argument = 0.0.0.0:8012), run_server_network.bat
|-- config/        settings.py (SQL Server connection + RT_DB_*, login, RT_DEBUG / RT_DATA_DIR / RT_SECRET_KEY, safety headers, limits, ALLOWED_HOSTS auto-detect), urls.py (+ static serving when RT_DEBUG=0)
|-- tracker/       the app
|   |-- views.py            one function per page / download / button action (+ csrf_failure page); mutating views carry @require_roles
|   |-- urls.py             page addresses (+ login / logout / password change / profile)
|   |-- models.py           Candidate, Sequence, OptionValue, Document, UserProfile (role + full_name + must_change_password), LoginAttempt
|   |-- migrations/         0001_initial.py (all tables), 0002_userprofile_must_change_password.py, 0003_userprofile_full_name.py, 0004_loginattempt.py, 0005_auditentry.py, 0006_candidate_office.py, 0007_candidate_indexes.py
|   |-- data_store_sql.py   SQL Server storage, same functions / keys as the JSON store
|   |-- data_store.py       JSON storage + dropdown options; forwards to data_store_sql when a database is set
|   |-- access.py           role_of / role_label / can_edit / is_admin / require_roles decorator
|   |-- auth_views.py       /login/, POST-only /logout/, /password-change/ (redirects to Profile)
|   |-- login_guard.py      wrong-password lockout (5 tries per username + IP, 15 minute wait)
|   |-- logging_utils.py    rotating portal.log inside the data folder (follows RT_DATA_DIR)
|   |-- recovery.py         recreates one Admin when no active Admin remains (random temporary password)
|   |-- signals.py          creates a Viewer profile for every new user
|   |-- management/commands/ initdb.py (first Admin, optional demo), ensure_admin.py (manual Admin recovery), add_user.py (team accounts)
|   |-- services.py         Dashboard maths; Candidates page search / filter / sort / paging / rows per page
|   |-- candidate_rules.py  FILE_COLUMNS (Excel order + Referred By), heading aliases, OPTION_FIELDS, REFERRAL_SOURCE, STATUS_FIELDS, clean_candidate(), clean_interview_update()
|   |-- backups.py          daily safety copies of the JSON files (data/backups/, 14 kept)
|   |-- middleware.py       DataFileErrorMiddleware, DBErrorMiddleware, LoginRequiredMiddleware, PasswordChangeMiddleware
|   |-- dummy_data.py       fake candidates that create the first demo data
|   |-- file_io.py          read / write CSV, XLSX, XLS (no candidate knowledge)
|   |-- import_export.py    export, template, import checking, staging
|   |-- antivirus.py        optional virus scan of uploaded documents (RT_AV_SCAN_CMD / RT_AV_SCAN_TIMEOUT / RT_AV_FAIL_OPEN)
|   |-- documents.py        candidate documents: types, allowed files, content checks, storage
|   |-- notices.py          one-time messages after redirects
|   |-- app_settings.py     Settings page values (data/app_settings.json): portal name, team name, default theme, rows per page
|   |-- system_info.py      read-only data / system facts for the Settings page
|   |-- sql_backup.py       SQL Server .bak backup (Admin button on Settings)
|   |-- interviews.py       Interviews page: ranges, filters, agenda, calendar
|   |-- masters.py          Master Lists page data (seven lists, tabs, sort, show, protected names)
|   |-- reports.py          Reports page: periods, filters, key numbers, funnel, grouped table, export rows
|   |-- users.py            Users page: list / add / edit logins (Admin only)
|   |-- profile.py          Own Profile: Full Name and optional password change
|   |-- audit.py            activity trail: who changed what, with old / new values (Admin page + candidate History)
|   |-- log_report.py       Admin Report / Log Report: permanent PortalLog recording, search, filters, export
|   |-- context_processors.py   theme list + access flags + display_name for every page
|-- templates/     base.html, 404.html, 500.html (stand-alone), 403_csrf.html (stand-alone),
|                  partials/ (_sidebar, _topbar, _option_field, _document_rows, _document_row),
|                  tracker/ (dashboard, candidates, candidate_form [Add + Edit], candidate_detail, candidate_delete, candidates_bulk_delete, candidates_import, interviews, departments [Master Lists], reports, activity [Admin change history], log_report [Admin Report / Log Report], settings, data_error, login [sign-in], password_change [old address, redirects to Profile], db_error [database down], users [Admin logins list and add], user_form [edit one login], profile [own Full Name and password])
|-- static/css/    themes.css (colours), base.css (shared), dashboard.css, candidates.css, forms.css, detail.css, interviews.css, masters.css, reports.css, settings.css, login.css, users.css, profile.css, log_report.css
|-- static/js/     theme.js, candidates.js (filters, Export menus, Actions menu, bulk selection), option_adder.js (+ button, Referred By), documents.js (document rows, delete confirm), interviews.js (Update form, filters), masters.js (Manage rows, search, confirmations), reports.js (custom dates, print, auto-apply), settings.js (reset theme)
|-- tests/         run_checks.py (self-check of the whole portal), db_checks.py (SQL storage + login roles + activity trail + Admin Report on a temporary SQLite), fake_av.sh (fake scanner for the virus-scan checks)
|-- .github/workflows/checks.yml   GitHub Actions: run tests/run_checks.py on every push / pull request
|-- tools/         create_database.py (creates the SQL Server database, saves its address), changelog_add.py, reset_demo_data.py, backup_data.py (zip of data + documents + DB export), restore_backup.py (from a DB export / daily copy)
|-- data/          created at run time (db_server.txt, secret_key.txt, admin_recovery.txt [temporary, deleted after the change], documents/<Sr. No.>/; JSON fallback: candidates.json / options.json / documents.json; backups/, import_staging/, notices/); never shipped in zips
```

**SQL Server is built:** models + migration in `tracker/`, storage in `data_store_sql.py`, the JSON store kept as the fallback, login / roles in `access.py` / `auth_views.py`. Keep the dictionary keys (`sr_no, name, education, department, office, position, experience, contact, interview_date, interview_status, interviewer, source, referred_by, month_year, remark, final_status, expected_ctc`) identical in both stores so pages, Import and Export keep working.

## 6. Coding conventions (user requirement)

- **Comments everywhere.** Every code section is wrapped in start / end blocks so the user can find and edit it:
  - Python: `#-------------- Start Code for <what it does> -----------------` ... `#-------------- End of the code ------------------------------`
  - CSS: `/*-------------- Start Code for ... -----------------*/` ... `/*-------------- End of the code ------------------------------*/`
  - HTML: `<!-- ------------- Start Code for ... ----------------- -->` ... `<!-- ------------- End of the code ------------------------------ -->`
  - JavaScript: `//-------------- Start Code for ... -----------------` ... `//-------------- End of the code ------------------------------`
  - Each file also starts with a header comment: file name, what it is for.
- Wide tables must scroll inside their panel: keep `.content > * { min-width: 0; }` in `base.css` (removing it makes the page scroll sideways).
- Pages with file inputs need `enctype="multipart/form-data"`; check uploaded files by content in `documents.check_file`, never trust the extension alone.
- Never write Django template tags (`{% ... %}`, `{{ ... }}`) inside HTML comments; Django still runs them.
- Accessible, responsive pages (labels, focus styles, keyboard use, small-screen layout).
- Colours only through the CSS variables in `themes.css`; every theme must stay readable.
- Page width: see "Page width (all pages)" in section 4. Test new pages at 1920, 1366 and 390 px.
- Hidden buttons: use the `hidden` attribute (`.btn[hidden]` is hidden in `base.css`) and show them from JavaScript; the page must still work with JavaScript off. Screen-reader-only text uses `.visually-hidden` (inside `.table-wrap`, which is `position: relative`, so it can never widen the page).

## 7. How to run and test

```
cd /d D:\Recruitment_Tracker_v1-0
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python tools/create_database.py
python manage.py migrate
python manage.py initdb
python manage.py runserver 0.0.0.0:8012
```
(or double-click `database\Setup-RecruitmentTracker-v1-0.bat` once, then `run_server.bat`). Open `http://<this-PC-IP>:8012` and sign in.
With no SQL Server on the test PC, run everything with `set RT_DB_ENGINE=sqlite` and a temporary `RT_DB_PATH`, or use the offline fallback `set RT_DB_ENGINE=none`.
Checks: `python tests/run_checks.py` (330 checks; includes `tests/db_checks.py` on a temporary SQLite for SQL storage, indexes, snapshot restore, login roles, the activity trail and the Admin Report), `python manage.py check`, `python -m pyflakes tracker config tools tests`. Reset test data with `python tools/reset_demo_data.py`.

## 8. Rules for working on this project

1. **After every update, update this file** (status table, decisions, project map, limits, "Last updated"), **and** `CHANGELOG.md` (use `python tools/changelog_add.py <Added|Changed|Fixed|Removed> "text"`, it adds date and time) **and** `README.md` if usage changed.
2. Work one page / feature at a time; do not start the next until the user confirms.
3. Test before delivering: run `python tests/run_checks.py` (all checks must pass), add checks for the new feature, run the app in a browser (check screenshots, JavaScript errors, 1920 / 1366 / 390 px). Say plainly what was tested and what was not, and say so up front if something is not ready.
4. Deliver all download links together at the end: an **update zip** (only changed files, same folder structure) and the **full project zip**, plus README / CHANGELOG (and this file when it changed). Mention any new `pip install` step.
5. Keep answers short; the user prefers concise communication.
6. Keep the comment-block convention in section 6 for all new code, including pages and CSS.
7. Do not add things the user did not ask for without saying so (for example new fields or statuses); ask first.
8. **The working environment can be reset** (it happened twice and wiped the project folder and all scripts). Keep the last delivered `Recruitment_Tracker_v1-0_full.zip` in the output folder as the source of truth: save the full zip there after every finished step (before the next big change), and restore from it if the project folder is missing. Everything needed to test lives in the project (`tests/run_checks.py`), not in temporary files.
