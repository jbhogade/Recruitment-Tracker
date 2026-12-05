# CHANGELOG - Recruitment Tracker

Every add / change / fix / removal in this project is recorded here with date and time (newest first).
Types: **Added**, **Changed**, **Fixed**, **Removed**.

Tip: add a line automatically (time is filled in for you):

```
python tools/changelog_add.py Added "Candidates page created"
```

## Entries

| Format | `- **YYYY-MM-DD HH:MM** \| **Type** \| What happened` |
|---|---|

<!-- NEW ENTRIES GO BELOW THIS LINE (newest first) -->
- **2026-12-05 06:51** | **Added** | Published to GitHub (jbhogade/Recruitment-Tracker): branch update-2026-11-29 pushed, Pull Request #1 created and merged (merge commit cc9975b); main now holds the v1.0 program (79 files) and passes the self-check as a fresh clone; data/ and __pycache__ untracked
- **2026-12-02 07:59** | **Added** | README.md section 5h (GitHub): first upload and later updates with a Pull Request; tests/run_checks.py checks the GitHub protections (also with real Git when it is installed)
- **2026-12-02 07:59** | **Added** | .gitignore and .gitattributes: candidate data, documents, backups, virtual environment, zips and .env files can never be uploaded to GitHub; Windows line endings kept for the .bat files
- **2026-11-30 06:41** | **Changed** | README.md and CLAUDE.md updated (second recheck notes, working-environment rule); open decisions listed: Office / Location field, interview time, login, dependent Position dropdown
- **2026-11-30 06:41** | **Added** | tests/run_checks.py now also checks: comment blocks in every file, Windows line endings, theme contrast, old-browser fallbacks, documentation of every module / tool / page, the Dashboard alert strip and the backup / restore / reset tools (241 checks)
- **2026-11-30 06:41** | **Changed** | Code hygiene: removed an unused import (masters.py) and a duplicate import (services.py)
- **2026-11-30 06:41** | **Fixed** | tools/reset_demo_data.py ignored the RT_DATA_DIR setting and left app_settings.json behind; now it follows RT_DATA_DIR like the other tools and removes the settings file too
- **2026-11-30 06:41** | **Changed** | Older browsers: plain-colour fallbacks for color-mix() and a submit() fallback for requestSubmit() (static/css/base.css, static/js/*.js); batch files saved with Windows line endings (run_server.bat, run_server_network.bat)
- **2026-11-30 06:41** | **Added** | Dashboard alert strip: interviews past their date but still Scheduled, and interviewed candidates still waiting for a decision, each with a link to the matching Interviews list (tracker/services.py, dashboard.html, dashboard.css)
- **2026-11-30 06:41** | **Fixed** | Status chips (Pending / Selected / Joined / Rejected) were hard to read in the Grey, Lite and Blue themes (contrast below 4.5:1); the status colours of those themes were adjusted so all five themes are readable (static/css/themes.css)
- **2026-11-16 19:44** | **Changed** | README.md (sections 5f Settings, 5g Checking the portal) and CLAUDE.md updated; working files restored from the last delivered package after an environment reset, Reports sorting / chart redone
- **2026-11-16 19:44** | **Fixed** | Settings overview showed '0 bytes' on a brand-new install and large sizes in MB instead of GB (tracker/system_info.py, documents.human_size)
- **2026-11-16 19:44** | **Added** | tests/run_checks.py: self-check of the whole portal on a temporary copy of the data (about 220 checks); run it after every update
- **2026-11-16 19:44** | **Changed** | Menu logo letters, portal name, team name and default theme now come from the Settings page; printed reports show the team name; Candidates list uses the standard rows per page (context_processors.py, base.html, _sidebar.html, services.py)
- **2026-11-16 19:44** | **Added** | Settings page (step 8): portal name, team name, default theme and standard rows per page (saved in data/app_settings.json); saved-data overview with Download full backup (zip); read-only system facts: versions, time zone, debug mode, limits (tracker/app_settings.py, system_info.py, settings.html, settings.css, settings.js)
- **2026-11-16 19:44** | **Added** | Reports: every column heading sorts (click again to reverse; months sort by time; the sort is kept when the period or filters change and is used by the export) and a bar chart of Candidates and Joined for up to 12 rows; key-number tiles laid out in one row of 8 on wide screens (tracker/reports.py, reports.html, reports.css)
- **2026-11-06 10:24** | **Changed** | Left menu: Reports switched on, Departments renamed Master Lists; README.md and CLAUDE.md updated
- **2026-11-06 10:24** | **Fixed** | Master Lists: opening Manage on a protected name caused a JavaScript error (nothing to focus); guarded (static/js/masters.js)
- **2026-11-06 10:24** | **Added** | Reports page /reports/ (step 7): period (this month ... custom dates), department and source filters, key numbers with selection and join rate, hiring funnel, one table grouped by department / position / source / interviewer / referring employee / month with a Total row, export as CSV / XLSX / XLS, print layout (tracker/reports.py, templates/tracker/reports.html, static/css/reports.css, static/js/reports.js)
- **2026-11-06 10:24** | **Added** | Candidates list: Education filter and Interview date from / to range (also used by Export); wrong dates are ignored (tracker/services.py, candidates.html)
- **2026-11-06 10:24** | **Changed** | Employee Referral is a protected source: it cannot be renamed, merged away, merged into or deleted, because the Referred By rule depends on it (tracker/data_store.py)
- **2026-11-06 10:24** | **Added** | Master Lists completed: tabs for Education, Reference / Source, Interviewers and Referring employees next to Departments & Positions; add, rename, merge and delete work for all six lists; sort (name / most / fewest), show unused only, search box, Unused tag; page and menu renamed to Master Lists (tracker/masters.py, templates/tracker/departments.html, masters.css, masters.js)
- **2026-11-03 16:38** | **Changed** | README.md folder list rewritten from the real files; new section 'Backups, safety and settings'; CLAUDE.md project map and audit notes updated
- **2026-11-03 16:38** | **Changed** | Dashboard: candidate names link to their details; department, source and fresher / experienced bars open the filtered Candidates list
- **2026-11-03 16:38** | **Added** | Candidates list: 'Rows per page' choice (15 / 25 / 50 / 100)
- **2026-11-03 16:38** | **Added** | Add candidate: 'Save and add another' button (saves and opens an empty form with a message)
- **2026-11-03 16:38** | **Changed** | run_server.bat: checks Python is installed, local or network mode, port setting, shows this PC's IP addresses; new run_server_network.bat (port 8012)
- **2026-11-03 16:38** | **Added** | Friendly 404, 500 and 'form expired' pages and a built-in favicon (no /favicon.ico request) (templates/404.html, 500.html, 403_csrf.html, base.html)
- **2026-11-03 16:38** | **Added** | Settings without editing code: RT_DEBUG=0 (friendly error pages), RT_DATA_DIR (data outside the project), RT_SECRET_KEY; CSS / JS still served when debug is off (config/settings.py, config/urls.py)
- **2026-11-03 16:38** | **Fixed** | A damaged or empty candidates.json crashed every page with a technical error; now a help page (HTTP 503) explains how to restore, and the file is never overwritten (tracker/middleware.py, templates/tracker/data_error.html)
- **2026-11-03 16:38** | **Added** | tools/backup_data.py (one zip with candidates, choices and all documents) and tools/restore_backup.py (restore candidates.json from a daily copy, keeps the damaged file)
- **2026-11-03 16:38** | **Added** | Automatic daily safety copies of candidates.json, options.json and documents.json in data/backups/ (14 days kept) (tracker/backups.py)
- **2026-10-31 10:20** | **Changed** | README.md and CLAUDE.md updated for the Departments & Positions page
- **2026-10-31 10:20** | **Fixed** | Buttons marked hidden were still shown when JavaScript is off (the .btn style overrode the hidden attribute); .btn[hidden] now stays hidden everywhere
- **2026-10-31 10:20** | **Fixed** | A screen-reader-only label in a far-right table column made pages scroll sideways on small screens (Departments page, and the documents table on the details page); .visually-hidden moved to base.css with left:0 and .table-wrap made position:relative
- **2026-10-31 10:20** | **Added** | data_store.rename_option_value / merge_option_values / delete_option_value (work for every dropdown list); Position filter on the Candidates list
- **2026-10-31 10:20** | **Added** | Departments & Positions master page /departments/: every department and position with candidates, in-process and joined counts and where it is used; Add, Rename (updates all candidates), Merge into another name, Delete unused; confirmations; menu link switched on (tracker/masters.py, templates/tracker/departments.html, static/css/masters.css, static/js/masters.js, tracker/views.py master_*)
- **2026-10-28 11:55** | **Changed** | CLAUDE.md: width rule for all pages documented (test new pages at 1920, 1366 and 390 px)
- **2026-10-28 11:55** | **Changed** | Wide screens (1500 px and more): Add / Edit form and the details / delete pages use 4 columns, Dashboard monthly bars and pipeline bar are larger (forms.css, detail.css, dashboard.css)
- **2026-10-28 11:55** | **Changed** | Page width: ALL pages now use the full screen width with the same side space (before, only the Candidates page did; the other pages stopped at 1280 px and left a blank strip on the right on large screens) (static/css/base.css, templates/base.html, candidates.html)
- **2026-10-28 00:07** | **Changed** | README.md and CLAUDE.md updated for the Actions menu and wide list
- **2026-10-28 00:07** | **Added** | Quick status change POST /candidates/<Sr. No.>/status/: only Interview Status or Final Status, checked against the allowed lists, returns to the same list with a message (tracker/views.py candidate_status, candidate_rules.clean_status_value)
- **2026-10-28 00:07** | **Added** | Actions button at the end of every row: View details, Edit candidate, Documents, quick Interview Status and Final Status change (one click, current status ticked), Delete candidate; one shared menu placed on screen by JavaScript, keyboard support, plain links when JavaScript is off (candidates.html, candidates.js, candidates.css)
- **2026-10-28 00:07** | **Changed** | Candidates list uses the full screen width (other pages unchanged), roomier rows, Actions column stays visible at the right while the table scrolls sideways (base.html body_class block, base.css, candidates.css)
- **2026-10-27 15:57** | **Changed** | Delete button colours readable in all themes; shared button styles moved to base.css; README, CLAUDE.md updated (steps 3 and 5 confirmed, step 4 built)
- **2026-10-27 15:57** | **Changed** | Sr. No. is never reused after a delete: candidates.json now keeps next_sr_no (older files are handled)
- **2026-10-27 15:57** | **Added** | Actions column (Edit / Delete) on the Candidates list; Edit candidate and Delete candidate buttons on the details page
- **2026-10-27 15:57** | **Added** | Delete candidate /candidates/<Sr. No.>/delete/: confirmation page lists the candidate and its documents; only the red button deletes; removes the candidate AND all its documents (files, folder, list entries) (candidate_delete.html, data_store.delete_candidate, documents.delete_all_for_candidate)
- **2026-10-27 15:57** | **Added** | Edit candidate page /candidates/<Sr. No.>/edit/: the Add form pre-filled with the same rules and (+) dropdowns; refuses to overwrite changes made by someone else in the meantime (hidden version check); old records missing a required value can be fixed here (tracker/views.py, candidate_form.html, data_store.record_version)
- **2026-10-27 09:35** | **Changed** | README, CLAUDE.md updated for the Interviews page; build plan: Edit / delete candidate still planned
- **2026-10-27 09:35** | **Changed** | Left menu: Interviews switched on; Dashboard 'Upcoming interviews' panel got a 'View all interviews' link
- **2026-10-27 09:35** | **Added** | Quick Update of one interview from the Interviews page: interview date, interview status, interviewer and final status; refuses a date where the same contact already has an interview; returns to the same filtered page (tracker/views.py interview_update, candidate_rules.clean_interview_update, data_store.update_candidate)
- **2026-10-27 09:35** | **Added** | Interviews page /interviews/: key numbers (Today, Next 7 days, Need an update, Awaiting decision), Agenda view grouped by day with range buttons and counts, Calendar view (month, Monday first), filters for interviewer / department / interview status (tracker/interviews.py, templates/tracker/interviews.html, static/css/interviews.css, static/js/interviews.js)
- **2026-10-26 16:43** | **Changed** | CLAUDE.md: recorded the planned document folder layout for the SQL Server phase (Candidate Documents / Candidate Name / dd-mmmm-yyyy_hh-mm-ss) with questions to confirm first; nothing built, no code changed
- **2026-10-26 16:30** | **Changed** | tools/reset_demo_data.py also deletes documents.json, uploaded documents, staging and notice files; README, CLAUDE.md updated (privacy note: no login yet)
- **2026-10-26 16:30** | **Changed** | Candidates list: candidate names link to the details page; new Documents column (count, sortable) (candidates.html, services.py)
- **2026-10-26 16:30** | **Added** | tracker/notices.py: one-time messages after uploads (kept in data/notices/, only a token in the address)
- **2026-10-26 16:30** | **Added** | Candidate details page /candidates/<Sr. No.>/ : all fields, documents table with View (PDF / images), Download and Delete (asks first), and Add documents (templates/tracker/candidate_detail.html, static/css/detail.css, tracker/views.py)
- **2026-10-26 16:30** | **Added** | Add candidate form: optional Documents section with several rows (type, name, file) and '+ Add another document' (partials/_document_rows.html, static/js/documents.js); a rejected file never loses the typed candidate data
- **2026-10-26 16:30** | **Added** | Candidate documents: several documents per candidate (CV / Resume, 10th, 12th, Graduation, Post-Graduation, Other); only PDF, images (JPG, PNG, GIF, BMP, WEBP, TIF) and Word (DOC, DOCX); files are checked by content, max 10 MB each (tracker/documents.py, config/settings.py)
- **2026-10-26 10:46** | **Changed** | CLAUDE.md, README.md updated for the Referred By field
- **2026-10-26 10:46** | **Fixed** | Candidates table stretched the whole page sideways instead of scrolling inside its panel (caused by an earlier menu fix); added .content > * { min-width: 0 } in static/css/base.css
- **2026-10-26 10:46** | **Changed** | Demo data: 'Employee Referral' candidates get fake employee names (dummy_data.py); records saved earlier without the field load as blank; Employee Referral is always offered in the Source dropdown (data_store.py)
- **2026-10-26 10:46** | **Added** | Referred By (Employee) column in the Candidates table, search and a new filter, and in Export, Template (with instructions) and Import; Import maps typed names to existing employees and reports Employee Referral rows without a name (services.py, import_export.py, candidates.html)
- **2026-10-26 10:46** | **Added** | Referred By (Employee) field: when Reference / Source = Employee Referral the Add form shows a required 'Referred by (employee)' dropdown with a + button for new names; for other sources it is hidden and saved blank (candidate_form.html, option_adder.js, candidate_rules.py)
- **2026-10-26 10:34** | **Changed** | README.md folder structure now lists CLAUDE.md
- **2026-10-26 10:34** | **Added** | CLAUDE.md project guide: what the project is, stack, status of every step, decisions made, project map, coding conventions and the rule to update it (with CHANGELOG and README) after every change
- **2026-10-26 10:10** | **Changed** | tools/reset_demo_data.py now also removes data/options.json
- **2026-10-26 10:10** | **Changed** | Add candidate form: Education, Department, Position, Source and Interviewer changed from type-in boxes with suggestions to dropdowns; Fresher / Experienced and both Status fields stay fixed lists
- **2026-10-26 10:10** | **Added** | New choices are kept in data/options.json; duplicates in another spelling (BCA / B.C.A.) reuse the existing choice (tracker/data_store.py add_option / option_lists, tracker/candidate_rules.py OPTION_FIELDS)
- **2026-10-26 10:10** | **Added** | Plus (+) button beside Education, Department, Position, Reference / Source and Interviewer on the Add candidate form: type the missing value, press Add, it is saved, added to the dropdown and selected without leaving the page (templates/partials/_option_field.html, static/js/option_adder.js, static/css/forms.css, tracker/views.py option_add, tracker/urls.py)
- **2026-10-25 20:06** | **Fixed** | Duplicate check (same contact + same interview date) compared a text date with a real date and never matched; corrected in tracker/data_store.py before release
- **2026-10-25 20:06** | **Changed** | requirements.txt: added openpyxl, xlrd, xlwt (run pip install -r requirements.txt again); config/settings.py: DATA_DIR, MAX_UPLOAD_MB, MAX_IMPORT_ROWS; sidebar note reworded; README updated
- **2026-10-25 20:06** | **Changed** | Candidates page: 'Add candidate' button enabled; Import, Export and Template buttons added; green message after Add / Import; shared button and message styles moved to base.css
- **2026-10-25 20:06** | **Changed** | Dashboard and Candidates page now read from data_store (saved candidates) instead of the fixed dummy list; Expected CTC shows up to 2 decimals (tracker/services.py)
- **2026-10-25 20:06** | **Added** | tracker/data_store.py: candidates added or imported are saved in data/candidates.json (temporary, until SQL Server); tools/reset_demo_data.py restores fresh demo data; tracker/candidate_rules.py holds the field rules used by Add and Import
- **2026-10-25 20:06** | **Added** | Template button: empty import file in CSV / XLSX / XLS; Excel versions include an Instructions sheet, .xlsx also has drop-down lists
- **2026-10-25 20:06** | **Added** | Export button: CSV / XLSX / XLS download of all candidates matching the current search, filters and sorting; Excel formula protection for text cells (tracker/import_export.py, file_io.py)
- **2026-10-25 20:06** | **Added** | Import button and page: upload CSV / XLSX / XLS, file is checked first (preview + list of problem rows with row numbers), rows are saved only after pressing Import; duplicates and repeated rows skipped (tracker/import_export.py, candidates_import.html)
- **2026-10-25 20:06** | **Added** | Add candidate form (templates/tracker/candidate_form.html, static/css/forms.css): all Excel fields, type-ahead lists from saved data, errors shown beside each field, duplicate contact + date blocked
- **2026-10-25 14:27** | **Changed** | Candidates page shows the 'Add candidate' button disabled; Add / Edit form is planned as the next step
- **2026-10-25 14:27** | **Changed** | Dashboard: pipeline legend items now open the Candidates page filtered by that Final Status; 'View all candidates' link added to Recent candidates (dashboard.html, dashboard.css, base.css)
- **2026-10-25 14:27** | **Changed** | Left menu: Candidates link switched on (templates/partials/_sidebar.html)
- **2026-10-25 14:27** | **Added** | Candidates page (Build plan step 2): all 15 Excel columns, search, 7 dropdown filters, click-to-sort headers, 15 rows per page, fixed Sr. No. and Name columns while scrolling (templates/tracker/candidates.html, static/css/candidates.css, static/js/candidates.js, tracker/services.py, views.py, urls.py)
- **2026-10-25 14:27** | **Changed** | ALLOWED_HOSTS now auto-detects this PC's name and IP addresses, so the portal opens on any system without editing an IP (config/settings.py); extra hosts via RT_ALLOWED_HOSTS
- **2026-10-25 14:27** | **Changed** | Dashboard page confirmed after testing; Build plan step 1 closed
- **2026-10-25 12:58** | **Fixed** | Dashboard: "Employee Referral" label was cut off in the "By reference / source" list; label column widened (static/css/dashboard.css)
- **2026-10-25 12:58** | **Fixed** | Sidebar: a help comment contained a Django template tag, which crashed the page; comment reworded (templates/partials/_sidebar.html)
- **2026-10-25 12:58** | **Added** | v1.0 Step 1: Dashboard page (hiring pipeline, key numbers, upcoming interviews, interviews per month, department / source / fresher-experienced breakdown, recent candidates)
- **2026-10-25 12:58** | **Added** | 5 colour themes: Dark (default), Grey, Lite, Blue, Emerald; choice is remembered in the browser (static/css/themes.css, static/js/theme.js)
- **2026-10-25 12:58** | **Added** | 34 dummy candidate records based on the HR Excel fields (tracker/dummy_data.py); no database connected
- **2026-10-25 12:58** | **Added** | Project created: Django 5.2 project skeleton (config/ and tracker/ folders), README.md, CHANGELOG.md, requirements.txt, run_server.bat, tools/changelog_add.py
