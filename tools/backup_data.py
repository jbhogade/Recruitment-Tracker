# ==========================================================================
# File : tools/backup_data.py
# What : Makes ONE zip file with everything the portal has saved (candidates,
#        dropdown choices, documents and their list) so it can be copied to
#        another disk / PC. The zip is placed in the folder "Backups" next to
#        the project, named  RecruitmentTracker_data_<date>_<time>.zip
# Use  : python tools/backup_data.py            (stop nothing: it only reads)
#        python tools/backup_data.py D:\Safe     (zip is written to that folder)
# Note : if you moved the data folder with the RT_DATA_DIR setting, run
#        set RT_DATA_DIR=...   first so the same folder is backed up.
# ==========================================================================

#-------------- Start Code for Backup of the data folder -----------------
import os
import sys
import zipfile
from datetime import datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ["RT_DATA_DIR"]) if os.environ.get("RT_DATA_DIR") else PROJECT / "data"

# Temporary files are not worth saving.
SKIP_FOLDERS = {"import_staging", "notices"}


def main():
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
            if path.is_file() and not SKIP_FOLDERS.intersection(relative.parts) and path.suffix != ".tmp":
                archive.write(path, Path("data") / relative)
                count += 1
    print(f"Backup created: {target}")
    print(f"{count} files saved. To restore: stop the portal and unzip the 'data' folder back into the project.")


if __name__ == "__main__":
    main()
#-------------- End of the code ------------------------------
