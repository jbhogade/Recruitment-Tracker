# ==========================================================================
# File : tracker/app_settings.py
# What : The few settings that can be changed on the Settings page:
#        portal name, team name, default theme, default rows per page.
#        They are kept in data/app_settings.json (a daily safety copy is made
#        like for the other data files). A missing or damaged file simply
#        means "use the standard values".
# ==========================================================================

#-------------- Start Code for Imports and standard values -----------------
import json
import os
import re

from django.conf import settings

from . import backups
from .context_processors import THEMES

PAGE_SIZES = (15, 25, 50, 100)            # same choices as the "Rows per page" list on the Candidates page

DEFAULTS = {
    "portal_name": "Recruitment Tracker",   # shown top left in the menu and in the browser tab
    "team_name": "HR Team",                 # shown under the portal name and on printed reports
    "default_theme": "dark",                # theme for browsers where nobody has chosen one yet
    "rows_per_page": 15,                    # standard number of rows on the Candidates list
}
NAME_LIMIT = 40
#-------------- End of the code ------------------------------


#-------------- Start Code for Reading and checking -----------------
def _file():
    settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
    return settings.DATA_DIR / "app_settings.json"


def check(values):
    """Check the four values. Returns (clean values, {field: message})."""
    errors, clean = {}, {}

    for key, label in (("portal_name", "Portal name"), ("team_name", "Team name")):
        text = re.sub(r"\s+", " ", str(values.get(key, ""))).strip()
        if not text:
            errors[key] = f"{label} is required."
        elif len(text) > NAME_LIMIT:
            errors[key] = f"{label} is too long (maximum {NAME_LIMIT} characters)."
        clean[key] = text or DEFAULTS[key]

    theme = str(values.get("default_theme", ""))
    if theme not in [t["key"] for t in THEMES]:
        errors["default_theme"] = "Choose one of the themes in the list."
        theme = DEFAULTS["default_theme"]
    clean["default_theme"] = theme

    try:
        rows = int(values.get("rows_per_page", ""))
    except (TypeError, ValueError):
        rows = 0
    if rows not in PAGE_SIZES:
        errors["rows_per_page"] = "Choose " + ", ".join(str(n) for n in PAGE_SIZES) + "."
        rows = DEFAULTS["rows_per_page"]
    clean["rows_per_page"] = rows
    return clean, errors


def load():
    """The current settings. Any missing, wrong or unreadable value is replaced by the standard value."""
    try:
        with open(_file(), encoding="utf-8") as handle:
            saved = json.load(handle)
        if not isinstance(saved, dict):
            saved = {}
    except (OSError, ValueError):
        saved = {}
    merged = {**DEFAULTS, **{k: v for k, v in saved.items() if k in DEFAULTS}}
    clean, _ = check(merged)                       # a wrong value falls back to the standard one
    return clean


def initials(name):
    """'Recruitment Tracker' -> 'RT', 'Acme' -> 'AC' (letters shown in the little logo square)."""
    words = re.findall(r"[^\W\d_]+", name, flags=re.UNICODE)
    if len(words) >= 2:
        return (words[0][0] + words[1][0]).upper()
    return (words[0][:2] if words else "RT").upper()
#-------------- End of the code ------------------------------


#-------------- Start Code for Saving -----------------
def save(values):
    """Check and save. Returns (clean values, errors). Nothing is saved when there are errors."""
    clean, errors = check(values)
    if errors:
        return clean, errors
    path = _file()
    backups.snapshot(path)
    temp = path.with_suffix(".tmp")
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(clean, handle, ensure_ascii=False, indent=1)
    os.replace(temp, path)
    return clean, {}
#-------------- End of the code ------------------------------
