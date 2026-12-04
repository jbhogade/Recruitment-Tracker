# ==========================================================================
# File : tools/restore_backup.py
# What : Brings back data/candidates.json from one of the automatic daily
#        copies in data/backups/ (for example after the file was damaged or
#        after a wrong delete / import / merge).
#        The file that is replaced is kept next to it as candidates.json.damaged
#        (an older .damaged copy is overwritten).
# Use  : 1) STOP the portal   2) python tools/restore_backup.py   3) start the portal
#        The copy shows the data as it was at the START of that day.
#        Documents (files) are not part of these copies; use tools/backup_data.py for those.
# ==========================================================================

#-------------- Start Code for Restore from a daily copy -----------------
import os
import shutil
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ["RT_DATA_DIR"]) if os.environ.get("RT_DATA_DIR") else PROJECT / "data"


def main():
    copies = sorted((DATA_DIR / "backups").glob("candidates_*.json"), reverse=True)
    if not copies:
        print("No daily copy found in", DATA_DIR / "backups")
        return

    print("Daily copies of the candidate data (newest first):")
    for number, copy in enumerate(copies, start=1):
        print(f"  {number}. {copy.name}   ({copy.stat().st_size} bytes)")
    answer = input("Type the number to restore (or press Enter to cancel): ").strip()
    if not answer.isdigit() or not 1 <= int(answer) <= len(copies):
        print("Cancelled. Nothing was changed.")
        return

    chosen = copies[int(answer) - 1]
    live = DATA_DIR / "candidates.json"
    if live.exists():
        shutil.copy2(live, live.with_suffix(".json.damaged"))
    shutil.copy2(chosen, live)
    print(f"Restored {chosen.name} -> candidates.json")
    print("The replaced file was kept as candidates.json.damaged. You can start the portal now.")


if __name__ == "__main__":
    main()
#-------------- End of the code ------------------------------
