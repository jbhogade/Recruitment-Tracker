# SQL Server Database Backup on Settings

Date: 2026-12-14 (panel moved and renamed 2026-12-19)
Status: approved in conversation

## Goal

Give an Admin one button on the Settings page that creates a compressed SQL Server
database backup (`.bak`) on the server PC, in a folder at the project root, with a
clear name. Keep the existing "Download full backup (zip)" exactly as it is.

## Decisions already made

- The option lives in its own **SQL Database Backup** container directly under the
  "Saved data and backup" panel of Settings (2026-12-19; earlier a fact row in System).
- Clicking shows an info message ("Creating a compressed SQL Server backup...") and
  then posts the form.
- The `.bak` is created by SQL Server itself, not by the portal writing a file.
- The zip button stays separate. The SQL backup creates **only** the `.bak`; it does
  not create or download a zip.
- Folder: `<project root>/SQL-DB-Backup/` (created if missing).
- File name: `Recruitment-Tracker-v1-0-<ddmmyyyy>-<hhmmss>.bak`.
- The feature is Admin only. The Settings page is already Admin only, and the new
  endpoint is POST + CSRF + `@require_roles("Admin")`.
- SQL Server must be the database. In the JSON fallback (`RT_DB_ENGINE=none`) the
  button is not shown; a note says SQL Server is not in use.

## Command

```
BACKUP DATABASE [RecruitmentTracker-v1-0]
TO DISK = N'<project root>/SQL-DB-Backup/Recruitment-Tracker-v1-0-<ddmmyyyy>-<hhmmss>.bak'
WITH COMPRESSION, CHECKSUM, STATS = 10;
```

- Database name and path are quoted safely (`[...]`, doubled `]`; `N'...'`, doubled `'`).
- `COMPRESSION` is requested. If the SQL Server edition refuses it, the backup is
  retried without `COMPRESSION` and the success notice says the file is uncompressed.
- `CHECKSUM` catches a damaged media page. `STATS = 10` lets the driver report progress.
- `INIT` is **not** used, so an existing backup file is never overwritten. The
  timestamp in the name prevents collisions.
- The folder is created if missing.

## Permissions and errors

- SQL Server writes the file, so the SQL Server service account needs write access to
  `<project root>/SQL-DB-Backup/`. On a remote SQL Server the path must be a
  local path on that server.
- After the command the portal checks that the file exists and is not empty.
- Every pyodbc result set is stepped through (`nextset()`), so a real SQL Server error
  is never hidden behind a reported success.
- If SQL Server refuses to write into the project folder (for example the project is
  under OneDrive, where the SQL Server service account has no permission), the portal
  retries the backup into the SQL Server instance's default backup folder
  (`SERVERPROPERTY('InstanceDefaultBackupPath')`) with the same file name and moves
  the finished `.bak` into `SQL-DB-Backup/`.
- When no file appears, the portal asks `msdb.dbo.backupset` whether SQL Server wrote
  the backup: the notice says the file is on the SQL Server PC (not on this PC), or
  that no backup file was written. It names the SQL Server service account
  (`sys.dm_server_services`) and SQL login (`SUSER_SNAME()`) to give write access to.
- Failures return to Settings with a one-time problem notice naming the folder and
  the likely cause (service account permission; remote server path). No partial file
  is treated as success.
- Success returns a one-time notice with the saved path and size.

## Settings page

- Own panel **SQL Database Backup**, under "Saved data and backup":
  - SQL Server mode: **Create SQL Server backup (.bak)** button, plus a hint with the
    folder and file name pattern.
  - JSON fallback: "Not available: the portal is not using SQL Server."
- Small JavaScript shows "Creating a compressed SQL Server backup..." after the
  button is pressed. Without JavaScript the form still posts.

## Files

- `tracker/sql_backup.py` — folder, file name, SQL text, run and verify
- `tracker/views.py` — `settings_sql_backup` (Admin only, POST)
- `tracker/urls.py` — `/settings/sql-backup/`
- `tracker/system_info.py` — availability and folder facts for the page
- `templates/tracker/settings.html` — System row and hint
- `static/js/settings.js` — info message on submit
- `static/css/settings.css` — small style for the row if needed
- `.gitignore` — `SQL-DB-Backup/`
- `tests/run_checks.py`, `tests/db_checks.py` — filename, SQL text, Admin rule,
  JSON-mode hidden state, success and failure notices
- `README.md`, `CLAUDE.md`, `CHANGELOG.md`

## Testing

- No real SQL Server in the build environment. Unit checks cover the file name
  pattern and the generated SQL text.
- The auth checks (temporary SQLite) cover: Operator (HR) cannot call the endpoint;
  Admin on a non-SQL Server engine gets the friendly "not available" notice; a
  stubbed successful backup shows the saved path; a stubbed failure shows the error
  notice.
- The real `BACKUP DATABASE` must be tried once on the office SQL Server.

## Out of scope

- Choosing a different folder from the page.
- A restore button or downloading the `.bak` through the browser.
- Scheduled backups (use a SQL Server job).
- Deleting old `.bak` files automatically.
