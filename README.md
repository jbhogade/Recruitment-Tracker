# Recruitment Tracker (v1.0)

A Django web portal for the HR team to record and track recruitment: candidates, interviews, statuses and expected CTC.

**Current phase: web pages only. There is no database yet.** The first run creates fake (dummy) candidates; everything you add or import afterwards is kept in the file `data/candidates.json` (temporary storage for testing). SQL Server will be connected in a later phase.

## 1. Prerequisites

| Need | Details |
|---|---|
| Python | 3.10 or newer (3.12 recommended). Download from python.org and tick **"Add python.exe to PATH"** during install. |
| pip | Comes with Python. |
| Web browser | Any modern Chrome / Edge / Firefox. |
| Code editor (optional) | VS Code with the "Python" and "Django" extensions. |

Check Python is ready: open Command Prompt and run `python --version`.

Browsers: current Chrome, Edge, Firefox or Safari. Very old browsers (before 2023) show plain colours instead of tinted ones but everything works.

Python packages (installed by `run_server.bat`, or by `pip install -r requirements.txt`): Django, openpyxl (.xlsx), xlrd (read .xls), xlwt (write .xls).

## 2. Setup and run (Windows)

**Easy way:** double-click `run_server.bat` (only this PC can open it: <http://127.0.0.1:8000>) or `run_server_network.bat` (other office PCs can open it on port 8012; it shows this PC's IP address). Python is checked and the packages are installed automatically.

**Manual way** (Command Prompt, inside the project folder):

```
cd /d D:\Recruitment_Tracker_v1-0
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py runserver
```

Stop the server with `CTRL+C`.

**Open on other HR PCs in the office network (optional):**
1. Start with `python manage.py runserver 0.0.0.0:8000` (or another port, e.g. `8012`).
2. Others open `http://<this-PC-IP>:8000`. Windows Firewall may ask for permission; allow Python / the port.
3. No IP address needs to be edited: `config/settings.py` detects this PC's name and IP addresses automatically at startup.
4. If HR opens the portal through some other name (a DNS alias), add it before starting: `set RT_ALLOWED_HOSTS=hr-portal,192.168.0.50` (Command Prompt).

## 3. Folder structure

```
Recruitment_Tracker_v1-0/
|-- .gitignore, .gitattributes  GitHub safety: keep data/ and secrets out of the repository, Windows endings for .bat
|-- manage.py                  Django command tool (run server, checks)
|-- run_server.bat             One-click start for Windows (this PC only); "run_server.bat network" = office network
|-- run_server_network.bat     One-click start for the office network (port 8012)
|-- requirements.txt           Python packages needed
|-- README.md                  This file
|-- CLAUDE.md                  Project guide: what it is, stack, decisions, status, rules (updated after every change)
|-- CHANGELOG.md               Every add / change / fix / removal with date and time
|-- config/                    Project-wide settings
|   |-- settings.py            Main configuration (database block is empty on purpose; RT_ environment settings)
|   |-- urls.py                Top-level address list
|   |-- wsgi.py, asgi.py       Entry points for a real web server (not used yet)
|-- tracker/                   The Recruitment Tracker app
|   |-- views.py               One function per page / download / button action
|   |-- urls.py                Page addresses
|   |-- services.py            Dashboard calculations; Candidates page search, filters, sorting, paging
|   |-- candidate_rules.py     Field rules + accepted column names (Add / Edit form and Import use the same rules)
|   |-- data_store.py          Temporary storage (data/candidates.json, options.json); replaced by SQL Server later
|   |-- backups.py             Automatic daily safety copies of the data files
|   |-- dummy_data.py          FAKE candidate records used to create the first demo data
|   |-- documents.py           Candidate documents: allowed file types, checks, storage
|   |-- file_io.py             Reads / writes CSV, XLSX and XLS files
|   |-- import_export.py       Export, Template and Import checking logic
|   |-- interviews.py          Interviews page: ranges, filters, agenda and calendar
|   |-- masters.py             Master Lists page data (six lists, tabs, sort, show)
|   |-- reports.py             Reports page: periods, filters, key numbers, funnel, grouped table, export rows
|   |-- notices.py             One-time messages shown after a redirect
|   |-- app_settings.py        The settings of the Settings page (portal name, team name, default theme, rows per page)
|   |-- system_info.py         Read-only facts shown on the Settings page
|   |-- middleware.py          Friendly help page when the data file is damaged
|   |-- context_processors.py  Theme list shared by all pages
|-- templates/                 HTML pages
|   |-- base.html              Common page frame (menu + top bar)
|   |-- 404.html, 500.html, 403_csrf.html   Friendly "not found", "something went wrong", "form expired" pages
|   |-- partials/              _sidebar, _topbar, _option_field (dropdown with + button), _document_rows / _document_row (file upload rows)
|   |-- tracker/               dashboard, candidates, candidate_form (Add and Edit), candidate_detail, candidate_delete,
|                              candidates_import, interviews, departments (Master Lists), reports, settings, data_error
|-- static/
|   |-- css/                   themes.css (colours), base.css (shared), and one file per page type:
|   |                          dashboard, candidates, forms, detail, interviews, masters, reports, settings
|   |-- js/                    theme.js (theme switcher), candidates.js (filters, menus, Actions menu), option_adder.js (+ button, Referred By),
|                              documents.js (document rows), interviews.js (Update form), masters.js (Manage rows, search), reports.js (custom dates, print), settings.js (reset theme)
|-- data/                      Created automatically. BACK UP THIS FOLDER (tools/backup_data.py)
|   |-- candidates.json, options.json, app_settings.json   saved candidates, the choices added with +, the Settings page values
|   |-- documents.json, documents/<Sr. No.>/   document list and the uploaded files
|   |-- backups/               automatic daily safety copies (14 days)
|   |-- import_staging/, notices/          temporary files
|-- tests/
|   |-- run_checks.py          Self-check of the whole portal (see "Checking the portal" below)
|-- tools/
    |-- changelog_add.py       Adds a timestamped line to CHANGELOG.md
    |-- reset_demo_data.py     Deletes saved data and restores fresh demo data
    |-- backup_data.py         One zip file with all candidates and documents
    |-- restore_backup.py      Restores candidates.json from a daily safety copy
```

## 4. Themes

Five themes, switched with the round buttons at the top right. The choice is remembered in the browser.

| Theme | Look |
|---|---|
| Dark (default) | Ink black with teal accent |
| Grey | Charcoal with amber accent |
| Lite | Light mode with indigo accent |
| Blue | Deep navy with sky-blue accent |
| Emerald | Deep green with mint accent |

To change a colour: edit the matching block in `static/css/themes.css`.
To add a theme: copy a block in `themes.css`, rename it, and add one line in `tracker/context_processors.py`.

All text, link, button and status-chip colours reach the accessibility contrast of 4.5:1 in all five themes (the self-check enforces it). Speed: no external fonts, no CDN, no JavaScript chart libraries. Charts are plain CSS, so pages load fast and also work without internet.

## 5. Candidate fields (from the HR Excel sheet)

Sr. No., Candidate Name, Education, Department, Position, Fresher / Experienced, Contact No., Date of Interview, Interview Status, Interviewer Name, Reference/Source, Month & Year, Remark, Final Status, Expected CTC.

**Added field:** **Referred By (Employee)** - shown right after Reference / Source. When Reference / Source is **Employee Referral**, HR must choose the employee who referred the candidate (dropdown with a + button for new names). For every other source it stays blank.

Allowed values used for now (to be confirmed with HR):
- **Interview Status:** Scheduled, Rescheduled, Completed, No Show
- **Final Status:** Pending, On Hold, Selected, Joined, Rejected
- **Expected CTC:** stored as lakh per annum (LPA), for example `3.6`

## 5a. Candidates page

- Uses the **full width of the screen**. Shows all 15 Excel columns plus Referred By (employee), Documents and Actions. Sr. No. and Candidate Name stay at the left, and the **Actions** button stays at the right, while you scroll sideways.
- **Search** looks in name, contact, education, position, department, interviewer, source and remark.
- **Filters:** Department, Final status, Interview status, Fresher / Experienced, Reference / Source, Referred by (employee), Interviewer, Month & Year. They can be combined.
- **Sorting:** click a column heading (click again to reverse). **Paging:** 15 candidates per page.
- The web address holds the search / filters, so a filtered list can be bookmarked or shared. Dashboard pipeline numbers link to the matching filtered list.

### Actions button (end of every row)

Press **Actions** on a candidate to open a menu:

| Menu item | What it does |
|---|---|
| View details | Opens the candidate details page |
| Edit candidate | Opens the Edit form (all fields) |
| Documents (n) | Opens the documents of the candidate |
| **Interview status** | Scheduled / Rescheduled / Completed / No Show: **one click changes it** (the current one has a tick) |
| **Final status** | Pending / On Hold / Selected / Joined / Rejected: **one click changes it** |
| Delete candidate | Opens the delete confirmation page (nothing is deleted yet) |

After a status change you return to the same list (same search, filters and page) with a message such as "Status updated: Aarav Kulkarni - Final Status: Joined -> On Hold". Only that one status changes. Keyboard: Arrow keys move, Esc closes. If JavaScript is switched off, plain Edit / Delete links are shown instead.

### Buttons: Add candidate, Import, Export, Template

| Button | What it does |
|---|---|
| **Add candidate** | Form for one candidate. Choosing **Employee Referral** under Reference / Source opens a required "Referred by (employee)" dropdown. Sr. No. and Month & Year are automatic. Wrong values are explained next to the field and nothing is saved until all are correct. |
| **Import** | Upload a **.csv, .xlsx or .xls** file. Step 1: the file is only checked and a preview is shown, with every problem row listed (row number and what to fix). Step 2: you press "Import N candidates" and only the correct rows are saved. |
| **Export** | Downloads **CSV, Excel (.xlsx) or Excel 97-2003 (.xls)**. Contains **all candidates that match the current search / filters / sorting** (not only the visible page). Clear the filters to export everyone. |
| **Template** | Downloads an empty import file in **CSV, .xlsx or .xls**. The Excel versions have an "Instructions" sheet (what to enter in each column); the .xlsx version also has drop-down lists for Fresher / Experienced, Interview Status and Final Status. |

### Plus (+) button on the Add candidate form

**Education, Department, Position, Reference / Source, Interviewer and Referred by (employee)** are dropdowns with a **+** button beside them. If the value you need is not in the list (for example B.C.A. under Education):
1. Press **+** (a small box opens under the dropdown).
2. Type the new value and press **Add** (or Enter).
3. It is saved for everyone, put in the dropdown in A-Z order, and selected. You carry on filling the form; nothing else is lost.

Notes:
- If the value already exists in another spelling (`BCA`, `b.c.a.`), the existing one is selected instead of creating a duplicate.
- Values used by saved or imported candidates always appear in the dropdowns. Values added with + are kept in `data/options.json`.
- Fresher / Experienced, Interview Status and Final Status are fixed lists on purpose, because the Dashboard colours and counts depend on them.
- The list on the Candidates page filters shows a value once at least one candidate uses it.

### Candidate documents (CV, certificates ...)

Each candidate can have **many documents**: CV / Resume, 10th Certificate, 12th Certificate, Graduation Certificate, Post-Graduation Certificate and Other.

- **Allowed formats only:** PDF, images (JPG, PNG, GIF, BMP, WEBP, TIF) and MS Word (DOC, DOCX). Up to **10 MB** per file, 10 files at a time, 30 per candidate (`MAX_DOCUMENT_MB`, `MAX_FILES_PER_UPLOAD`, `MAX_DOCUMENTS_PER_CANDIDATE` in `config/settings.py`).
- **While adding a candidate:** the "Documents" section at the bottom. Choose the type, optionally a name, pick the file; press **+ Add another document** for more rows.
- **Later:** click the candidate's name (or "3 files" in the Documents column) to open the **Candidate details** page. There you can **View** (PDF and images open in the browser), **Download**, **Delete** (asks first) and add more documents.
- Files are checked by their **content**, not only the name: a program renamed to `.pdf`, SVG files, Word files with macros (`.docm`) and Excel files renamed to `.doc` are refused.
- Where they are saved: `data/documents/<Sr. No.>/` (random file names; the original name is kept for download) and the list in `data/documents.json`. **Back up the whole `data` folder.**
- Import and Export do not include documents (only candidate data).
- **Privacy:** documents contain personal data. There is no login yet, so anyone who can open the portal can open the documents. Limit who can reach the PC / port (Windows Firewall) until login is built in the database phase.

Import rules:
- Row 1 must contain the column headings. Required columns: Candidate Name, Department, Position, Fresher / Experienced, Contact No., Date of Interview, Expected CTC. Other columns are optional. Heading spelling is flexible ("Mobile", "Dept", "Designation", "Remarks" also work). Unknown columns are ignored.
- Sr. No. and Month & Year in the file are ignored; the portal calculates them. A file exported from this portal can be imported again.
- Contact: 10-digit mobile number (+91 and spaces accepted). Dates are read day first: 25-Oct-2026 or 25/10/2026. Expected CTC is in lakh per annum (`3.5`, `3.5 LPA` and `2,5` all work).
- Blank Interview Status = Scheduled, blank Final Status = Pending, blank Interviewer = Not assigned, blank Source = Not specified.
- If Reference / Source is **Employee Referral**, the column **Referred By (Employee)** must be filled in; otherwise the row is reported. For other sources the column is ignored. Names are matched to existing employees ("anil  pawar" becomes "Anil Pawar"). Files without this column still work, except for Employee Referral rows.
- A row is skipped (and reported) if the same contact number already has an interview on the same date, or if it is repeated inside the file.
- Limits: 5 MB and 2000 rows per file (change `MAX_UPLOAD_MB` / `MAX_IMPORT_ROWS` in `config/settings.py`).
- Text starting with `=`, `+`, `-` or `@` is written to export files with a leading apostrophe so Excel cannot run it as a formula; Import removes the apostrophe again.

### Where saved data lives (until SQL Server)

`data/candidates.json` is created on first use. To start again with fresh demo data (interview dates recalculated from today), run `python tools/reset_demo_data.py`. This deletes everything added or imported during testing, including the choices added with the + button and all uploaded documents. The file is protected against two people saving at the same moment on one running server, but it is meant for testing, not for heavy multi-user use.

### Edit and delete a candidate

- **Edit:** on the Candidates list use **Actions > Edit candidate**, or open the candidate's details page and press **Edit candidate**. The form is the Add form, filled in. Change anything except Sr. No. and press **Save changes**. Documents are managed on the details page.
- **Protection against overwriting:** if another HR user changes the same candidate (for example an interview update) while you have the form open, your save is refused with a message and your typed text stays on screen. Open the candidate again and repeat your change.
- **Delete:** **Actions > Delete candidate** (list) or **Delete candidate** (details page) opens a confirmation page that shows the candidate and every document that will be deleted. Only the red button **Yes, delete this candidate** deletes. **This cannot be undone** (back up the `data` folder regularly).
- A deleted candidate's Sr. No. is never given to a new candidate.

## 5b. Interviews page

Menu: **Interviews**. Shows the interview schedule (one interview per candidate record: date, status, interviewer, final status).

- **Four numbers on top** (each opens the matching list): *Today*, *Next 7 days* (same rule as the Dashboard), *Need an update* (red: the date has passed but the status is still Scheduled / Rescheduled) and *Awaiting decision* (interviewed, Final Status still Pending).
- **Agenda view:** interviews grouped by day with "Today / Tomorrow / in 3 days". Range buttons with counts: Upcoming, Today, Next 7 days, This month, Needs update, Awaiting decision, Last 30 days, All. 40 interviews per page.
- **Calendar view:** one month, Monday first. The number in a day is how many interviews; names are colored by interview status (up to 3 per day, then "+n more"). Click a day number to see that day in the Agenda; use Previous / This month / Next to move.
- **Filters** (both views): Interviewer, Department, Interview status.
- **Update** (button on every agenda row): change the **interview date, interview status, interviewer and final status** of that one interview and Save. Nothing else on the candidate changes. If the new date already has an interview for the same contact number, it is refused with a message. (All other fields: use Edit candidate.)
- Not available yet: interview **time** (the HR Excel sheet has only the date). Tell me if HR wants a time field.

## 5c. Master Lists page

Menu: **Master Lists**. These are the lists behind the dropdowns of the Add / Edit candidate form. Use the tabs: **Departments & Positions**, **Education**, **Reference / Source**, **Interviewers**, **Referring employees**.

- Each name shows how many candidates use it (click the number to see them), how many are **in process** (Final Status Pending or On Hold), how many **joined**, and where it is used.
- **Add:** type a new name and press Add (the same list the + button on the form uses). A name that exists in another spelling is refused.
- **Manage** (button on each row):
  - **Rename:** changes the name for **all candidates** that use it. A name that already exists is refused: use Merge.
  - **Merge into another name:** moves all candidates to the other name and removes this one. Use it to fix typos and duplicates (for example "Acounts" into "Accounts"). It asks for confirmation.
  - **Delete:** only for names that **no candidate uses**. Names in use cannot be deleted (merge them instead).
- **Find things fast:** a **search box** above each list; **Sort** (A to Z, most candidates, fewest candidates); **Show** "unused names only" to clean up; names that nobody uses carry an **Unused** tag.
- The source **Employee Referral** is protected: the portal needs it for the Referred By rule, so it cannot be renamed, merged or deleted.
- A position is **not tied to one department**: on the Add form any position can be used with any department.
- The Candidates list has **Position** and **Education** filters and an **Interview date from / to** range, so the numbers on this page open the right candidates.

## 5e. Reports page

Menu: **Reports**.

1. Choose the **period** (by interview date): All dates, This month, Last month, Last 30 days, This quarter, This year, or **Custom dates** (From / To). Optionally filter by **department** and **source**. The choices are in the web address, so a report can be bookmarked or sent as a link.
2. **Key numbers:** Candidates, Interviewed, Selected, Joined, Rejected, In process, **Selection rate** and **Join rate**, plus a **hiring funnel** (Candidates > Interviewed > Selected or joined > Joined).
3. **Table with six views** (tabs): by department, position, source, interviewer, referring employee, month. Columns: Candidates, Interviewed, No-show, Selected, Joined, Rejected, On hold, Pending, Selection rate, Join rate, Average expected CTC, with a **Total** row. Click a name (or Total) to see exactly those candidates in the Candidates list.
4. **Export** the table as **CSV, Excel (.xlsx) or Excel 97-2003 (.xls)** (with the Total row), or press **Print** for a clean paper / PDF version without menu and buttons.

How the numbers are counted: *Interviewed* = Interview Status Completed. *Selected, Joined, Rejected, On hold, Pending* = Final Status. *Selection rate* = (Selected + Joined) / (Selected + Joined + Rejected). *Join rate* = Joined / (Selected + Joined). A dash means there is nothing to divide yet. The report by referring employee counts only candidates that came through an employee referral.

## 5d. Backups, safety and settings

**Backups (please read)**
- **Automatic daily copy:** before the first change of each day the portal copies `candidates.json`, `options.json` and `documents.json` to `data/backups/` (for example `candidates_2026-10-29.json`). The newest 14 copies are kept. A copy shows the data as it was at the **start** of that day, so a wrong delete, import or merge can be undone the same day.
- **Restore:** stop the portal, run `python tools/restore_backup.py`, choose a copy by number. The replaced file is kept as `candidates.json.damaged`. Start the portal again.
- **Full backup:** `python tools/backup_data.py` writes one zip (candidates, choices, document list and **all uploaded documents**) into a `Backups` folder next to the project (or into the folder you give: `python tools/backup_data.py D:\Safe`). Copy it to another disk or PC regularly. The daily copies do not include the document files.
- **Damaged data file:** if `candidates.json` is damaged or empty, every page shows a help page with these steps. The file is never overwritten.

**Settings you can change without editing code** (Command Prompt, before starting the server; `run_server.bat` has the same lines ready to enable):

| Setting | Example | What it does |
|---|---|---|
| `RT_DEBUG=0` | `set RT_DEBUG=0` | Hides technical error pages and shows friendly ones. Recommended for the HR team. Default: on (for the developer). |
| `RT_DATA_DIR` | `set RT_DATA_DIR=D:\RecruitmentData` | Keeps candidates, documents and backups outside the project folder. Use the same value for `tools/backup_data.py` and `tools/restore_backup.py`. |
| `RT_SECRET_KEY` | `set RT_SECRET_KEY=long-random-text` | Replaces the built-in development key. |
| `RT_ALLOWED_HOSTS` | `set RT_ALLOWED_HOSTS=hr-portal` | Extra host names that may open the portal (own IP addresses are detected automatically). |

Limits (file size, rows per import, documents per candidate) are in `config/settings.py`; the portal name, team name, default theme and standard rows per page are on the Settings page.

**Also useful:** the **Dashboard** shows an alert strip when interviews are past their date but still Scheduled, or when interviewed candidates wait for a decision (each line opens the matching list); the Add candidate form has **Save and add another**; the Candidates list has **Rows per page** (15 / 25 / 50 / 100); names and bars on the Dashboard open the matching candidates.

## 5f. Settings page

Menu: **Settings**. Three parts:

1. **Portal** (the only part you can change here): **Portal name** (menu, browser tab), **Team or company name** (under the portal name and at the top of printed reports), **Default theme** (used on every PC where nobody has picked a theme yet; people who picked one keep their own; the button "Use the default theme in this browser" forgets your own pick), **Rows per page on the Candidates list** (the standard number; the list keeps its own choice too). Wrong values are explained and nothing is saved until all are correct.
2. **Saved data and backup:** where the data folder is, how many candidates, documents (and their size), names added with +, free disk space and the daily safety copies. **Download full backup (zip)** gives one file with everything (candidates, documents, settings, daily copies). It holds personal data, so keep it safe.
3. **System** (read-only): portal version, Python / Django / Excel library versions, time zone and time, whether technical error pages are on (start with `set RT_DEBUG=0` for the HR team), the addresses the portal accepts and the limits (document size, import size ...), which are changed in `config/settings.py`.

There is no login yet, so everyone who can open the portal can change the settings and download a backup. The settings are kept in `data/app_settings.json`.

## 5g. Checking the portal (self-check)

Run `python tests/run_checks.py` in the project folder (with the virtual environment active, as `run_server.bat` does). It tries every important feature on a **temporary copy** of the data (your real candidates are never touched) and prints PASS / FAIL for each check: pages, add / edit / delete, import / export / template in all three file types, documents, Marathi / Hindi text, master lists, interviews, reports (numbers compared with an independent count), settings, backups, damaged-file protection and error pages. At the end it shows `N checks, N passed, 0 FAILED`.
Options: `--quiet` (only failures and the summary), or a word to run one section, for example `python tests/run_checks.py reports`.
It also guards the rules from your first message: every code file must have matching `Start Code for ...` / `End of the code` comment blocks, batch files must keep Windows line endings, all five themes must stay readable, and README / CLAUDE.md must mention every module, tool and page. The tools `backup_data.py`, `restore_backup.py` and `reset_demo_data.py` are tested too.
Run it after every update and before the HR team starts using a new version.

## 5h. GitHub (keeping the code in a repository)

The repository holds **only the program**. Candidate data never goes there: `.gitignore` excludes the `data/` folder (candidates, phone numbers, uploaded CVs and certificates, settings, daily copies), `Backups/`, `venv/`, backup zips and `.env` files. `.gitattributes` keeps Windows line endings for the `.bat` files. A check in `tests/run_checks.py` makes sure these protections stay in place.

Use a **private** repository: it is an internal company system. Never put passwords or access tokens into any file of the project.

**First upload** (Command Prompt, in the project folder):

```
git init -b main
git add -A
git status
git commit -m "Recruitment Tracker v1.0"
git remote add origin https://github.com/<your-user>/<your-repo>.git
git push -u origin main
```
Look at `git status` before committing: there must be **no** `data\`, `venv\` or `.env` in the list.

**Every later update, with a Pull Request** (recommended, so nothing is merged unseen):

```
git checkout main
git pull
git checkout -b update-2026-12-01
(copy the new files into the folder: unzip the update or full zip over it, keep the .git folder)
git add -A
git status
git commit -m "Short description of the update"
git push -u origin update-2026-12-01
```
Then on GitHub press **Compare & pull request**, read **Files changed**, press **Merge pull request** and **Delete branch**. Back on your PC: `git checkout main` and `git pull`.

If GitHub reports a **conflict**, someone changed the same lines on GitHub: open the PR, press **Resolve conflicts**, keep the right lines, then merge.

## 6. Build plan (one page at a time)

| Step | Page | Status |
|---|---|---|
| 1 | Dashboard | Confirmed |
| 2 | Candidates list (all 15 fields, search, filters, sorting, paging) | Confirmed |
| 3 | Add candidate, Import, Export, Template (CSV / XLSX / XLS), + button, Referred By, **Candidate documents** (details page) | Confirmed |
| 4 | Edit candidate, delete candidate (with its documents), Actions menu, quick status change, full-width pages | Confirmed |
| 5 | Interviews (Agenda + Calendar, quick Update) | Confirmed |
| 6 | Master Lists (departments, positions, education, sources, interviewers, referring employees) | Complete |
| 7 | Reports (periods, filters, funnel, chart, sortable grouped table, export, print) | Complete |
| 8 | Settings (portal name, team name, default theme, rows per page; data overview and backup; system facts) | Built, waiting for confirmation |
| 9 | Database phase: SQL Server connection | Later |

After you confirm a page, its link in the left menu is switched on (`templates/partials/_sidebar.html`) and we start the next page.

## 7. How to find and edit code

Every code section is wrapped like this:

```
#-------------- Start Code for <what this code does> -----------------
...code...
#-------------- End of the code ------------------------------
```

(CSS uses `/* ... */`, HTML uses `<!-- ... -->`, JavaScript uses `//`.)
Search the file for **"Start Code for"** to list all sections.

Quick guide for common edits:

| I want to... | Edit this |
|---|---|
| Change the first demo candidates | `tracker/dummy_data.py` -> `_RAW_ROWS` (then run `tools/reset_demo_data.py`) |
| Change Interviews ranges, rows per page or what counts as 'needs update' | `RANGES`, `PAGE_SIZE`, `_matches()` in `tracker/interviews.py` |
| Manage one more dropdown list on the Master Lists page | `OPTION_FIELDS` in `tracker/candidate_rules.py`, then `MASTER_LISTS` and `TABS` in `tracker/masters.py` |
| Change the standard values of the Settings page | `DEFAULTS` in `tracker/app_settings.py` |
| Add a check for a new feature | a new `check_...` function in `tests/run_checks.py` and one line in `SECTIONS` |
| Add a grouping or a column to the Reports table | `GROUPS` / `METRIC_HEADINGS` / `metrics()` in `tracker/reports.py` and the table in `templates/tracker/reports.html` |
| Change the Actions menu items or the quick status choices | `#row-menu` in `templates/tracker/candidates.html`, `STATUS_FIELDS` in `tracker/candidate_rules.py` |
| Change a field rule (phone, dates, CTC, allowed values) | `tracker/candidate_rules.py` (Add form and Import both follow it) |
| Change when Referred By is required | `REFERRAL_SOURCE` and the "Referred by" block in `clean_candidate()` in `tracker/candidate_rules.py` |
| Change document types or allowed file types | `DOCUMENT_TYPES` / `ALLOWED_TYPES` in `tracker/documents.py` (and the checks in `_looks_like`) |
| Give another dropdown a + button | `OPTION_FIELDS` in `tracker/candidate_rules.py`, then use `partials/_option_field.html` in the form |
| Rename a column in Export / Template | `FILE_COLUMNS` in `tracker/candidate_rules.py` |
| Change a colour | `static/css/themes.css` |
| Change the Dashboard layout | `templates/tracker/dashboard.html` and `static/css/dashboard.css` |
| Change a number or chart calculation | `tracker/services.py` |
| Add a menu item | `templates/partials/_sidebar.html` |
| Add / hide a Candidates column | `LIST_COLUMNS` in `tracker/services.py` and the matching cell in `templates/tracker/candidates.html` |
| Add a Candidates filter | `FILTER_FIELDS` in `tracker/services.py` (dropdown appears automatically) |
| Change rows per page | `PAGE_SIZE` in `tracker/services.py` |

## 8. Moving to SQL Server later

The `DATABASES` block in `config/settings.py` is empty on purpose. In the database phase we will:
1. Install an SQL Server ODBC driver on the server PC and the packages `mssql-django` and `pyodbc` (check version compatibility with Django at that time).
2. Create models for the candidate fields above and replace the functions in `tracker/data_store.py` (`get_candidates`, `add_candidates`, `existing_keys`) with database queries. The dictionary keys stay the same, so pages, Import and Export keep working. `data/candidates.json` can be imported into SQL Server first (or exported with the Export button).
3. Add login / user roles (HR user, HR manager) if required.

## 9. Keeping the changelog

After any change, run:

```
python tools/changelog_add.py Added "Short description"
```

Types: `Added`, `Changed`, `Fixed`, `Removed`. The date and time are filled in automatically.
