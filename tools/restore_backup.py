# ==========================================================================
# File : tools/restore_backup.py
# What : Brings back the candidates from one of the saved JSON copies:
#        - SQL Server storage: the candidates_export_*.json made by backup_data.py
#        - JSON fallback: the daily copies candidates_<date>.json in data/backups/
#        (for example after a damaged file or a wrong delete / import / merge).
#        JSON fallback: the file that is replaced is kept next to it as
#        candidates.json.damaged (an older .damaged copy is overwritten).
# Use  : 1) STOP the portal   2) python tools/restore_backup.py   3) start the portal
#        A daily copy shows the data as it was at the START of that day.
#        Documents (files) are not part of these copies; use tools/backup_data.py for those.
# ==========================================================================

#-------------- Start Code for Restore from a saved copy -----------------
import json
import os
import shutil
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ["RT_DATA_DIR"]) if os.environ.get("RT_DATA_DIR") else PROJECT / "data"


def use_database():
    """True when the portal is configured to keep candidates in SQL Server."""
    if os.environ.get("RT_DB_ENGINE", "sqlserver").strip().lower() == "none":
        return False
    try:
        sys.path.insert(0, str(PROJECT))
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
        import django
        django.setup()
        from django.conf import settings
        return bool(getattr(settings, "USE_SQL_STORAGE", False))
    except Exception as error:
        print(f"NOTE: the database could not be opened: {error}")
        return False


def main():
    database = use_database()
    pattern = "candidates_export_*.json" if database else "candidates_*.json"
    copies = sorted((DATA_DIR / "backups").glob(pattern), reverse=True)
    if not copies:
        print("No saved copy found in", DATA_DIR / "backups")
        if database:
            print("Make one with: python tools/backup_data.py")
        return

    print("Saved copies of the candidate data (newest first):")
    for number, copy in enumerate(copies, start=1):
        print(f"  {number}. {copy.name}   ({copy.stat().st_size} bytes)")
    answer = input("Type the number to restore (or press Enter to cancel): ").strip()
    if not answer.isdigit() or not 1 <= int(answer) <= len(copies):
        print("Cancelled. Nothing was changed.")
        return

    chosen = copies[int(answer) - 1]
    if database:
        from tracker import data_store
        with open(chosen, encoding="utf-8") as handle:
            snapshot = json.load(handle)
        data_store.reset()
        added = data_store.import_snapshot(snapshot)
        print(f"Restored {chosen.name} -> SQL Server ({added} candidates).")
        print("Document rows were cleared with the old candidates; the files on disk were kept.")
        return

    live = DATA_DIR / "candidates.json"
    if live.exists():
        shutil.copy2(live, live.with_suffix(".json.damaged"))
    shutil.copy2(chosen, live)
    print(f"Restored {chosen.name} -> candidates.json")
    print("The replaced file was kept as candidates.json.damaged. You can start the portal now.")


if __name__ == "__main__":
    main()
#-------------- End of the code ------------------------------
