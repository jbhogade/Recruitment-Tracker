# ==========================================================================
# File : tools/backup_data.py
# What : Makes ONE zip file with everything the portal has saved (candidates,
#        dropdown choices, documents and their list) so it can be copied to
#        another disk / PC. The zip is placed in the folder "Backups" next to
#        the project, named  RecruitmentTracker_data_<date>_<time>.zip
#        With SQL Server storage, a JSON export of the database tables is added
#        first (data/backups/candidates_export_<date>_<time>.json).
# Use  : python tools/backup_data.py            (stop nothing: it only reads)
#        python tools/backup_data.py D:\Safe     (zip is written to that folder)
# Note : if you moved the data folder with the RT_DATA_DIR setting, run
#        set RT_DATA_DIR=...   first so the same folder is backed up.
# ==========================================================================

#-------------- Start Code for Backup of the data folder -----------------
import json
import os
import sys
import zipfile
from datetime import datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ["RT_DATA_DIR"]) if os.environ.get("RT_DATA_DIR") else PROJECT / "data"

# Temporary files are not worth saving (and a temporary Admin password must never be in a zip).
SKIP_FOLDERS = {"import_staging", "notices"}
SKIP_FILES = {"admin_recovery.txt"}


def export_database():
    """When SQL Server holds the data, save it as JSON first so the zip is complete."""
    if os.environ.get("RT_DB_ENGINE", "sqlserver").strip().lower() == "none":
        return None
    try:
        sys.path.insert(0, str(PROJECT))
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
        import django
        django.setup()
        from django.conf import settings
        if not getattr(settings, "USE_SQL_STORAGE", False):
            return None
        from tracker import data_store
        snapshot = data_store.export_snapshot()
        folder = DATA_DIR / "backups"
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"candidates_export_{datetime.now():%Y-%m-%d_%H-%M-%S}.json"
        with open(target, "w", encoding="utf-8") as handle:
            json.dump(snapshot, handle, ensure_ascii=False, indent=1, default=str)
        print(f"Database export written: {target}")
        return target
    except Exception as error:                       # never block a document backup
        print(f"NOTE: the SQL Server export was skipped: {error}")
        return None


def main():
    export_database()
    if not DATA_DIR.exists():
        print(f"Nothing to back up: {DATA_DIR} does not exist yet.")
        return
    target_folder = Path(sys.argv[1]) if len(sys.argv) > 1 else PROJECT.parent / "Backups"
    target_folder.mkdir(parents=True, exist_ok=True)
    target = target_folder / f"RecruitmentTracker_data_{datetime.now():%Y-%m-%d_%H-%M-%S}.zip"

    count = 0
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(DATA_DIR.rglob("*")):
            relative = path.relative_to(DATA_DIR)
            if (path.is_file() and not SKIP_FOLDERS.intersection(relative.parts)
                    and path.name not in SKIP_FILES and path.suffix != ".tmp"):
                archive.write(path, Path("data") / relative)
                count += 1
    print(f"Backup created: {target}")
    print(f"{count} files saved. To restore: stop the portal and unzip the 'data' folder back into the project.")
    print("SQL Server itself should also be backed up with a SQL Server backup job.")


if __name__ == "__main__":
    main()
#-------------- End of the code ------------------------------
