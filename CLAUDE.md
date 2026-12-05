# CLAUDE.md - Recruitment Tracker

Project guide for Claude (and any developer). Read this first.
**Keep this file up to date after EVERY update** (see "Rules for working on this project" at the bottom).

**Last updated:** 2026-12-04 (after: first push to GitHub - Pull Request #1 merged)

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
| Database | **None yet.** `DATABASES = {}`. Candidates are kept in `data/candidates.json`, extra dropdown choices in `data/options.json` (temporary storage) |
| Future database | **SQL Server** (planned: `mssql-django` + `pyodbc`, ODBC Driver 18) |
| Files | `openpyxl` (.xlsx read/write), `xlrd` (.xls read), `xlwt` (.xls write), `csv` (standard library) |
| Front end | Plain HTML templates + hand-written CSS + small vanilla JavaScript. **No CDN, no external fonts, no chart or UI libraries** (fast, works offline) |
| Platform | Windows PCs; started with `run_server.bat` or `python manage.py runserver 0.0.0.0:<port>` (user tests with port 8012) |

## 3. Status: is it complete?

**No. Phase 1 (web pages only, no database) is in progress.** Pages are built one at a time; the next page starts only after the user confirms the previous one.

| Step | Page / feature | Status |
|---|---|---|
| 1 | Dashboard | Confirmed by user |
| 2 | Candidates list (15 Excel columns + Referred By, search, 8 filters, sorting, paging) | Confirmed by user |
| 3 | Add candidate form, Import, Export, Template (CSV / XLSX / XLS), (+) button for dropdown choices, Referred By (Employee) for Employee Referral, **candidate documents** (PDF / images / Word) with a Candidate details page | Accepted by user (moved on to the next step) |
| 4 | Edit candidate (all fields) and delete candidate (with its documents), conflict protection. Also the Actions menu + quick status change and the full-width layout for all pages | Accepted by user (asked to move to the next master) |
| 5 | Interviews: Agenda + Calendar, filters, quick Update of one interview | Accepted by user (moved on to step 4) |
| 6 | Master Lists: Departments, Positions, Education, Reference / Source, Interviewers, Referring employees (add, rename, merge, delete unused, search, sort, unused-only view) | Complete (user asked to continue to the next step) |
| 7 | Reports: period + filters, key numbers, hiring funnel, bar chart, table grouped by department / position / source / interviewer / referring employee / month with sortable columns, export CSV / XLSX / XLS, print | Complete (user asked to continue to the next step) |
| 8 | Settings: portal name, team name, default theme, rows per page; data overview + full backup download; system facts | **Built and tested by Claude, waiting for user confirmation** |
| 9 | Database phase: SQL Server, login / user roles | Later |

Sidebar menu: Dashboard, Candidates, Interviews, Master Lists (URL /departments/), Reports and Settings are all live.

**Known limits / not done yet**
- **No login, and documents hold personal data** (CVs, certificates). Anyone who can open the portal can open every document. Tell the user to restrict network access until login exists. Documents are plain files in `data/documents/` (not encrypted); the user must back up the `data` folder.
- Delete is permanent (no recycle bin / undo); the confirmation page says so and the user must back up the `data` folder. Deleting a candidate also deletes all of the candidate's documents (`documents.delete_all_for_candidate`).
- Import / Export do not carry documents.
- TIFF images can be stored and downloaded but browsers cannot display them (no View button). HEIC (iPhone photos) is not allowed.
- The Interviews page "Update" changes only 4 fields (interview date / status / interviewer / final status); the Edit page changes everything. No history / audit trail of who changed what (needs login first).
- **No interview time field** (the HR Excel sheet has only a date), so the schedule is per day, not per hour. One interview per candidate record: a re-interview is a new record (the duplicate rule allows the same person on a different date). Adding a time field would be a new field: ask first. Until it exists, demo "Employee Referral" candidates saved before the Referred By field existed show "-" as the employee; `python tools/reset_demo_data.py` recreates demo data with employee names (and deletes test data).
- No login or user roles. Anyone who can open the address can change data.
- Storage is a JSON file: fine for testing and a few users, not for heavy multi-user use or multiple server processes.
- Only the Windows development setup was considered; the code was tested on Linux with Django's test client and a headless browser, not yet reported back from the user's PC for steps after 2.
- Office / location (Solapur, Pune, Mumbai HO, Virar) is not a field. It may be worth adding later (not requested yet).

## 4. Decisions made (and why)

**Scope and process**
- Build **page by page**; confirm each page before the next (avoids duplicates and rework). After confirmation, link the page in the sidebar and update Dashboard links.
- **Phase 1 = no database connection.** Dummy data first, SQL Server later.
- Start from the HR team's current **Excel fields**: Sr. No., Candidate Name, Education, Department, Position, Fresher / Experienced, Contact No., Date of Interview, Interview Status, Interviewer Name, Reference/Source, Month & Year, Remark, Final Status, Expected CTC. New fields only after discussion.
- **Added field (user request): `referred_by` = "Referred By (Employee)"**, placed right after Reference / Source in the table, Export, Template and Import.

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
- Sr. No. is automatic (highest + 1). Month & Year is calculated from the interview date. Both are ignored in import files.

**Import / Export / Template**
- Every one of these supports **CSV, .xlsx and .xls** (user requirement). File type is detected from the file's first bytes, not only the extension.
- Import is **two steps**: check + preview (nothing saved), then confirm. Problem rows are listed with row number and reason; valid rows can still be imported. Checked rows wait in `data/import_staging/` (deleted after 24 h).
- Export contains **all rows matching the current search / filters / sorting** (not only the visible page).
- Template: headings only; Excel versions add an "Instructions" sheet; .xlsx also has drop-downs.
- Cells starting with `= + - @` are exported with a leading apostrophe (prevents Excel formula injection); Import removes it.
- Limits: 5 MB, 2000 rows per import (`config/settings.py`).

**Dropdown (+) button** (user requirement)
- Education, Department, Position, Reference / Source, Interviewer and Referred by (employee) are dropdowns with a (+) button that adds a missing value on the spot (saved, selected, no page change). Duplicates in another spelling (BCA / B.C.A.) reuse the existing value.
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
- Not built (not asked): bulk delete, restore, change history.

**Page width (all pages)** (user request: only the Candidates page looked good)
- **Every page uses the full width of the screen** with the same 24 px side space on the title bar and the content (`.content` / `.topbar` in `base.css`). There is no 1280 px cap and no page-specific "wide" switch any more (the earlier cap left a blank strip on the right of every page except Candidates on screens wider than about 1580 px).
- Multi-column areas adapt instead of stretching: forms (`.form__grid`) and the details / delete pages (`.details`) go from 3 to **4 columns at 1500 px and wider** (the name field then needs only one column); Dashboard monthly bars and pipeline bar grow on wide screens; tables scroll inside their panel (`.content > * { min-width: 0 }`).
- Checked at 1920, 1536, 1366, 1024 and 390 px on every page: same content width everywhere, no sideways page scrolling, nothing overflowing. When adding a page: do not set `max-width` on `.content`, and add a `@media (min-width: 1500px)` rule if the page has a multi-column grid.

**Master Lists** (page title "Master Lists", sidebar "Master Lists", URL `/departments/`; logic in `tracker/masters.py`; changes in `tracker/data_store.py`)
- Five tabs: **Departments & Positions** (two panels side by side), **Education**, **Reference / Source**, **Interviewers**, **Referring employees**. They are the SAME lists as the Add / Edit form dropdowns (values used by saved candidates + values in `data/options.json`). Each name shows candidates using it (link to the filtered Candidates list), in process (Final Status Pending / On Hold), joined, and where it is used. **Positions are not tied to a department** (no dependent dropdown): a decision to raise with the user if HR wants it.
- Controls: **Sort** (name A-Z, most candidates, fewest candidates), **Show** (all / unused only), a client-side **search box** above each list, an **Unused** tag on names no candidate uses, an "N unused" badge on tabs. Actions return to the tab they came from.
- Operations (all POST, CSRF, one-time notice afterwards): **Add** (same as the + button, spelling variants refused), **Rename** (changes ALL candidates that use it and the options.json entry; an existing name is refused: use Merge; case-only rename allowed), **Merge** into another existing name (moves all candidates, removes the old name; JavaScript asks for confirmation), **Delete** (only if NO candidate uses the name).
- **Protected name:** the source `Employee Referral` cannot be renamed, merged away, merged into, or deleted (`data_store._is_protected`, shown as a note in its Manage row), because it switches on the Referred By rule.
- Functions: `data_store.rename_option_value / merge_option_values / delete_option_value` work for any list in `OPTION_FIELDS`; the page lists are `MASTER_LISTS` / `TABS` in `masters.py` (add a line + a tab entry for one more list).
- The Candidates list has **Position** and **Education** filters and an **Interview date from / to** range (`date_from`, `date_to`; wrong dates are ignored; the range also applies to Export). Not built: stored department-position relationship, bulk actions, history of renames.

**Reports** (`/reports/`, logic in `tracker/reports.py`)
- **Period** (by interview date): All dates, This month, Last month, Last 30 days, This quarter, This year, Custom dates (from / to; from after to = message and all dates). **Filters:** department, source. Everything is in the web address (bookmarkable).
- **Key numbers** for every candidate of the period and filters: Candidates, Interviewed (Interview Status Completed), Selected, Joined, Rejected, In process (Pending + On Hold), Selection rate = (Selected + Joined) / (Selected + Joined + Rejected) (same rule as the Dashboard, a test checks they agree), Join rate = Joined / (Selected + Joined). A dash = nothing to divide. **Hiring funnel**: Candidates > Interviewed > Selected or joined > Joined.
- **One table, six groupings** (tabs): department, position, source, interviewer, referring employee (only candidates that came through an employee referral), month (time order). Columns: Candidates, Interviewed, No-show, Selected, Joined, Rejected, On hold, Pending, Selection rate (%), Join rate (%), Average expected CTC (LPA), plus a **Total** row. Each name (and Total) links to the Candidates list with the same group value, period dates and filters, so the list shows exactly the counted candidates (a test verifies it for every group).
- **Export** (CSV / XLSX / XLS, same three formats as everywhere): the table on screen with a Total row (`reports.export_table`, `Report_<group>_<date>_<time>.<ext>`). **Print**: a print layout (white paper, no menu / controls, heading with period and filters) via `@media print` in `reports.css`.
- **Sorting:** every column heading sorts (`?sort=<key>&dir=asc|desc`; months sort by time; a dash counts as lowest); the sort is kept when the period / filters change and is used by the export. **Bar chart** (same rows as the table, first 12, latest 12 months): Candidates bar with the Joined part in green; names link to the candidates.
- Not built (not asked): comparison with a previous period, saved / scheduled reports, reports of documents or interviews per day.

**Candidates list: roomier rows and Actions menu** (user request after step 4)
- Rows are roomier (`.cand-table` padding / 15 px text). The Sr. No. and Candidate Name columns stay at the left and the **Actions** column stays at the right while the table is scrolled sideways (sticky).
- **Actions** button on every row opens ONE shared menu (`#row-menu`, `static/js/candidates.js`): View details, Edit candidate, Documents (count), **Interview Status** (4 choices), **Final Status** (5 choices), Delete candidate. The menu is `position: fixed` and placed by JavaScript (below, else above, else beside the button) so the table's scroll area never cuts it off; Esc / arrows / outside click / scroll close it. Without JavaScript the plain Edit / Delete links in the cell stay visible.
- **Quick status change:** choosing a status posts to `POST /candidates/<Sr. No.>/status/` (`candidate_status`): only `interview_status` or `final_status`, value checked by `clean_status_value`; nothing else changes; returns to the same list page (search / filters / page kept; `next` must start with `/candidates/` or `/interviews/`); result in a one-time notice ("old -> new"). The two statuses are NOT linked automatically (for example setting Final Status to Joined does not change Interview Status).
- Not built (not asked): rows-per-page choice, collapsing the filter panel, bulk status change.

**Interviews page** (`/interviews/`, logic in `tracker/interviews.py`)
- Two views: **Agenda** (grouped by day, 40 per page) and **Calendar** (one month, Monday first, up to 3 names per day then "+n more", day number links to that day's agenda). Filters (interviewer, department, interview status) apply to both.
- Ranges: Upcoming (default), Today, Next 7 days, This month, Needs update, Awaiting decision, Last 30 days, All (+ one chosen `date`). Oldest first, except Last 30 days / All (newest first).
- Definitions: **Next 7 days** = date today..today+7 and status Scheduled / Rescheduled (identical to the Dashboard "next 7 days" number, so the two always agree; note that is 8 calendar days counting today). **Needs update** = date before today and status Scheduled / Rescheduled. **Awaiting decision** = Interview Status Completed and Final Status Pending.
- **Update** (`POST /interviews/<Sr. No.>/update/`): validates ONLY interview date, interview status, interviewer, final status (`clean_interview_update`), then `data_store.update_candidate()`. It deliberately does not re-validate other fields, so older records (for example an Employee Referral without a name) can still be updated. Moving to a date where the same contact already has an interview is refused. After saving it returns to the page the user came from (`next` must start with `/interviews/`; anything else is replaced, so no open redirect). Result messages use one-time notices.
- `data_store.update_candidate(sr_no, changes)` is the write-to-existing-record function; the Edit page reuses it.

**Safety, settings and small options added by the full recheck (2026-10-29)**
- **Never overwrite unreadable data:** if `candidates.json` is damaged or empty, `data_store` raises `DataFileError`; `DataFileErrorMiddleware` shows `data_error.html` (HTTP 503) with the restore steps and does NOT reseed or overwrite the file (a missing file is different: demo data is created). `options.json` / `documents.json` that cannot be read are ignored (treated as empty) because they hold only choices and the document list.
- **Daily safety copies** (`backups.snapshot`, called before every write of the three JSON files): first change of the day copies the old file to `data/backups/<name>_<date>.json`, newest 14 kept; a failed copy never blocks saving. Document FILES are not in these copies: `tools/backup_data.py` zips everything (skips temporary folders); `tools/restore_backup.py` restores candidates.json from a daily copy (keeps `.damaged`).
- **Environment settings** (read in `config/settings.py`): `RT_DEBUG=0` (friendly error pages; CSS/JS then served by an extra route in `config/urls.py`), `RT_DATA_DIR` (data outside the project; also used by the tools), `RT_SECRET_KEY`, `RT_ALLOWED_HOSTS`. Defaults are unchanged (debug on, data in the project).
- **Friendly pages:** `404.html` (inside the layout), `500.html` and `403_csrf.html` (stand-alone, no database access). Inline SVG favicon in `base.html` (no `/favicon.ico` request).
- **Start scripts:** `run_server.bat` checks that Python exists, local (127.0.0.1:8000) or `network` mode (0.0.0.0:8012, prints this PC's IPv4 addresses and warns that there is no login); `run_server_network.bat` calls it.
- **Add form:** "Save and add another" (saves, then an empty Add form with the "added" message; documents attached are saved too). **Candidates list:** "Rows per page" 15 / 25 / 50 / 100 (`per_page`, default 15 not written in addresses; export ignores it). **Dashboard:** candidate names link to details; department / source / fresher-experienced bars link to the filtered list.
- Checked and found fine: every internal link (crawl of ~120 pages: no 4xx / 5xx, duplicate ids, unlabelled fields, console errors), empty portal (no candidates), Marathi / Hindi text (forms, search, CSV / XLSX / XLS export and import, document file names, (+) lists, rename), maximum-length values.
- Still open / for the user to decide: no login (documents readable and settings changeable by anyone who can reach the PC), dependent Position-by-Department dropdown, the database phase (SQL Server).

**Settings** (`/settings/`, logic in `tracker/app_settings.py` and `tracker/system_info.py`)
- Editable (saved in `data/app_settings.json`, daily safety copy like the other files, a missing / damaged / wrong file = standard values): **portal name** (menu, tab title, print heading; default "Recruitment Tracker"), **team name** (default "HR Team"), **default theme** (written into the `<html data-theme>` of every page; a theme the person chose in the browser (`localStorage rt_theme`) still wins; a button forgets that choice), **standard rows per page** (15 / 25 / 50 / 100, used by the Candidates list; `?per_page=` still overrides; export is never limited). Names max 40 characters; nothing is saved while any value is wrong; context processor `themes()` gives every template `APP_NAME`, `TEAM_NAME`, `APP_INITIALS`, `DEFAULT_THEME`.
- Read-only: data overview (data folder, counts, document size, free disk space, daily copies) and system facts (`PORTAL_VERSION` in `config/settings.py`, Python / Django / openpyxl / xlrd / xlwt versions, time zone, debug mode warning, allowed hosts, limits). Limits stay in `config/settings.py` (restart needed); data folder / debug / secret key are RT_ environment settings.
- **Full backup download** (`POST /settings/backup/`, zip via `backups.write_backup_zip`, temporary files skipped). It contains personal data and the page has no login (see known limits).
- Not built (not asked): editing the status lists, limits or users on the page; a restore button (restoring stays a tool: `tools/restore_backup.py`).

**Self-check script** (`tests/run_checks.py`, user-visible: README "Checking the portal")
- Runs the whole portal on a temporary data folder with Django's test client (no extra packages): ~220 checks in sections pages, candidates, list, files, unicode, documents, masters, interviews, reports, settings, safety. `python tests/run_checks.py [--quiet] [section words]`. It was added after a reset of the working environment lost all earlier ad-hoc test scripts.
- **When you add a feature, add a `check_...` function and list it in `SECTIONS`** (keep the comment-block convention). A check should compare with an independent calculation where possible, and it must be able to fail (try breaking the code once to see it fail).

**Second recheck (2026-11-28): what was found and fixed**
- **Rules from the first message are now enforced by a check** (`check_conventions`): every code file (`.py .css .js .html .bat`) must have equal numbers of `Start Code for` and `End of the code` comment blocks; README / CLAUDE.md must mention every module, tool and page template. (All files already complied.)
- **Colour contrast:** text, dim text, links and button text passed 4.5:1 in all themes, but the small tinted **status chips** did not in Grey, Lite and Blue (Pending / Selected / Joined / Rejected, down to 3.7:1). The five status colours of those themes were adjusted (same hue, lighter on dark themes, darker on Lite). A check recomputes the ratios from `themes.css`: **when changing a theme colour run the self-check**.
- **Old browsers:** `color-mix()` (19 uses) has plain-colour fallbacks in `base.css` (`@supports not ...`); every `requestSubmit()` has a `submit()` fallback. Batch files must keep **Windows (CRLF) line endings** (a check enforces it; do not save them with Unix endings).
- **Tools:** `reset_demo_data.py` now follows `RT_DATA_DIR` like the other tools and also removes `app_settings.json`. All three tools are exercised by `check_tools` (backup zip contents, restore keeps `.damaged`, reset only on YES).
- **Dashboard alert strip** (`attention` in `build_dashboard_context`): shown above the pipeline only when (a) interviews are past their date but still Scheduled / Rescheduled, (b) interviewed candidates still have Final Status Pending; each line links to the matching Interviews list (`range=overdue` / `range=awaiting`).
- Code hygiene (`pyflakes`): one unused import and one duplicate import removed. CSS classes used in templates but not styled are only markers / dynamic prefixes (no styling gaps).
- **Not done, for the user to decide:** an Office / Location field (the company has offices in Solapur, Pune, Mumbai HO and Virar; the HR Excel sheet has no such column; it would be a new dropdown with + like the others, with filter, report grouping and Master List); an interview time field; login and user roles; dependent Position-by-Department dropdown.

**GitHub** (repository `jbhogade/Recruitment-Tracker`, owner: the user)
- The repository holds the program only. `.gitignore` excludes `data/` (real candidates, documents, settings, daily copies = personal data), `Backups/`, `venv/`, `*.zip`, `.env`, `__pycache__/`; `.gitattributes` forces LF for text and CRLF for `.bat`. `check_conventions` verifies both files (and, if Git is installed, that `data/candidates.json` really is ignored). Never remove these lines; run `git status` before every commit.
- **Credentials:** the user once pasted GitHub access tokens into the chat so Claude could push. Rules: use a token only for the task asked, through a temporary credential helper (never in a remote URL, in `.git/config`, in a file of the project, in the memory notes, or in a commit); delete the temporary files afterwards; remind the user to **revoke tokens that were shown in a chat** (GitHub > Settings > Developer settings > Personal access tokens). Never ask for tokens; the safe default is to give the user the commands (README section 5h).
- Updates go to the repository as a branch + Pull Request and are merged only when the user asked for it; no force-push, no deleting files that are not part of the project.
- **State (2026-12-04):** the repository `jbhogade/Recruitment-Tracker` is **public** (recommend the user makes it private: GitHub > Settings > General > Danger Zone > Change visibility). First upload (2 commits "Add files via upload", 2026-10-25 / 27) was an early version. **Pull Request #1** (branch `update-2026-11-29`, merge commit `cc9975b`) brought it to v1.0: 79 files; `data/` (34 built-in demo candidates, no real people; checked) and `__pycache__` are no longer tracked but **remain in the history of the two earlier commits**. Removing them from history would need a history rewrite + force-push: do it only if the user asks. Files that belong to the user and are not part of the program (`Recruitment_Tracker.docx`, `Recruitment_Tracker_Updated - Copy.xlsx`) were left untouched.
- A fine-grained token that can only read cannot push (HTTP 403); a classic token with the `repo` scope worked. A fresh anonymous clone of `main` passes the whole self-check (244 checks).

**Network**
- `ALLOWED_HOSTS` is detected automatically at start-up (localhost, PC name, all IPv4 addresses of the PC) so the portal opens on any PC without editing; extra names via the `RT_ALLOWED_HOSTS` environment variable. `"*"` is only for quick tests with dummy data.

**Decided for the SQL Server phase (user instruction - NOT built yet, do not build in Phase 1)**
- When candidates move to SQL Server, documents must be stored in **folders named with the candidate's name**, inside the project, in this layout (user's wording: `Project -> Candidate Documents -> [dd-mmmm-yyyy_hh-mm-ss]`):
  - Base folder: `<project>/Candidate Documents/`
  - Candidate folder: named with the **Candidate Name**.
  - Timestamp folder: named **`dd-mmmm-yyyy_hh-mm-ss`** (day, full month name, year, 24-hour time), for example `26-October-2026_14-35-20`.
  - Claude's reading of the layout (use this unless the user corrects it): `Candidate Documents/<Candidate Name>/<dd-mmmm-yyyy_hh-mm-ss>/<document files>`.
- **Confirm with the user before building** (not asked yet, the user said only to note it): (1) what the timestamp is: when the candidate was created, or each upload batch; (2) whether the timestamp folder sits inside the candidate-name folder (as read above) or the other way round; (3) how to handle two candidates with the same name (the Sr. No. / database id may need to be added to the folder name); (4) moving the existing files from the Phase 1 layout `data/documents/<Sr. No.>/` (and updating `data/documents.json` entries or the new SQL table); (5) invalid Windows folder characters and long names must be cleaned (`\ / : * ? " < > |`), and the base path may change later like the project folder.
- Today (Phase 1) the temporary layout is `data/documents/<6-digit Sr. No.>/<random id>.<ext>`; the file list is in `data/documents.json`. Only `tracker/documents.py` knows these paths, so the new layout should be a change in that file plus the SQL table.

## 5. Project map

```
Recruitment_Tracker_v1-0/
|-- CLAUDE.md, README.md, CHANGELOG.md   documentation (keep all three current)
|-- manage.py, requirements.txt
|-- run_server.bat (local; "network" argument = 0.0.0.0:8012), run_server_network.bat
|-- config/        settings.py (RT_DEBUG / RT_DATA_DIR / RT_SECRET_KEY, limits, ALLOWED_HOSTS auto-detect), urls.py (+ static serving when RT_DEBUG=0)
|-- tracker/       the app
|   |-- views.py            one function per page / download / button action (+ csrf_failure page)
|   |-- urls.py             page addresses
|   |-- services.py         Dashboard maths; Candidates page search / filter / sort / paging / rows per page
|   |-- candidate_rules.py  FILE_COLUMNS (Excel order + Referred By), heading aliases, OPTION_FIELDS, REFERRAL_SOURCE, STATUS_FIELDS, clean_candidate(), clean_interview_update()
|   |-- data_store.py       temporary storage (JSON) + dropdown options + rename / merge / delete of list values  <-- replaced by SQL Server later
|   |-- backups.py          daily safety copies of the JSON files (data/backups/, 14 kept)
|   |-- middleware.py       DataFileErrorMiddleware: help page (503) when candidates.json is damaged
|   |-- dummy_data.py       fake candidates that create the first demo data
|   |-- file_io.py          read / write CSV, XLSX, XLS (no candidate knowledge)
|   |-- import_export.py    export, template, import checking, staging
|   |-- documents.py        candidate documents: types, allowed files, content checks, storage
|   |-- notices.py          one-time messages after redirects
|   |-- app_settings.py     Settings page values (data/app_settings.json): portal name, team name, default theme, rows per page
|   |-- system_info.py      read-only data / system facts for the Settings page
|   |-- interviews.py       Interviews page: ranges, filters, agenda, calendar
|   |-- masters.py          Master Lists page data (six lists, tabs, sort, show, protected names)
|   |-- reports.py          Reports page: periods, filters, key numbers, funnel, grouped table, export rows
|   |-- context_processors.py   theme list for every page
|-- templates/     base.html, 404.html, 500.html (stand-alone), 403_csrf.html (stand-alone),
|                  partials/ (_sidebar, _topbar, _option_field, _document_rows, _document_row),
|                  tracker/ (dashboard, candidates, candidate_form [Add + Edit], candidate_detail, candidate_delete, candidates_import, interviews, departments [Master Lists], reports, settings, data_error)
|-- static/css/    themes.css (colours), base.css (shared), dashboard.css, candidates.css, forms.css, detail.css, interviews.css, masters.css, reports.css, settings.css
|-- static/js/     theme.js, candidates.js (filters, Export menus, Actions menu), option_adder.js (+ button, Referred By), documents.js (document rows, delete confirm), interviews.js (Update form, filters), masters.js (Manage rows, search, confirmations), reports.js (custom dates, print, auto-apply), settings.js (reset theme)
|-- tests/         run_checks.py (self-check of the whole portal; run it before every delivery)
|-- tools/         changelog_add.py, reset_demo_data.py, backup_data.py (zip of data + documents), restore_backup.py (from a daily copy)
|-- data/          created at run time (candidates.json, options.json, documents.json, documents/<Sr. No.>/, backups/, import_staging/, notices/); never shipped in zips
```

**When SQL Server is added:** replace the functions in `tracker/data_store.py` (`get_candidates`, `add_candidates`, `add_candidate`, `existing_keys`, `option_lists`, `add_option`) with database code. Keep the dictionary keys (`sr_no, name, education, department, position, experience, contact, interview_date, interview_status, interviewer, source, month_year, remark, final_status, expected_ctc`) so pages, Import and Export keep working. Add models, migrations, login / roles then.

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
python manage.py runserver 0.0.0.0:8012
```
(or double-click `run_server.bat`). Open `http://<this-PC-IP>:8012`.
Checks used so far: `python manage.py check`, Django test client scripts covering all pages, filters, sort, paging, export / template / import in all 3 formats, duplicates, validation and the (+) endpoint, plus headless-browser runs of the UI. Reset test data with `python tools/reset_demo_data.py`.

## 8. Rules for working on this project

1. **After every update, update this file** (status table, decisions, project map, limits, "Last updated"), **and** `CHANGELOG.md` (use `python tools/changelog_add.py <Added|Changed|Fixed|Removed> "text"`, it adds date and time) **and** `README.md` if usage changed.
2. Work one page / feature at a time; do not start the next until the user confirms.
3. Test before delivering: run `python tests/run_checks.py` (all checks must pass), add checks for the new feature, run the app in a browser (check screenshots, JavaScript errors, 1920 / 1366 / 390 px). Say plainly what was tested and what was not, and say so up front if something is not ready.
4. Deliver all download links together at the end: an **update zip** (only changed files, same folder structure) and the **full project zip**, plus README / CHANGELOG (and this file when it changed). Mention any new `pip install` step.
5. Keep answers short; the user prefers concise communication.
6. Keep the comment-block convention in section 6 for all new code, including pages and CSS.
7. Do not add things the user did not ask for without saying so (for example new fields or statuses); ask first.
8. **The working environment can be reset** (it happened twice and wiped the project folder and all scripts). Keep the last delivered `Recruitment_Tracker_v1-0_full.zip` in the output folder as the source of truth: save the full zip there after every finished step (before the next big change), and restore from it if the project folder is missing. Everything needed to test lives in the project (`tests/run_checks.py`), not in temporary files.
