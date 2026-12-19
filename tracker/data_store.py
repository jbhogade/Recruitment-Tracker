# ==========================================================================
# File : tracker/data_store.py
# What : Temporary "storage" for candidates while there is no database.
#        Candidates live in one file: data/candidates.json
#        (first run: filled with the demo candidates from dummy_data.py).
# Later : when SQL Server is connected, replace the functions in this file
#         (get_candidates, add_candidate, add_candidates, existing_keys)
#         with database queries. The rest of the portal does not change.
# Note  : a simple lock protects the file when several HR users save at
#         the same time on ONE running server. It is meant for testing,
#         not for heavy multi-user use.
# ==========================================================================

#-------------- Start Code for Imports and file location -----------------
import hashlib
import json
import os
import re
import threading
from datetime import date

from django.conf import settings

from . import backups
from .candidate_rules import DEFAULT_OPTIONS, OPTION_FIELDS, PLACEHOLDER_VALUES, REFERRAL_SOURCE, clean_text
from .dummy_data import get_candidates as _demo_candidates

_LOCK = threading.RLock()


class DataFileError(Exception):
    """The candidates data file exists but cannot be read (damaged or empty).
    The portal shows a help page (see tracker/middleware.py) and NEVER overwrites the file."""

    def __init__(self, path):
        super().__init__(f"{path} cannot be read")
        self.path = path


def _data_file():
    """Full path of data/candidates.json (folder is created when needed)."""
    settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
    return settings.DATA_DIR / "candidates.json"
#-------------- End of the code ------------------------------


#-------------- Start Code for Reading and writing the file -----------------
def _to_file_format(person):
    """Dates become text ('2026-10-25') so they can be saved as JSON."""
    saved = dict(person)
    saved["interview_date"] = person["interview_date"].isoformat()
    saved.pop("month_year", None)            # always calculated again when loading
    return saved


def _from_file_format(saved):
    """Reverse of _to_file_format: text date -> date, and add Month & Year."""
    person = dict(saved)
    person.setdefault("referred_by", "")          # records saved before this field existed
    person.setdefault("office", "")               # records saved before this field existed
    person["interview_date"] = date.fromisoformat(saved["interview_date"])
    person["month_year"] = person["interview_date"].strftime("%b %Y")
    return person


def _read_doc():
    """The whole saved file as a dictionary. Creates demo data on first use."""
    path = _data_file()
    if not path.exists():
        _write_all([_to_file_format(p) for p in _demo_candidates()])
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (ValueError, UnicodeDecodeError) as problem:        # damaged or empty file: stop, do not guess
        raise DataFileError(path) from problem


def _read_all():
    """Return the saved candidates (list of dictionaries)."""
    return _read_doc()["candidates"]


def _next_number(doc):
    """Next free Sr. No. It never goes back, so a deleted number is not given to a new candidate."""
    highest = max((i["sr_no"] for i in doc["candidates"]), default=0)
    return max(doc.get("next_sr_no", 0), highest + 1)


def _write_all(saved_list, next_sr_no=0):
    """Save the whole list safely (write to a temp file first, then swap).
    "next_sr_no" remembers the next free Sr. No. (it only ever grows)."""
    path = _data_file()
    previous = 0
    if path.exists():
        try:
            with open(path, encoding="utf-8") as handle:
                previous = json.load(handle).get("next_sr_no", 0)
        except (OSError, ValueError):
            previous = 0
    highest = max((i["sr_no"] for i in saved_list), default=0)
    backups.snapshot(path)                                     # daily safety copy (first change of the day)
    temp = path.with_suffix(".tmp")
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump({"version": 1, "next_sr_no": max(next_sr_no, previous, highest + 1), "candidates": saved_list},
                  handle, ensure_ascii=False, indent=1)
    os.replace(temp, path)
#-------------- End of the code ------------------------------


#-------------- Start Code for Public functions used by the pages -----------------
def get_candidates(today=None):
    """All candidates as dictionaries (same keys the pages already use).
    `today` is accepted only to match the older function; it is not needed now."""
    with _LOCK:
        return [_from_file_format(item) for item in _read_all()]


def get_candidate(sr_no):
    """One candidate by Sr. No. (None if there is no such candidate)."""
    for person in get_candidates():
        if person["sr_no"] == sr_no:
            return person
    return None


def contact_digits(contact):
    """'90000 00001' -> '9000000001' (used to compare contact numbers)."""
    return re.sub(r"\D", "", str(contact))


def candidate_sr_nos():
    """The Sr. No. values that still exist (used so History / Admin Report link only to saved candidates)."""
    with _LOCK:
        return {int(i["sr_no"]) for i in _read_all()}


def existing_keys():
    """Set of (contact digits, interview date) used to stop duplicate entries.
    Returns a dictionary {key: sr_no} so messages can name the existing row."""
    with _LOCK:
        return {(contact_digits(i["contact"]), date.fromisoformat(i["interview_date"])): i["sr_no"]
                for i in _read_all()}


def add_candidates(clean_rows):
    """Save one or many new candidates. Sr. No. is given automatically.
    Returns the list of saved candidates (with sr_no)."""
    with _LOCK:
        doc = _read_doc()
        saved_list = doc["candidates"]
        next_no = _next_number(doc)
        added = []
        for row in clean_rows:
            person = dict(row)
            person["sr_no"] = next_no
            next_no += 1
            saved_list.append(_to_file_format(person))
            added.append(person)
        _write_all(saved_list)
        return added


def update_candidate(sr_no, changes):
    """Change some fields of one saved candidate, e.g. {"interview_date": date, "interview_status": "Completed"}.
    Returns the updated candidate, or None if there is no candidate with this Sr. No.
    (Month & Year is recalculated automatically from the interview date.)"""
    with _LOCK:
        saved_list = _read_all()
        for item in saved_list:
            if item["sr_no"] == sr_no:
                for key, value in changes.items():
                    item[key] = value.isoformat() if isinstance(value, date) else value
                _write_all(saved_list)
                return _from_file_format(item)
    return None


def delete_candidate(sr_no):
    """Remove one candidate from the saved list. Returns the removed candidate, or None.
    The Sr. No. is never given to a new candidate again. (Documents are removed by the caller:
    see documents.delete_all_for_candidate.)"""
    with _LOCK:
        doc = _read_doc()
        keep = [i for i in doc["candidates"] if i["sr_no"] != sr_no]
        if len(keep) == len(doc["candidates"]):
            return None
        removed = next(i for i in doc["candidates"] if i["sr_no"] == sr_no)
        _write_all(keep, next_sr_no=_next_number(doc))
        return _from_file_format(removed)


def record_version(sr_no):
    """Short fingerprint of one saved candidate. The Edit form remembers it, so saving can
    be refused if somebody else changed the same candidate in the meantime."""
    with _LOCK:
        for item in _read_all():
            if item["sr_no"] == sr_no:
                return hashlib.sha1(json.dumps(item, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]
    return None


def add_candidate(clean_row):
    """Save a single candidate and return it (with its new sr_no)."""
    return add_candidates([clean_row])[0]


#-------------- End of the code ------------------------------


#-------------- Start Code for Dropdown lists and the (+) button -----------------
# Extra choices added with the (+) button are kept in data/options.json:
#   {"education": ["B.C.A."], "position": [...], ...}
# The dropdown on the Add form shows: values already used by saved candidates
# + values added with (+). (Later: a database table replaces options.json.)
def _options_file():
    settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
    return settings.DATA_DIR / "options.json"


def _read_options():
    """Choices added with (+). Missing files / older files also get the built-in choices
    (the four offices) without writing the file; the first add / rename / delete saves them.
    A list that already exists in the file is used exactly as saved, so a deleted built-in
    office does not come back."""
    path = _options_file()
    if not path.exists():
        return {field: list(values) for field, values in DEFAULT_OPTIONS.items()}
    try:
        with open(path, encoding="utf-8") as handle:
            extra = json.load(handle)
    except (OSError, ValueError):
        extra = {}
    for field, values in DEFAULT_OPTIONS.items():
        if field not in extra:
            extra[field] = list(values)
    return extra


def _write_options(extra):
    """Save options.json safely (temp file first, then swap)."""
    path = _options_file()
    backups.snapshot(path)
    temp = path.with_suffix(".tmp")
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(extra, handle, ensure_ascii=False, indent=1)
    os.replace(temp, path)


def option_extras(field):
    """Values of a dropdown that were added with (+) or on the Departments page (kept in options.json).
    Built-in starting values (the four offices) are not counted as additions."""
    builtin = {same_text(value) for value in DEFAULT_OPTIONS.get(field, [])}
    return [value for value in _read_options().get(field, []) if same_text(value) not in builtin]


def same_text(text):
    """Compare ignoring case, spaces and dots: 'B.C.A.' = 'bca' = 'B C A'."""
    return re.sub(r"[^0-9a-z\u0900-\u097f]", "", text.lower())


def option_lists(selected=None):
    """Dropdown choices for every (+) field: {'education': [...], ...}, sorted A-Z.
    `selected` = {field: value} currently chosen; it is always kept in the list
    (for example after a form error)."""
    people = get_candidates()
    extra = _read_options()
    lists = {}
    for field in OPTION_FIELDS:
        values = {p[field] for p in people if p.get(field)}
        values.update(extra.get(field, []))
        if field == "source":
            values.add(REFERRAL_SOURCE)               # always offered, the Add form needs it
        if selected and selected.get(field):
            values.add(selected[field])
        lists[field] = sorted((v for v in values if v.lower() not in PLACEHOLDER_VALUES), key=str.lower)
    return lists


def add_option(field, value):
    """Add a new choice for a dropdown. Returns (saved_value, already_existed, error_text).
    If the same choice already exists (ignoring case / dots / spaces) the existing one is returned."""
    if field not in OPTION_FIELDS:
        return "", False, "Unknown field."
    label, longest = OPTION_FIELDS[field]
    value = clean_text(value)
    if not value:
        return "", False, f"Type the new {label.lower()} first."
    if len(value) > longest:
        return "", False, f"{label} is too long (maximum {longest} characters)."
    if not re.search(r"[A-Za-z\u0900-\u097F]", value):
        return "", False, f"{label} must contain letters."
    if value.lower() in PLACEHOLDER_VALUES:
        return "", False, "Please type a real name."

    with _LOCK:
        for existing in option_lists()[field]:
            if same_text(existing) == same_text(value):
                return existing, True, ""
        extra = _read_options()
        extra.setdefault(field, []).append(value)
        _write_options(extra)
    return value, False, ""


def _is_protected(field, value):
    """Names the portal itself relies on (for example the source "Employee Referral": it switches on the
    Referred By rule). They cannot be renamed, merged away, merged into or deleted."""
    return field == "source" and same_text(value) == same_text(REFERRAL_SOURCE)


_PROTECTED_TEXT = "The portal uses this name for the Referred By rule, so it cannot be changed, merged or deleted."


def _check_value(field, value):
    """Common checks for a new name. Returns (clean value, error text)."""
    label, longest = OPTION_FIELDS[field]
    value = clean_text(value)
    if not value:
        return "", f"Type the {label.lower()} first."
    if len(value) > longest:
        return "", f"{label} is too long (maximum {longest} characters)."
    if not re.search(r"[A-Za-z\u0900-\u097F]", value):
        return "", f"{label} must contain letters."
    if value.lower() in PLACEHOLDER_VALUES:
        return "", "Please type a real name."
    return value, ""


def _change_candidates(field, old, new):
    """Give every candidate whose `field` is `old` the value `new`. Returns how many were changed.
    (Caller holds the lock.)"""
    doc = _read_doc()
    changed = 0
    for item in doc["candidates"]:
        if item.get(field) == old:
            item[field] = new
            changed += 1
    if changed:
        _write_all(doc["candidates"], next_sr_no=_next_number(doc))
    return changed


def _drop_extra(field, value):
    """Remove `value` from the (+) list in options.json (if it is there). Returns True when it was there."""
    extra = _read_options()
    kept = [v for v in extra.get(field, []) if v != value]
    was_there = len(kept) != len(extra.get(field, []))
    if was_there:
        extra[field] = kept
        _write_options(extra)
    return was_there


def rename_option_value(field, old, new):
    """Rename one dropdown value everywhere (candidates and the (+) list).
    Returns (number of candidates changed, error text). A name that already exists as ANOTHER value is
    refused: use merge_option_values for that."""
    if field not in OPTION_FIELDS:
        return 0, "Unknown list."
    new, error = _check_value(field, new)
    if error:
        return 0, error
    with _LOCK:
        existing = option_lists()[field]
        if old not in existing:
            return 0, f"\u201c{old}\u201d was not found. It may have been changed by someone else."
        if _is_protected(field, old):
            return 0, _PROTECTED_TEXT
        if new == old:
            return 0, "The name is the same. Nothing was changed."
        for other in existing:
            if other != old and same_text(other) == same_text(new):
                return 0, f"\u201c{other}\u201d already exists. Use Merge to combine them."
        changed = _change_candidates(field, old, new)
        if _drop_extra(field, old):                         # keep it in the (+) list under the new name
            extra = _read_options()
            extra.setdefault(field, []).append(new)
            _write_options(extra)
    return changed, ""


def merge_option_values(field, old, target):
    """Move every candidate from `old` to the existing value `target`, then remove `old`.
    Returns (number of candidates moved, error text)."""
    if field not in OPTION_FIELDS:
        return 0, "Unknown list."
    with _LOCK:
        existing = option_lists()[field]
        if old not in existing or target not in existing:
            return 0, "One of the two names was not found. It may have been changed by someone else."
        if old == target:
            return 0, "Choose a different name to merge into."
        if _is_protected(field, old) or _is_protected(field, target):
            return 0, _PROTECTED_TEXT
        moved = _change_candidates(field, old, target)
        _drop_extra(field, old)
    return moved, ""


def delete_option_value(field, value):
    """Remove an UNUSED value from a dropdown. Refused while any candidate still uses it.
    Returns error text ('' = deleted)."""
    if field not in OPTION_FIELDS:
        return "Unknown list."
    with _LOCK:
        if value not in option_lists()[field]:
            return f"\u201c{value}\u201d was not found. It may already have been deleted."
        if _is_protected(field, value):
            return _PROTECTED_TEXT
        in_use = sum(1 for item in _read_all() if item.get(field) == value)
        if in_use:
            return f"\u201c{value}\u201d is used by {in_use} candidate{'s' if in_use != 1 else ''}. Merge it into another name instead."
        _drop_extra(field, value)
    return ""
#-------------- End of the code ------------------------------


#-------------- Start Code for demo data, snapshot and reset (tools) -----------------
# The same functions exist in data_store_sql.py, so the tools work with both stores.
def seed_demo():
    """Create the demo candidates once, when there are no saved candidates. Returns how many were added."""
    path = _data_file()
    if path.exists():
        return 0
    people = _demo_candidates()
    _write_all([_to_file_format(person) for person in people])
    return len(people)


def export_snapshot():
    """The whole candidate file as a dictionary (used by the backup tool)."""
    return _read_doc()


def import_snapshot(doc):
    """Insert candidates from a snapshot, skipping Sr. No. values that already exist."""
    if not isinstance(doc, dict) or not isinstance(doc.get("candidates"), list):
        raise ValueError("The snapshot is not a Recruitment Tracker data file.")
    with _LOCK:
        current = _read_doc()
        known = {item["sr_no"] for item in current["candidates"]}
        added = 0
        for item in doc["candidates"]:
            try:
                sr_no = int(item["sr_no"])
                date.fromisoformat(str(item["interview_date"])[:10])
            except (KeyError, TypeError, ValueError):
                continue
            if sr_no in known:
                continue
            current["candidates"].append(item)
            known.add(sr_no)
            added += 1
        if added:
            _write_all(current["candidates"], next_sr_no=max(current.get("next_sr_no", 0), doc.get("next_sr_no", 0)))
    return added


def reset(seed_demo_data=False):
    """Remove every saved candidate and dropdown choice (tool: reset demo data)."""
    with _LOCK:
        _data_file().unlink(missing_ok=True)
        _options_file().unlink(missing_ok=True)
    if seed_demo_data:
        seed_demo()
#-------------- End of the code ------------------------------


#-------------- Start Code for Choosing SQL Server or the JSON fallback -----------------
# When a database is configured (RT_DB_ENGINE=sqlserver, or sqlite for the self-check),
# the functions above are replaced by the SQL Server versions. Pages and tools do not change.
if getattr(settings, "USE_SQL_STORAGE", False):
    from . import data_store_sql as _sql

    globals().update({
        "get_candidates": _sql.get_candidates,
        "get_candidate": _sql.get_candidate,
        "contact_digits": _sql.contact_digits,
        "candidate_sr_nos": _sql.candidate_sr_nos,
        "existing_keys": _sql.existing_keys,
        "add_candidates": _sql.add_candidates,
        "add_candidate": _sql.add_candidate,
        "update_candidate": _sql.update_candidate,
        "delete_candidate": _sql.delete_candidate,
        "record_version": _sql.record_version,
        "option_extras": _sql.option_extras,
        "same_text": _sql.same_text,
        "option_lists": _sql.option_lists,
        "add_option": _sql.add_option,
        "rename_option_value": _sql.rename_option_value,
        "merge_option_values": _sql.merge_option_values,
        "delete_option_value": _sql.delete_option_value,
        "seed_demo": _sql.seed_demo,
        "export_snapshot": _sql.export_snapshot,
        "import_snapshot": _sql.import_snapshot,
        "restore_snapshot": _sql.restore_snapshot,
        "reset": _sql.reset,
    })
#-------------- End of the code ------------------------------
