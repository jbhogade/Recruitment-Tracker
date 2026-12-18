# ==========================================================================
# File : tools/restore_backup.py
# What : Brings back the candidates from one of the saved JSON copies:
#        - SQL Server storage: the candidates_export_*.json made by backup_data.py.
#          Candidates, dropdown values and document rows are replaced together;
#          document files stay on disk and a document row is only restored when
#          its file still exists there.
#        - JSON fallback: the daily copies candidates_<date>.json in data/backups/
#          (for example after a damaged file or a wrong delete / import / merge).
#          Document-list rows of candidates that are not in the restored file are
#          removed; the replaced candidates.json is kept as candidates.json.damaged.
# Use  : 1) STOP the portal   2) python tools/restore_backup.py   3) start the portal
#        SQL Server: type YES to confirm. A daily copy shows the data as it was at
#        the START of that day. Back up first with tools/backup_data.py or a .bak.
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


def _summary(snapshot):
    """Short counts shown before a SQL restore asks for confirmation."""
    return "{} candidates, {} dropdown values, {} document rows".format(
        len(snapshot.get("candidates") or []), len(snapshot.get("option_values") or []),
        len(snapshot.get("documents") or []))


def _prune_json_documents(restored_candidates):
    """Remove documents.json rows whose candidate is no longer in candidates.json."""
    path = DATA_DIR / "documents.json"
    if not path.exists():
        return 0
    try:
        with open(path, encoding="utf-8") as handle:
            items = json.load(handle)
    except (OSError, ValueError):
        return 0
    if not isinstance(items, list):
        return 0
    keep = [item for item in items if isinstance(item, dict) and item.get("sr_no") in restored_candidates]
    removed = len(items) - len(keep)
    if removed:
        temp = path.with_suffix(".tmp")
        with open(temp, "w", encoding="utf-8") as handle:
            json.dump(keep, handle, ensure_ascii=False, indent=1)
        os.replace(temp, path)
    return removed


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
        print("This will REPLACE every candidate, dropdown value and document row in SQL Server with:")
        print(f"  {chosen.name}: {_summary(snapshot)}")
        print("Document files on disk are not deleted. Logins, settings and the activity trail stay as they are.")
        if input("Type YES to continue: ").strip() != "YES":
            print("Cancelled. Nothing was changed.")
            return
        try:
            result = data_store.restore_snapshot(snapshot)
        except ValueError as problem:
            print(f"Cancelled. Nothing was changed: {problem}")
            return
        print(f"Restored {chosen.name} -> SQL Server ({result['candidates']} candidates, "
              f"{result['options']} dropdown values, {result['documents']} document rows).")
        if result["documents_skipped"]:
            print(f"{result['documents_skipped']} document row(s) were skipped because the file is missing on disk.")
        print("Document files on disk were kept.")
        return

    live = DATA_DIR / "candidates.json"
    if live.exists():
        shutil.copy2(live, live.with_suffix(".json.damaged"))
    shutil.copy2(chosen, live)
    try:
        with open(live, encoding="utf-8") as handle:
            restored = json.load(handle)
        known = {item["sr_no"] for item in restored.get("candidates", []) if isinstance(item, dict)}
    except (OSError, ValueError, KeyError, TypeError):
        known = set()
    removed = _prune_json_documents(known)
    print(f"Restored {chosen.name} -> candidates.json")
    if removed:
        print(f"{removed} document-list row(s) of missing candidates were removed; files on disk were kept.")
    print("The replaced file was kept as candidates.json.damaged. You can start the portal now.")


if __name__ == "__main__":
    main()
#-------------- End of the code ------------------------------
