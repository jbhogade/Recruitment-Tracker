# ==========================================================================
# File : tracker/backups.py
# What : Automatic daily safety copies of the data files.
#        Before the FIRST change of each day, the file is copied to
#            data/backups/<name>_<YYYY-MM-DD>.json
#        The newest 14 copies of each file are kept. So after a wrong delete,
#        import or merge you can go back to how the data looked at the start
#        of that day (see "Backups" in README.md).
# Note  : a failed backup never stops the portal from saving.
# ==========================================================================

#-------------- Start Code for Imports and settings -----------------
import shutil
import zipfile
from datetime import date
from pathlib import Path

from django.conf import settings

KEEP_COPIES = 14          # how many daily copies of each file are kept
#-------------- End of the code ------------------------------


#-------------- Start Code for Daily copy -----------------
def backup_folder():
    return settings.DATA_DIR / "backups"


def snapshot(path):
    """Copy `path` into data/backups/ if today's copy does not exist yet, and remove old copies."""
    try:
        if not path.exists():
            return
        folder = backup_folder()
        folder.mkdir(parents=True, exist_ok=True)
        copy = folder / f"{path.stem}_{date.today().isoformat()}{path.suffix}"
        if not copy.exists():
            shutil.copy2(path, copy)
        old = sorted(folder.glob(f"{path.stem}_*{path.suffix}"), reverse=True)[KEEP_COPIES:]
        for extra in old:
            extra.unlink(missing_ok=True)
    except OSError:
        pass                                      # a backup problem must never block saving
#-------------- End of the code ------------------------------


#-------------- Start Code for Listing copies (used by the "data file damaged" page) -----------------
def list_backups(stem="candidates"):
    """Names of the saved daily copies of one file, newest first."""
    folder = backup_folder()
    if not folder.exists():
        return []
    return [f.name for f in sorted(folder.glob(f"{stem}_*.json"), reverse=True)]
#-------------- End of the code ------------------------------


#-------------- Start Code for Full backup (zip of the whole data folder) -----------------
SKIP_FOLDERS = {"import_staging", "notices"}      # temporary files are not worth saving
SKIP_FILES = {"admin_recovery.txt"}                # temporary Admin password: never put it in a backup


def write_backup_zip(target):
    """Write a zip with everything the portal saved (candidates, choices, settings, document list,
    all uploaded documents and the daily copies) into `target` (a file name or an open binary file).
    Returns the number of files in it."""
    count = 0
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(settings.DATA_DIR.rglob("*")):
            relative = path.relative_to(settings.DATA_DIR)
            if (path.is_file() and not SKIP_FOLDERS.intersection(relative.parts)
                    and path.name not in SKIP_FILES and path.suffix != ".tmp"):
                archive.write(path, Path("data") / relative)
                count += 1
    return count
#-------------- End of the code ------------------------------
