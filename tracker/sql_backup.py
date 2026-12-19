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
def is_available():
    """True only when the portal really uses SQL Server (not SQLite or the JSON fallback)."""
    return getattr(settings, "DB_ENGINE_NAME", "") == "sqlserver"


def _run(sql):
    """Send the BACKUP command through the database connection."""
    with connections["default"].cursor() as cursor:
        cursor.execute(sql)
        try:
            cursor.fetchall()                            # consume the progress / result rows
        except DatabaseError:
            pass


def run_backup(now=None):
    """Create one compressed .bak. Returns facts for the notice; raises BackupError on a problem."""
    if not is_available():
        raise BackupError("SQL Server backup is only available when the portal uses SQL Server.")

    folder = backup_folder()
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as problem:
        raise BackupError(f"The backup folder could not be created: {folder} ({problem})") from problem

    target = folder / backup_file_name(now)
    database = getattr(settings, "DB_NAME", "")
    compressed = True
    try:
        try:
            _run(backup_sql(database, target, compress=True))
        except DatabaseError as problem:
            if "compress" not in str(problem).lower():
                raise
            compressed = False
            _run(backup_sql(database, target, compress=False))
    except DatabaseError as problem:
        raise BackupError(
            "SQL Server could not create the backup. Check that the SQL Server service account "
            f"can write to {folder} (a remote SQL Server needs a local path on that server). "
            f"Technical detail: {problem}"
        ) from problem

    if not target.exists() or target.stat().st_size == 0:
        raise BackupError(
            f"SQL Server reported success but no file appeared in {folder}. "
            "Check that the SQL Server service account can write to that folder."
        )
    removed = prune_old(folder)
    return {"path": str(target), "size": target.stat().st_size, "compressed": compressed,
            "removed": [path.name for path in removed], "keep": keep_count()}
#-------------- End of the code ------------------------------
