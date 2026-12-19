# Recruitment Tracker (v1.0)

A Django web portal for the HR team to record and track recruitment: candidates, interviews, statuses and expected CTC.

**Current version: SQL Server storage and login.** Candidates, dropdown choices and the document list are kept in the SQL Server database `RecruitmentTracker-v1-0`; document files stay in `data/documents/`. The team signs in with an Admin, Operator (HR) or Viewer Only / Auditor account (stored as Admin / HR / Viewer). The old JSON storage (`data/candidates.json`) is still used only as an offline fallback for the self-check (`RT_DB_ENGINE=none`).

## 1. Prerequisites

| Need | Details |
|---|---|
| Python | 3.10 or newer (3.12 recommended). Download from python.org and tick **"Add python.exe to PATH"** during install. |
| pip | Comes with Python. |
| Web browser | Any modern Chrome / Edge / Firefox. |
| SQL Server | SQL Server 2019 or newer (Express is enough). Install with Windows authentication or a SQL login. |
| ODBC driver | **ODBC Driver 18 for SQL Server** on the PC that runs the portal (from Microsoft). |
| Code editor (optional) | VS Code with the "Python" and "Django" extensions. |

Check Python is ready: open Command Prompt and run `python --version`.

Browsers: current Chrome, Edge, Firefox or Safari. Very old browsers (before 2023) show plain colours instead of tinted ones but everything works.

Python packages (installed by `run_server.bat`, or by `pip install -r requirements.txt`): Django, openpyxl (.xlsx), xlrd (read .xls), xlwt (write .xls), mssql-django and pyodbc (SQL Server).

## 2. Setup and run (Windows)

**First time (SQL Server):** double-click `database\Setup-RecruitmentTracker-v1-0.bat`. It installs the packages, finds the SQL Server, creates the database, makes the tables and creates the first **Admin** login. It prints the Admin password once when `RT_ADMIN_PASSWORD` was not set: write it down.

**Every day:** double-click `run_server.bat` (only this PC can open it: <http://127.0.0.1:8000>) or `run_server_network.bat` (other office PCs can open it on port 8012; it shows this PC's IP address). Python is checked and the packages are installed automatically. Sign in with your account.

**Manual way** (Command Prompt, inside the project folder):

```
cd /d D:\Recruitment_Tracker_v1-0
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py runserver
```

Stop the server with `CTRL+C`.

**Database setup by hand** (when the `.bat` cannot be used):

```
python tools/create_database.py
python manage.py migrate
python manage.py initdb
```

`create_database.py` tries `localhost`, `.\SQLEXPRESS` and `(local)` and remembers the working server in `data/db_server.txt` (the password is never saved). Use `set RT_DB_SERVER=...` before the command to give another address. Add a team member on the **Users** page (Admin only), or with `python manage.py add_user priya --role HR` (Admin / HR / Viewer).

**Open on other HR PCs in the office network (optional):**
1. Start with `python manage.py runserver 0.0.0.0:8000` (or another port, e.g. `8012`).
2. Others open `http://<this-PC-IP>:8000`. Windows Firewall may ask for permission; allow Python / the port.
3. No IP address needs to be edited: `config/settings.py` detects this PC's name and IP addresses automatically at startup.
4. If HR opens the portal through some other name (a DNS alias), add it before starting: `set RT_ALLOWED_HOSTS=hr-portal,192.168.0.50` (Command Prompt).

## 3. Folder structure

```
Recruitment_Tracker_v1-0/
|-- .gitignore, .gitattributes  GitHub safety: keep data/ and secrets out of the repository, Windows endings for .bat
|-- .github/workflows/checks.yml  GitHub Actions: runs the self-check on every push / pull request
|-- manage.py                  Django command tool (run server, checks)
|-- run_server.bat             One-click start for Windows (this PC only); "run_server.bat network" = office network
|-- run_server_network.bat     One-click start for the office network (port 8012)
|-- requirements.txt           Python packages needed
|-- README.md                  This file
|-- CLAUDE.md                  Project guide: what it is, stack, decisions, status, rules (updated after every change)
|-- CHANGELOG.md               Every add / change / fix / removal with date and time
|-- database/                  SQL Server setup
|   |-- Setup-RecruitmentTracker-v1-0.bat  One-time database / tables / Admin setup
|   |-- RecruitmentTracker-v1-0.sql        Same database creation for a DBA (ssms / sqlcmd)
|-- config/                    Project-wide settings
|   |-- settings.py            Main configuration (SQL Server connection, login, RT_ environment settings)
|   |-- urls.py                Top-level address list
|   |-- wsgi.py, asgi.py       Entry points for a real web server (not used yet)
|-- tracker/                   The Recruitment Tracker app
|   |-- views.py               One function per page / download / button action
|   |-- urls.py                Page addresses (including login / logout)
|   |-- models.py              SQL Server tables: Candidate, Sequence, OptionValue, Document, UserProfile, LoginAttempt, AuditEntry, PortalLog
|   |-- migrations/            The migration that creates those tables
|   |-- data_store_sql.py      SQL Server storage (same functions as the JSON fallback)
|   |-- data_store.py          Chooses SQL Server or the JSON fallback (data/candidates.json)
|   |-- access.py              Admin / Operator (HR) / Viewer Only / Auditor permissions (stored as Admin / HR / Viewer)
|   |-- auth_views.py          Sign-in, sign-out and change-password pages
|   |-- login_guard.py         Wrong-password lockout (5 tries per username + IP, 15 minute wait)
|   |-- logging_utils.py       Rotating log file in the data folder (logs/portal.log)
|   |-- recovery.py           Recreates one Admin when no active Admin is left (random temporary password)
|   |-- signals.py             Gives every new login a role row
|   |-- services.py            Dashboard calculations; Candidates page search, filters, sorting, paging
|   |-- candidate_rules.py     Field rules + accepted column names (Add / Edit form and Import use the same rules)
|   |-- backups.py             Automatic daily safety copies of the JSON files (fallback)
|   |-- dummy_data.py          FAKE candidate records used to create the first demo data
|   |-- antivirus.py           Optional virus scan of uploaded documents (RT_AV_SCAN_CMD, RT_AV_SCAN_TIMEOUT, RT_AV_FAIL_OPEN)
|   |-- documents.py           Candidate documents: allowed file types, checks, storage (list in SQL Server)
|   |-- file_io.py             Reads / writes CSV, XLSX and XLS files
|   |-- import_export.py       Export, Template and Import checking logic
|   |-- interviews.py          Interviews page: ranges, filters, agenda and calendar
|   |-- masters.py             Master Lists page data (seven lists, tabs, sort, show)
|   |-- reports.py             Reports page: periods, filters, key numbers, funnel, grouped table, export rows
|   |-- users.py               Users page: list / add / edit logins (Admin only)
|   |-- profile.py             Own Profile: Full Name and optional password change
|   |-- audit.py               Activity trail: records who changed what, with old / new values
|   |-- log_report.py          Admin Report / Log Report: permanent activity log (PortalLog), search, filters, export
|   |-- notices.py             One-time messages shown after a redirect
|   |-- app_settings.py        The settings of the Settings page (portal name, team name, default theme, rows per page)
|   |-- system_info.py         Read-only facts shown on the Settings page
|   |-- sql_backup.py         SQL Server .bak backup button logic (Admin only)
|   |-- middleware.py          Login required; friendly data-file and database error pages
|   |-- context_processors.py  Theme list and role flags shared by all pages
|   |-- management/commands/   initdb (first Admin), ensure_admin (manual Admin recovery) and add_user (team accounts)
|-- templates/                 HTML pages
|   |-- base.html              Common page frame (menu + top bar)
|   |-- 404.html, 500.html, 403_csrf.html   Friendly "not found", "something went wrong", "form expired" pages
|   |-- partials/              _sidebar, _topbar, _option_field (dropdown with + button), _document_rows / _document_row (file upload rows)
|   |-- tracker/               dashboard, candidates, candidate_form (Add and Edit), candidate_detail, candidate_delete,
|                              candidates_bulk_delete (confirm several deletes), candidates_import, interviews, departments (Master Lists), reports, activity (Admin change history), log_report (Admin Report / Log Report), settings, data_error,
|                              login (sign-in page), password_change (old address, redirects to Profile), db_error (SQL Server not reachable),
|                              users (Admin logins list and add), user_form (edit one login), profile (own Full Name and password)
|-- static/
|   |-- css/                   themes.css (colours), base.css (shared), and one file per page type:
|   |                          dashboard, candidates, forms, detail, interviews, masters, reports, settings, login, users, profile, log_report
|   |-- js/                    theme.js (theme switcher), candidates.js (filters, menus, Actions menu, bulk selection), option_adder.js (+ button, Referred By),
|                              documents.js (document rows), interviews.js (Update form), masters.js (Manage rows, search), reports.js (custom dates, print), settings.js (reset theme)
|-- data/                      Created automatically. BACK UP THIS FOLDER (tools/backup_data.py)
|   |-- candidates.json, options.json, app_settings.json   JSON fallback data and the Settings page values
|   |-- documents.json, documents/<Sr. No.>/   document list (fallback) and the uploaded files
|   |-- db_server.txt          SQL Server address found by tools/create_database.py
|   |-- secret_key.txt         The portal's own random signing key (not a password)
|   |-- admin_recovery.txt     Temporary Admin password, created only by the recovery; deleted after the change and never put in a backup
|   |-- backups/               daily safety copies (JSON fallback) and database exports made by backup_data.py
|   |-- import_staging/, notices/          temporary files
|-- tests/
|   |-- run_checks.py          Self-check of the whole portal (see "Checking the portal" below)
|   |-- db_checks.py           Self-check of the SQL storage, login roles, activity trail and Admin Report (temporary SQLite)
|   |-- fake_av.sh             Fake antivirus scanner script used by the virus-scan checks (not part of the portal)
|-- tools/
    |-- changelog_add.py       Adds a timestamped line to CHANGELOG.md
    |-- create_database.py     Creates the SQL Server database and remembers its address
    |-- reset_demo_data.py     Deletes saved data and restores fresh demo data
    |-- backup_data.py         One zip file with all candidates, documents and a database export
    |-- restore_backup.py      Restores candidates from a JSON export or a daily safety copy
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

Sr. No., Candidate Name, Education, Department, Office / Location, Position, Fresher / Experienced, Contact No., Date of Interview, Interview Status, Interviewer Name, Reference/Source, Month & Year, Remark, Final Status, Expected CTC.

**Added fields:** **Office / Location** (optional, after Department; dropdown with the four offices Solapur, Pune, Mumbai HO and Virar) and **Referred By (Employee)** (right after Reference / Source). When Reference / Source is **Employee Referral**, HR must choose the employee who referred the candidate (dropdown with a + button for new names). For every other source it stays blank.

Allowed values used for now (to be confirmed with HR):
- **Interview Status:** Scheduled, Rescheduled, Completed, No Show
- **Final Status:** Pending, On Hold, Selected, Joined, Rejected
- **Expected CTC:** stored as lakh per annum (LPA), for example `3.6`

## 5a. Candidates page

- Uses the **full width of the screen**. Shows all Excel columns plus Office / Location, Referred By (employee), Documents and Actions. Sr. No. and Candidate Name stay at the left, and the **Actions** button stays at the right, while you scroll sideways.
- **Search** looks in name, contact, education, position, department, office, interviewer, source and remark.
- **Filters:** Department, Office / Location, Final status, Interview status, Fresher / Experienced, Reference / Source, Referred by (employee), Interviewer, Month & Year. They can be combined.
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

**Education, Department, Office / Location, Position, Reference / Source, Interviewer and Referred by (employee)** are dropdowns with a **+** button beside them. If the value you need is not in the list (for example B.C.A. under Education):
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
- **Privacy:** documents contain personal data. Only signed-in accounts can open them; use a Viewer account for people who may look but not change. Still restrict the PC / port with Windows Firewall to the office network.

Import rules:
- Row 1 must contain the column headings. Required columns: Candidate Name, Department, Position, Fresher / Experienced, Contact No., Date of Interview, Expected CTC. Office / Location (`Office`, `Location` or `Branch`) and the other columns are optional. Heading spelling is flexible ("Mobile", "Dept", "Designation", "Remarks" also work). Unknown columns are ignored.
- Sr. No. and Month & Year in the file are ignored; the portal calculates them. A file exported from this portal can be imported again.
- Contact: 10-digit mobile number (+91 and spaces accepted). Dates are read day first: 25-Oct-2026 or 25/10/2026. Expected CTC is in lakh per annum (`3.5`, `3.5 LPA` and `2,5` all work).
- Blank Interview Status = Scheduled, blank Final Status = Pending, blank Interviewer = Not assigned, blank Source = Not specified.
- If Reference / Source is **Employee Referral**, the column **Referred By (Employee)** must be filled in; otherwise the row is reported. For other sources the column is ignored. Names are matched to existing employees ("anil  pawar" becomes "Anil Pawar"). Files without this column still work, except for Employee Referral rows.
- A row is skipped (and reported) if the same contact number already has an interview on the same date, or if it is repeated inside the file.
- Limits: 5 MB and 2000 rows per file (change `MAX_UPLOAD_MB` / `MAX_IMPORT_ROWS` in `config/settings.py`).
- Text starting with `=`, `+`, `-` or `@` is written to export files with a leading apostrophe so Excel cannot run it as a formula; Import removes the apostrophe again.

### Where saved data lives

Candidates, dropdown choices and the document list are rows in the SQL Server database `RecruitmentTracker-v1-0` (tables `tracker_candidate`, `tracker_optionvalue`, `tracker_document`, `tracker_sequence`, `tracker_userprofile`). Uploaded files stay in `data/documents/<Sr. No.>/`. The portal keeps the file layout, so a document can still be opened without the database; the database holds its title, type and link.

`data/candidates.json` is used only with `RT_DB_ENGINE=none` (offline fallback and self-check). To start again with fresh demo data, run `python tools/reset_demo_data.py` (it clears the tables when SQL Server is configured). This deletes everything added or imported during testing, including the choices added with the + button and all uploaded documents.

### Edit and delete a candidate

- **Edit:** on the Candidates list use **Actions > Edit candidate**, or open the candidate's details page and press **Edit candidate**. The form is the Add form, filled in. Change anything except Sr. No. and press **Save changes**. Documents are managed on the details page.
- **Protection against overwriting:** if another HR user changes the same candidate (for example an interview update) while you have the form open, your save is refused with a message and your typed text stays on screen. Open the candidate again and repeat your change.
- **Delete:** **Actions > Delete candidate** (list) or **Delete candidate** (details page) opens a confirmation page that shows the candidate and every document that will be deleted. Only the red button **Yes, delete this candidate** deletes. **This cannot be undone** (back up the `data` folder regularly).
- **Bulk actions:** tick the boxes at the left of several rows (the heading box ticks every row on the page) and use the bar above the table: **Set interview status**, **Set final status** (Admin / HR) or **Delete selected** (Admin only, with a confirmation page listing the ticked candidates and their documents). The ticked rows stay ticked in the address (`?sel=...`), so a reload keeps them; unticked rows are never changed. A row that already has the chosen status is counted as "already" and not rewritten.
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

Menu: **Master Lists**. These are the lists behind the dropdowns of the Add / Edit candidate form. Use the tabs: **Departments & Positions**, **Education**, **Offices**, **Reference / Source**, **Interviewers**, **Referring employees**.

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

1. Choose the **period** (by interview date): All dates, This month, Last month, Last 30 days, This quarter, This year, or **Custom dates** (From / To). Optionally filter by **department**, **office** and **source**. The choices are in the web address, so a report can be bookmarked or sent as a link.
2. **Key numbers:** Candidates, Interviewed, Selected, Joined, Rejected, In process, **Selection rate** and **Join rate**, plus a **hiring funnel** (Candidates > Interviewed > Selected or joined > Joined).
3. **Compared with the previous period:** the same eight key numbers side by side with the same length of time just before the chosen period (same department, office and source filters), with the change (for example "+5" or "-4 pts"). Hidden for **All dates** and for a custom range without both dates. Example: on 18 Dec, *This month* (1–31 Dec) is compared with 31 Oct–30 Nov (31 days).
4. **Table with seven views** (tabs): by department, office, position, source, interviewer, referring employee, month. Columns: Candidates, Interviewed, No-show, Selected, Joined, Rejected, On hold, Pending, Selection rate, Join rate, Average expected CTC, with a **Total** row. Click a name (or Total) to see exactly those candidates in the Candidates list.
5. **Export** the table as **CSV, Excel (.xlsx) or Excel 97-2003 (.xls)** (with the Total row), or press **Print** for a clean paper / PDF version without menu and buttons.

How the numbers are counted: *Interviewed* = Interview Status Completed. *Selected, Joined, Rejected, On hold, Pending* = Final Status. *Selection rate* = (Selected + Joined) / (Selected + Joined + Rejected). *Join rate* = Joined / (Selected + Joined). A dash means there is nothing to divide yet. The report by referring employee counts only candidates that came through an employee referral.

### Optional virus scanning

- **Virus scan (optional):** set `RT_AV_SCAN_CMD` to an antivirus command that accepts the file path as its last argument (for example ClamAV `clamscan --no-summary` or Windows Defender `"C:\Program Files\Windows Defender\MpCmdRun.exe" -Scan -ScanType 3 -File`). Each uploaded document is scanned (on a temporary copy that keeps its original file name) before it is attached. Exit code 0 means clean; exit code 1 or a detection word in the output (for example "FOUND") means infected and the file is refused and never saved; any other exit code, a missing scanner or a timeout is a scanner error and the file is refused too. Without `RT_AV_SCAN_CMD` scanning is off. `RT_AV_SCAN_TIMEOUT` (seconds, default 30, allowed 5 to 120) sets the scanner time limit. `RT_AV_FAIL_OPEN=1` lets a file through when the scanner itself fails (infected files are still refused). The Settings page System facts show whether scanning is on, the command and the limit; infected / error refusals are written to the Activity trail and the portal log.

## 5d. Backups, safety and settings

**Backups (please read)**
- **SQL Server:** take a normal SQL Server backup of `RecruitmentTracker-v1-0` (SQL Server Management Studio > Databases > Tasks > Back Up, or a scheduled SQL Server job). The portal cannot replace that: the database is the main copy of the candidates.
- **SQL Database Backup panel (Settings):** under "Saved data and backup", a separate container **SQL Database Backup** gives an Admin the **Create SQL Server backup (.bak)** button. SQL Server writes a compressed backup to `SQL-DB-Backup` in the project folder (the folder is created if it is missing), named `Recruitment-Tracker-v1-0-<ddmmyyyy>-<hhmmss>.bak`. The SQL Server service account must be able to write to that folder; on a remote SQL Server the path must exist on that server. If SQL Server cannot write to the project folder (for example the project is under OneDrive or another folder the service account has no permission on), the portal retries the backup into the SQL Server instance's own default backup folder and moves the finished `.bak` into `SQL-DB-Backup`; if no file appears, the notice says whether SQL Server confirms the backup is on the SQL Server PC or that no file was written, and names the service account to give write access to. The folder is ignored by Git. The newest 14 portal `.bak` files are kept (`SQL_BACKUP_KEEP` in `config/settings.py`); after a new backup succeeds, older `Recruitment-Tracker-v1-0-*.bak` files are removed. Other files in that folder are never touched.
- **Full backup from the portal:** **Settings > Download full backup (zip)** (or `python tools/backup_data.py`) writes one zip with **all uploaded documents**, the portal settings and a JSON export of the database tables (`data/backups/candidates_export_<date>_<time>.json`). Copy it to another disk or PC regularly.
- **Restore with SQL Server:** stop the portal, restore the database in SQL Server Management Studio. Or run `python tools/restore_backup.py` and choose a `candidates_export_*.json`; type `YES` to confirm. It replaces the candidates, dropdown values and document rows from that export together (a snapshot made before this change has no dropdown / document data; v1 files still restore their candidates). Document rows are restored only when the file still exists in `data/documents/`; files on disk are never deleted and missing files are reported. Logins, settings and the activity trail stay as they are (use a SQL Server `.bak` for a full restore). Start the portal again.
- **Automatic daily copies (JSON fallback only):** with `RT_DB_ENGINE=none`, before the first change of each day the portal copies `candidates.json`, `options.json` and `documents.json` to `data/backups/` (newest 14 kept). `python tools/restore_backup.py` restores `candidates.json` from one of them, keeps the replaced file as `candidates.json.damaged`, and removes document-list rows of candidates that are no longer in the restored file (files on disk stay).
- **Damaged SQL Server / database down:** every page shows a help page with the setup steps instead of a technical error; nothing is saved while the database is unreachable. A damaged JSON fallback file is never overwritten.
- **Browser safety headers:** every page tells the browser not to guess file types (`X-Content-Type-Options: nosniff`), not to show the portal inside another website (`X-Frame-Options: DENY`) and not to pass the portal's address to other websites (`Referrer-Policy: same-origin`). The CSRF cookie is `HttpOnly`. These work over plain office HTTP and need no certificate. A damaged one-time message or staged import file is ignored instead of stopping the page.

**Settings you can change without editing code** (Command Prompt, before starting the server; `run_server.bat` has the same lines ready to enable):

| Setting | Example | What it does |
|---|---|---|
| `RT_DEBUG=0` | `set RT_DEBUG=0` | Hides technical error pages and shows friendly ones. Recommended for the HR team. Default: on (for the developer). |
| `RT_DATA_DIR` | `set RT_DATA_DIR=D:\RecruitmentData` | Keeps candidates, documents and backups outside the project folder. Use the same value for `tools/backup_data.py` and `tools/restore_backup.py`. |
| `RT_SECRET_KEY` | `set RT_SECRET_KEY=long-random-text` | Uses your own signing key. If it is not set, one long random key is created and kept in `data/secret_key.txt` (different on every install). |
| `RT_ALLOWED_HOSTS` | `set RT_ALLOWED_HOSTS=hr-portal` | Extra host names that may open the portal (own IP addresses are detected automatically). |
| `RT_DB_ENGINE` | `set RT_DB_ENGINE=sqlserver` | `sqlserver` (default), `sqlite` (self-check) or `none` (JSON fallback, no login). |
| `RT_DB_SERVER` | `set RT_DB_SERVER=.\SQLEXPRESS` | SQL Server address. If not set, the value saved by `tools/create_database.py` is used, else `localhost`. |
| `RT_DB_NAME` | `set RT_DB_NAME=RecruitmentTracker-v1-0` | Database name. |
| `RT_DB_USER` | `set RT_DB_USER=sa` | SQL login. Empty = the Windows account of the PC (Trusted_Connection). |
| `RT_DB_PASSWORD` | `set RT_DB_PASSWORD=...` | Password for `RT_DB_USER`; never saved in a file. |
| `RT_DB_DRIVER` | `set RT_DB_DRIVER=ODBC Driver 18 for SQL Server` | ODBC driver name. |
| `RT_AUTH` | `set RT_AUTH=0` | Turns login off (only for the offline JSON self-check; login is on by default with a database). |
| `RT_SESSION_HOURS` | `set RT_SESSION_HOURS=12` | Hours before a signed-in session ends (1 to 168; default 8). A closed browser ends it sooner. |

Limits (file size, rows per import, documents per candidate) are in `config/settings.py`; the portal name, team name, default theme and standard rows per page are on the Settings page.

**Also useful:** the **Dashboard** shows an alert strip when interviews are past their date but still Scheduled, or when interviewed candidates wait for a decision (each line opens the matching list); the Add candidate form has **Save and add another**; the Candidates list has **Rows per page** (15 / 25 / 50 / 100); names and bars on the Dashboard open the matching candidates.

## 5f. Settings page

Menu: **Settings**. Three parts:

1. **Portal** (the only part you can change here): **Portal name** (menu, browser tab), **Team or company name** (under the portal name and at the top of printed reports), **Default theme** (used on every PC where nobody has picked a theme yet; people who picked one keep their own; the button "Use the default theme in this browser" forgets your own pick), **Rows per page on the Candidates list** (the standard number; the list keeps its own choice too). Wrong values are explained and nothing is saved until all are correct.
2. **Saved data and backup:** where the data folder is, how many candidates, documents (and their size), names added with +, free disk space and the daily safety copies. **Download full backup (zip)** gives one file with everything (candidates, documents, settings, daily copies). It holds personal data, so keep it safe.
3. **Saved data and backup** lists storage, data folder, counts and sizes, with the **Download full backup (zip)** button. Below it, the **SQL Database Backup** container (Admin only, SQL Server mode) has **Create SQL Server backup (.bak)**: when SQL Server is in use it writes a compressed database backup to `SQL-DB-Backup` in the project folder; otherwise the container says it is not available.
4. **System** (read-only): portal version, Python / Django / Excel library versions, time zone and time, whether technical error pages are on (start with `set RT_DEBUG=0` for the HR team), the addresses the portal accepts, the database and login state, whether the optional virus scan is on (and its command / limit), and the limits (document size, import size ...), which are changed in `config/settings.py`.

Only an **Admin** can open Settings, download the zip backup or create the SQL Server `.bak`; HR and Viewer accounts cannot. The settings themselves are kept in `data/app_settings.json` (they are not candidate data).

## 5g. Checking the portal (self-check)

Run `python tests/run_checks.py` in the project folder (with the virtual environment active, as `run_server.bat` does). It tries every important feature on a **temporary copy** of the data (your real candidates are never touched) and prints PASS / FAIL for each check: pages, add / edit / delete, import / export / template in all three file types, documents, Marathi / Hindi text, master lists, interviews, reports (numbers compared with an independent count), settings, backups, damaged-file protection and error pages. At the end it shows `N checks, N passed, 0 FAILED` (330 checks at the time of writing).

The normal checks use the JSON fallback, so they need **no SQL Server**. Two further checks start `tests/db_checks.py` in a separate process with a **temporary SQLite database**: the whole SQL storage (candidate pages' data functions, Sr. No. never reused, options, documents, export / import / reset) and the login roles + activity trail + Admin Report (anonymous redirect, wrong password, Viewer read-only, HR edits but no Settings / Users / delete, Admin everything including the Users page, sign out, Admin recovery, forced password change, the `ensure_admin` command, the recorded changes, permanent `PortalLog` rows, download-only report and its CSV / XLSX / XLS export; 147 checks). This proves the database, login, activity and Admin Report code without a SQL Server on the test PC.
Options: `--quiet` (only failures and the summary), or a word to run one section, for example `python tests/run_checks.py reports`.
It also guards the rules from your first message: every code file must have matching `Start Code for ...` / `End of the code` comment blocks, batch files must keep Windows line endings, all five themes must stay readable, and README / CLAUDE.md must mention every module, tool and page. The tools `backup_data.py`, `restore_backup.py` and `reset_demo_data.py` are tested too.
Run it after every update and before the HR team starts using a new version.

The same command also runs automatically on GitHub (`.github/workflows/checks.yml`) for every push and Pull Request on Python 3.10, 3.11 and 3.12, so a broken rule or page is caught before an update is merged.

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

## 5i. Login, roles and the SQL Server database

**First setup:** run `database\Setup-RecruitmentTracker-v1-0.bat` once on the PC that will run the portal. It installs `mssql-django` / `pyodbc`, finds the SQL Server (tries `localhost`, `.\SQLEXPRESS`, `(local)`), creates the database `RecruitmentTracker-v1-0`, makes the tables and creates the first Admin login. Set `RT_ADMIN_USER` / `RT_ADMIN_PASSWORD` before running it to choose the name and password; otherwise a random password is printed once. The first sign-in asks for Full Name and a new password. Add `RT_SEED_DEMO=1` to also add the 34 demo candidates (not wanted for the real team).

**Accounts and roles** (a person signs in at `/login/`; every page needs a sign-in):

| Shown as | Stored as | Can do |
|---|---|---|
| **Admin** | `Admin` | Everything: all pages, add / edit / import, documents, master lists, **delete**, **Settings**, **Users**, **Admin Report**, full backup. |
| **Operator (HR)** | `HR` | Day-to-day work: add / edit / import candidates, quick status, interviews, documents, master lists. Cannot delete candidates or open Settings / Users. |
| **Viewer Only / Auditor** | `Viewer` | Read only: can open every page and document, but every change is refused and the buttons are hidden / a read-only note is shown. Reports export / print stay allowed. |

**Users page** (menu **Users**, Admin only): list every login (username, Full Name, role, Active / Off, last sign-in), add a login, and edit Full Name / role / Active / password. Full Name is required. A new or reset password must be changed at the next sign-in. The last active Admin cannot be switched Off or demoted; you cannot switch your own account Off. Accounts are not deleted from the page (Off is enough). The command `python manage.py add_user priya --role HR` still works if you prefer the command line.

**Activity** (menu **Activity**, Admin only): every recorded change, newest first, with who made it and when. Search by candidate, value or username, or show only one change type. Candidate add / edit / delete, quick status, interview update, documents, import, master lists, settings, logins and backups are recorded with the old and the new value. The candidate details page shows its own latest 30 changes under **Change history**. Activity is stored in the `AuditEntry` table and there is no automatic clean-up yet.

**Admin Report / Log Report** (menu **Admin Report**, `/admin-report/`, Admin only): a permanent record of every portal activity, kept in the `PortalLog` table: sign-in, sign-out, wrong password, sign-in lock, Admin recovery, Profile saved, every change mirrored from Activity, refused actions (wrong role) and Admin Report downloads. Each row shows when, username, role, IP address, category, activity, details (old / new values), target and candidate Sr. No. (a link only while that candidate exists - after deletion the number is plain text, so no dead link is left). Search and filter by category, activity and date range, then **Download report** as CSV / XLSX / XLS (all rows matching the filters, not only one page). The page is **read only**: there is no button or address to change, delete or clear the records, and the model itself refuses changes and deletes. A database problem while writing a log line is written to the portal log and never blocks the save.

The top bar shows your **Full Name** (click it for **Profile** at `/profile/`) and your role. On Profile you can change your Full Name and your own password. Role is not changed there. `/password-change/` redirects to Profile. For a forgotten **Admin** password, use `python manage.py ensure_admin --force`. Sign out with the **Sign out** button (a form post, so another website cannot sign people out).

**Wrong-password lock and session length:** after **5 wrong passwords** for the same username from the same PC, signing in waits **15 minutes** (the counters are in the `LoginAttempt` table, so restarting the portal does not reset them; a correct sign-in clears them, and other accounts are not affected). A session ends after **8 hours** or when the browser is closed, whichever comes first. Change the hours with `set RT_SESSION_HOURS=12` (1 to 168) before starting the portal.

**Admin recovery (no hidden accounts):** if every active Admin account is deleted from SQL Server, opening the sign-in page recreates **one** Admin with a random temporary password. The password is written to `data/admin_recovery.txt` (mode 600 / owner-only where the operating system supports it), never stored in the code, and the account must choose a new password after signing in. The same can be done by hand:

```
python manage.py ensure_admin
python manage.py ensure_admin --force --password "a strong new password"
```

The command does nothing while an active Admin exists, unless `--force` is given. The temporary file is deleted after the password change and is left out of every backup zip. There are no fixed-password or hidden default accounts.

**Database connection** is made from environment variables (password never saved): see the `RT_DB_*` rows in section 5d. Windows account (`RT_DB_USER` empty, the default) or a SQL login (`RT_DB_USER` + `RT_DB_PASSWORD`). The working server is remembered in `data/db_server.txt`; `RT_DB_SERVER` overrides it.

**If SQL Server is not reachable** every page shows a help page (`db_error.html`) with the steps: service running, database created, tables migrated, account allowed. No data is changed while the database is down. `python manage.py check` and `python manage.py migrate` show technical details for the developer.

**Login is on automatically when a database is configured.** `RT_AUTH=0` turns it off, but that also lets anyone who can reach the PC read personal documents: use it only for the offline self-check, never on the office network.

**Safety:** the database holds personal data. Keep the SQL Server backups running, use a private network / Windows Firewall, give each HR person their own account (do not share the Admin login), and switch Off an account that leaves (Users page). Errors and security warnings are written to `<data folder>/logs/portal.log` (5 MB, 5 old files kept), so a friendly error page still leaves the technical detail for the Admin. The log holds usernames and IP addresses of sign-in attempts; keep it with the rest of the data.

## 6. Build plan (one page at a time)

| Step | Page | Status |
|---|---|---|
| 1 | Dashboard | Confirmed |
| 2 | Candidates list (all 15 fields, search, filters, sorting, paging) | Confirmed |
| 3 | Add candidate, Import, Export, Template (CSV / XLSX / XLS), + button, Referred By, **Candidate documents** (details page) | Confirmed |
| 4 | Edit candidate, delete candidate (with its documents), Actions menu, quick status change, full-width pages | Confirmed |
| 5 | Interviews (Agenda + Calendar, quick Update) | Confirmed |
| 6 | Master Lists (departments, positions, education, offices, sources, interviewers, referring employees) | Complete |
| 7 | Reports (periods, filters, funnel, chart, sortable grouped table, export, print) | Complete |
| 8 | Settings (portal name, team name, default theme, rows per page; data overview and backup; system facts) | Complete (confirmed) |
| 9 | SQL Server storage, login and user roles (Admin / HR / Viewer), setup file | Code complete (run it once on the office SQL Server to confirm) |
| 10 | Users (Admin-only list / add / edit logins; roles shown as Admin, Operator (HR), Viewer Only / Auditor) | Code complete |
| 16 | Office / Location field (optional, after Department) on forms, list, import / export / template, reports and Master Lists | Code complete |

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
| Add a check for a new feature | a new `check_...` function in `tests/run_checks.py` and one line in `SECTIONS` (database / login checks go in `tests/db_checks.py`) |
| Change the database connection | the `Database (SQL Server)` block and `RT_DB_*` variables in `config/settings.py` |
| Add / change a role rule | `tracker/access.py` and the `@require_roles(...)` line above the view in `tracker/views.py` |
| Change the SQL Server tables | `tracker/models.py`, then `python manage.py makemigrations tracker` and `python manage.py migrate` |
| Add a team login | `python manage.py add_user <name> --role HR` (or Admin / Viewer) |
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

## 8. SQL Server notes for the developer

- **One place chooses the storage:** `config/settings.py` -> `RT_DB_ENGINE` (`sqlserver` default, `sqlite` self-check, `none` JSON fallback). `USE_SQL_STORAGE` and `AUTH_ENABLED` follow it.
- **Same functions, two stores:** `tracker/data_store.py` (JSON fallback) and `tracker/data_store_sql.py` (ORM). When a database is configured, `data_store.py` forwards every function to `data_store_sql.py`, so pages, Import / Export and the tools do not know which store is used. Keep the dictionary keys identical when changing one of them.
- **Tables:** `tracker/models.py` (Candidate, Sequence, OptionValue, Document, UserProfile, LoginAttempt, AuditEntry, PortalLog). Change a model, then `python manage.py makemigrations tracker` and `python manage.py migrate`. The `Sequence` row is locked with `select_for_update` so two people saving at the same moment cannot get the same Sr. No.; numbers are never reused.
- **Documents:** the file stays in `data/documents/<Sr. No.>/`; `tracker/documents.py` writes the list to the `tracker_document` table when a database is used (JSON `documents.json` otherwise).
- **Roles:** `tracker/access.py` (`role_of`, `can_edit`, `is_admin`, `require_roles`). Views that change data carry a decorator; templates use `can_edit` / `is_admin` from `tracker/context_processors.py`.
- **First Admin / team accounts:** `python manage.py initdb` and `python manage.py add_user`; both are safe to run again (the Admin command does not reset an existing password).
- **Bringing old JSON data in:** `data_store.export_snapshot()` / `import_snapshot()` keep Sr. No. values; `python tools/restore_backup.py` uses them. An earlier `data/candidates.json` can be imported the same way (export first, then run `python tools/restore_backup.py` after placing it in `data/backups/candidates_export_*.json`).
- **No database on the test PC:** run the self-check; it uses SQLite through the same ORM code. The real SQL Server test stays on the office PC.

## 9. Keeping the changelog

After any change, run:

```
python tools/changelog_add.py Added "Short description"
```

Types: `Added`, `Changed`, `Fixed`, `Removed`. The date and time are filled in automatically.
