# ==========================================================================
# File : tools/reset_demo_data.py
# What : Deletes everything saved while testing, so the portal creates fresh
#        demo data (interview dates re-calculated from today) on the next page load:
#          the candidate / document / option tables (SQL Server), or
#          data/candidates.json, data/options.json, data/documents.json (JSON fallback),
#          data/app_settings.json (Settings page) and the uploaded files in data/documents/
#        WARNING: all candidates, dropdown choices and DOCUMENTS added or
#        imported during testing are lost.
# Use  : python tools/reset_demo_data.py
# ==========================================================================

#-------------- Start Code for Reset demo data -----------------
import os
import shutil
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
# Same folder the portal uses: RT_DATA_DIR if you set it, otherwise the "data" folder of the project.
DATA_DIR = Path(os.environ["RT_DATA_DIR"]) if os.environ.get("RT_DATA_DIR") else PROJECT / "data"
FILES = [DATA_DIR / "candidates.json", DATA_DIR / "options.json", DATA_DIR / "documents.json", DATA_DIR / "app_settings.json"]
FOLDERS = [DATA_DIR / "documents", DATA_DIR / "import_staging", DATA_DIR / "notices"]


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


database = use_database()
existing = [p for p in FILES + FOLDERS if p.exists()]
if database or existing:
    answer = input("This deletes ALL saved candidates, dropdown choices and uploaded documents "
                   "and restores demo data. Type YES to continue: ")
    if answer.strip() == "YES":
        if database:
            from tracker import data_store
            data_store.reset()
        for path in existing:
            shutil.rmtree(path) if path.is_dir() else path.unlink()
        print("Done. Demo data will be created again when you open the portal.")
    else:
        print("Cancelled. Nothing was changed.")
else:
    print("No saved data found. Nothing to reset.")
#-------------- End of the code ------------------------------
