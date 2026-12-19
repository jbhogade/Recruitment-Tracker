# ==========================================================================
# File : tracker/sql_backup.py
# What : Creates one compressed SQL Server database backup (.bak) when an Admin
#        clicks the button in the SQL Database Backup panel on Settings.
#        SQL Server writes the file itself into
#            <project root>/SQL-DB-Backup/
#        with the name
#            Recruitment-Tracker-v1-0-<ddmmyyyy>-<hhmmss>.bak
#        Only works when the database is really SQL Server (not the JSON fallback).
# ==========================================================================

#-------------- Start Code for Imports and names -----------------
import re
import shutil
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.db import connections
from django.db.utils import DatabaseError

BACKUP_FOLDER_NAME = "SQL-DB-Backup"
BACKUP_FILE_PREFIX = "Recruitment-Tracker-v1-0"
DEFAULT_KEEP = 14
_NAME_RE = re.compile(r"^Recruitment-Tracker-v1-0-(\d{8}-\d{6})\.bak$")


class BackupError(Exception):
    """A readable problem for the Settings page (never a technical crash)."""
#-------------- End of the code ------------------------------


#-------------- Start Code for Where SQL Server really writes -----------------
def _sql_query_one(sql):
    """Run a small SELECT through pyodbc. Returns (worked, first row or None).
    Uses the same connection as the portal; a problem returns (False, None) so the
    caller can fall back to the configured server name (a probe never blocks a backup)."""
    try:
        with connections["default"].cursor() as cursor:
            cursor.execute(sql)
            row = cursor.fetchone()
        return True, row
    except Exception:                                    # probe only: never stop the backup
        return False, None


def _backup_done_on_server(sql):
    """Ask SQL Server whether the backup file was really written (msdb.dbo.backupset).
    Returns True / False, or None when the answer is not available (no permission,
    old SQL Server, test database). Works for a local and for a remote SQL Server."""
    name = Path(sql.split("TO DISK = N'", 1)[1].split("'", 1)[0]).name if "TO DISK = N'" in sql else ""
    if not name:
        return None
    safe = name.replace("'", "''")
    worked, row = _sql_query_one(
        "SELECT TOP (1) type FROM msdb.dbo.backupset "
        f"WHERE database_name = DB_NAME() AND physical_device_name LIKE N'%{safe}' "
        "AND backup_finish_date >= DATEADD(minute, -2, GETDATE()) "
        "ORDER BY backup_finish_date DESC")
    if not worked:
        return None                                    # no access to the backup history
    if not row or row[0] is None:
        return False                                   # the table answered, but no fresh row
    # type 'D' = full database backup (what BACKUP DATABASE writes). Any other type
    # (for example a log backup that contains the same name) is not what we asked for.
    return str(row[0]).strip().upper() == "D"


def _service_account():
    """The Windows account the SQL Server service runs as (may be empty: needs
    VIEW SERVER STATE, which a normal login may not have)."""
    worked, row = _sql_query_one(
        "SELECT TOP (1) service_account FROM sys.dm_server_services "
        "WHERE servicename LIKE N'SQL Server (%'")
    if worked and row and row[0]:
        return str(row[0]).strip()
    return ""


def _write_access_hint():
    """Who to give write access to the backup folder (the SQL Server service account
    and the SQL login the portal uses)."""
    account = _service_account()
    worked, row = _sql_query_one("SELECT SUSER_SNAME()")
    login = str(row[0]).strip() if worked and row and row[0] else ""
    if account and login:
        return (f" SQL Server runs as '{account}' and the portal signs in as '{login}'; "
                "give that Windows account write access to the folder.")
    if account:
        return f" SQL Server runs as '{account}'; give that Windows account write access to the folder."
    if login:
        return (f" The portal signs in to SQL Server as '{login}'. SQL Server writes the file as "
                "its own service account (usually 'NT SERVICE\\MSSQLSERVER', or "
                "'NT SERVICE\\MSSQL$SQLEXPRESS' for Express); give that account write access to the folder.")
    return ""


def _default_backup_dir():
    """The SQL Server instance's own default backup folder (writable by the service
    account), used as a fallback when the project folder cannot be written by it."""
    worked, row = _sql_query_one("SELECT CAST(SERVERPROPERTY('InstanceDefaultBackupPath') AS NVARCHAR(4000))")
    if not worked or not row or not row[0]:
        return None
    text = str(row[0]).strip()
    return Path(text) if text else None


def _file_ok(path):
    """The backup file exists and is not empty."""
    try:
        return path.is_file() and path.stat().st_size > 0
    except OSError:
        return False


def _is_write_problem(problem):
    """SQL Server refused to write the file (folder permission, path missing, OneDrive...)."""
    text = str(problem).lower()
    return any(word in text for word in (
        "operating system error", "access is denied", "cannot open backup device",
        "the system cannot find the path", "the system cannot find the file",
        "error 5", "error 3", "backup device", "mydir", "os error"))


#-------------- End of the code ------------------------------


#-------------- Start Code for Folder and file name -----------------
def backup_folder():
    """The folder at the project root where the .bak files are written."""
    return Path(settings.BASE_DIR) / BACKUP_FOLDER_NAME


def backup_file_name(now=None):
    """Recruitment-Tracker-v1-0-<ddmmyyyy>-<hhmmss>.bak"""
    stamp = now or datetime.now()
    return f"{BACKUP_FILE_PREFIX}-{stamp:%d%m%Y}-{stamp:%H%M%S}.bak"


def keep_count():
    """How many .bak files the portal keeps (config/settings.py SQL_BACKUP_KEEP, default 14)."""
    try:
        value = int(getattr(settings, "SQL_BACKUP_KEEP", DEFAULT_KEEP))
    except (TypeError, ValueError):
        return DEFAULT_KEEP
    return value if value > 0 else DEFAULT_KEEP


def _backup_time(path):
    """The timestamp in a portal .bak name; None for any other file (never touched)."""
    match = _NAME_RE.match(path.name)
    if not match:
        return None
    try:
        return datetime.strptime(match.group(1), "%d%m%Y-%H%M%S")
    except ValueError:
        return None


def old_backups(folder=None, keep=None):
    """Portal .bak files older than the newest `keep` (newest first). Other files are ignored."""
    folder = Path(folder) if folder is not None else backup_folder()
    keep = keep_count() if keep is None else max(1, int(keep))
    if not folder.is_dir():
        return []
    found = []
    for path in folder.iterdir():
        if not path.is_file():
            continue
        stamp = _backup_time(path)
        if stamp is not None:
            found.append((stamp, path.name, path))
    found.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [item[2] for item in found[keep:]]


def prune_old(folder=None, keep=None):
    """Remove portal .bak files beyond the newest `keep`. Returns the removed paths.
    Only names created by this portal are considered; any problem is logged, never raised."""
    removed = []
    for path in old_backups(folder, keep):
        try:
            path.unlink()
            removed.append(path)
        except OSError:
            pass
    return removed
#-------------- End of the code ------------------------------


#-------------- Start Code for Safe SQL text -----------------
def _quote_identifier(name):
    """[RecruitmentTracker-v1-0] with a ] inside the name made safe."""
    return "[" + str(name).replace("]", "]]") + "]"


def _quote_path(path):
    """N'C:\\...' with a ' inside the path made safe."""
    return "N'" + str(path).replace("'", "''") + "'"


def backup_sql(database_name, target_path, compress=True):
    """The BACKUP DATABASE command. INIT is not used, so an existing file is never overwritten."""
    options = "COMPRESSION, CHECKSUM, STATS = 10" if compress else "CHECKSUM, STATS = 10"
    return (f"BACKUP DATABASE {_quote_identifier(database_name)} "
            f"TO DISK = {_quote_path(target_path)} WITH {options};")
#-------------- End of the code ------------------------------


#-------------- Start Code for Running the backup -----------------
def _server_path_hint():
    """Extra text for the 'no file appeared' notice: on a remote SQL Server the
    folder path must exist on the SQL Server PC, not on this PC. Nothing extra is
    needed for a local server (the write-access hint already names the account)."""
    server = str(getattr(settings, "DB_SERVER", "") or "").strip()
    if not server or server.lower() in ("localhost", ".", "(local)", "127.0.0.1", "::1"):
        return ""
    return (f"The SQL Server is '{server}': SQL Server writes on its own PC, so create the same "
            "folder there (or use a network share both PCs can reach) and give the SQL Server "
            "service account write access to it.")


def is_available():
    """True only when the portal really uses SQL Server (not SQLite or the JSON fallback)."""
    return getattr(settings, "DB_ENGINE_NAME", "") == "sqlserver"


def _run(sql):
    """Send the BACKUP command through the database connection.

    SQL Server answers BACKUP DATABASE with a stream of progress messages
    (percent complete) and a final result set. With pyodbc every result set
    has to be stepped through with nextset(): an error from SQL Server can
    appear only on a later result set, and stopping early used to hide the
    real error (the portal then wrongly said "reported success").
    """
    with connections["default"].cursor() as cursor:
        cursor.execute(sql)
        steps = 0
        while True:
            if cursor.description is not None:           # a real result set: read it
                cursor.fetchall()
            steps += 1
            if steps > 10000 or not hasattr(cursor, "nextset"):
                break
            if not cursor.nextset():                     # errors raised here are real (not caught)
                break


def _run_backup_command(database, target, compress=True):
    """Run BACKUP DATABASE to `target`. If the SQL Server edition refuses COMPRESSION,
    retry once without it. Returns True when the saved file is compressed."""
    try:
        _run(backup_sql(database, target, compress=compress))
        return compress
    except DatabaseError as problem:
        if compress and "compress" in str(problem).lower():
            _run(backup_sql(database, target, compress=False))
            return False
        raise


def _backup_error(detail=""):
    """A readable error for a failed backup, with the account / server hints."""
    text = ("SQL Server could not create the backup. Check that the SQL Server service "
            "account can write to the backup folder (a remote SQL Server needs the folder on its own PC).")
    if detail:
        text += f" Technical detail: {detail}"
    return BackupError(text + _write_access_hint() + _server_path_hint())


def _fallback_via_default_dir(database, filename, target, folder, direct_problem):
    """SQL Server could not write into the project folder (for example a OneDrive
    folder under the Windows user profile). Write into the instance's own default
    backup folder through SQL Server, then move the finished .bak into the project.
    Returns the compression flag of the fallback command; raises BackupError."""
    default_dir = _default_backup_dir()
    if default_dir is None:
        raise _backup_error(direct_problem) from direct_problem
    interim = default_dir / filename
    try:
        compressed = _run_backup_command(database, interim, True)
    except DatabaseError as second:
        detail = f"{direct_problem}; fallback to {interim} also failed: {second}"
        raise _backup_error(detail) from second
    if _file_ok(interim):
        try:
            shutil.move(str(interim), str(target))
        except OSError as move_problem:
            raise BackupError(
                f"SQL Server wrote the backup to {interim}, but the portal could not move it "
                f"to {folder}: {move_problem}. Copy the .bak there yourself."
            ) from move_problem
    else:
        raise _backup_error(direct_problem) from direct_problem
    return compressed


def run_backup(now=None):
    """Create one compressed .bak. Returns facts for the notice; raises BackupError on a problem."""
    if not is_available():
        raise BackupError("SQL Server backup is only available when the portal uses SQL Server.")

    folder = backup_folder()
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as problem:
        raise BackupError(f"The backup folder could not be created: {folder} ({problem})") from problem

    filename = backup_file_name(now)
    target = folder / filename
    database = getattr(settings, "DB_NAME", "")
    compressed = True
    direct_problem = None
    try:
        compressed = _run_backup_command(database, target, True)
    except DatabaseError as problem:
        direct_problem = problem
        if not _is_write_problem(problem):
            raise _backup_error(problem) from problem

    if not _file_ok(target) and direct_problem is not None:
        # The SQL Server service account could not write to the project folder (OneDrive
        # or another restricted folder). Try the instance's own default backup folder.
        compressed = _fallback_via_default_dir(
            database, filename, target, folder, direct_problem)

    if not _file_ok(target):
        if direct_problem is not None:
            raise _backup_error(direct_problem) from direct_problem
        landed = _backup_done_on_server(backup_sql(database, target, compress=compressed))
        if landed:
            # SQL Server itself confirms it wrote the .bak, but not on this PC (a remote
            # SQL Server writes on its own PC; OneDrive / mapped drives resolve differently
            # for the SQL Server service account).
            raise BackupError(
                f"SQL Server wrote the backup, but not on this PC in {folder}. The .bak is on "
                "the SQL Server PC at the same path. Use a folder both PCs can reach (a shared "
                "network folder) or copy the file from the SQL Server PC." + _server_path_hint()
            )
        if landed is None:
            raise BackupError(
                f"SQL Server reported success but no file appeared in {folder}, and the server "
                "could not confirm the backup (no access to its backup history). Check that the "
                "SQL Server service account can write to that folder. "
                + _write_access_hint() + _server_path_hint()
            )
        raise BackupError(
            f"SQL Server reported success but no backup file was written to {folder}. "
            "Check that the SQL Server service account can write to that folder. "
            + _write_access_hint() + _server_path_hint()
        )
    removed = prune_old(folder)
    return {"path": str(target), "size": target.stat().st_size, "compressed": compressed,
            "removed": [path.name for path in removed], "keep": keep_count()}
#-------------- End of the code ------------------------------
