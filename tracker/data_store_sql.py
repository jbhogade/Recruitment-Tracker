# ==========================================================================
# File : tracker/data_store_sql.py
# What : SQL Server storage for candidates, the Sr. No. counter and dropdown choices.
#        It exposes the SAME functions as the JSON store (tracker/data_store.py),
#        so every page, Import and Export keeps working unchanged.
# Note : tracker/data_store.py forwards to this file when a database is configured
#        (RT_DB_ENGINE=sqlserver, or sqlite for the automated self-check).
# ==========================================================================

#-------------- Start Code for Imports -----------------
import hashlib
import json
import re
from datetime import date

from django.db import IntegrityError, transaction

from .candidate_rules import (DEFAULT_OPTIONS, OPTION_FIELDS, PLACEHOLDER_VALUES, REFERRAL_SOURCE,
                              clean_text)
from .dummy_data import get_candidates as _demo_candidates
from .models import Candidate, OptionValue, Sequence

CANDIDATE_FIELDS = [
    "name", "education", "department", "office", "position", "experience", "contact",
    "interview_date", "interview_status", "interviewer", "source", "referred_by",
    "remark", "final_status", "expected_ctc",
]
SEQUENCE_NAME = "candidate"
#-------------- End of the code ------------------------------


#-------------- Start Code for Candidate <-> dictionary -----------------
def _to_dict(person):
    """Database row -> the dictionary the pages already use (with Month & Year)."""
    return {
        "sr_no": person.sr_no,
        "name": person.name,
        "education": person.education,
        "department": person.department,
        "office": person.office,
        "position": person.position,
        "experience": person.experience,
        "contact": person.contact,
        "interview_date": person.interview_date,
        "interview_status": person.interview_status,
        "interviewer": person.interviewer,
        "source": person.source,
        "referred_by": person.referred_by,
        "remark": person.remark,
        "final_status": person.final_status,
        "expected_ctc": person.expected_ctc,
        "month_year": person.interview_date.strftime("%b %Y"),
    }


def _saved(person):
    """Dictionary -> the JSON snapshot shape (date as text, no Month & Year)."""
    saved = _to_dict(person)
    saved["interview_date"] = person.interview_date.isoformat()
    saved.pop("month_year", None)
    return saved
#-------------- End of the code ------------------------------


#-------------- Start Code for Reading candidates -----------------
def get_candidates(today=None):
    """All candidates as dictionaries, ordered by Sr. No."""
    return [_to_dict(person) for person in Candidate.objects.all()]


def get_candidate(sr_no):
    person = Candidate.objects.filter(sr_no=sr_no).first()
    return _to_dict(person) if person else None


def contact_digits(contact):
    return re.sub(r"\D", "", str(contact))


def existing_keys():
    """{(contact digits, interview date): sr_no} used to stop duplicate entries."""
    return {(contact_digits(person.contact), person.interview_date): person.sr_no
            for person in Candidate.objects.only("sr_no", "contact", "interview_date")}
#-------------- End of the code ------------------------------


#-------------- Start Code for Saving candidates -----------------
def _next_sequence():
    """The Sr. No. counter inside the current transaction; it only ever grows."""
    sequence = Sequence.objects.select_for_update().filter(name=SEQUENCE_NAME).first()
    highest = Candidate.objects.order_by("-sr_no").values_list("sr_no", flat=True).first() or 0
    if sequence is None:
        sequence = Sequence.objects.create(name=SEQUENCE_NAME, value=highest)
    elif sequence.value < highest:
        sequence.value = highest
        sequence.save(update_fields=["value"])
    return sequence


def add_candidates(clean_rows):
    """Save one or many new candidates with automatic Sr. No. values."""
    added = []
    with transaction.atomic():
        sequence = _next_sequence()
        for row in clean_rows:
            sequence.value += 1
            sequence.save(update_fields=["value"])
            person = Candidate(sr_no=sequence.value, **{key: row[key] for key in CANDIDATE_FIELDS})
            person.save()
            added.append(_to_dict(person))
    return added


def add_candidate(clean_row):
    return add_candidates([clean_row])[0]


def update_candidate(sr_no, changes):
    """Change some fields of one saved candidate. Returns the updated dictionary or None."""
    with transaction.atomic():
        person = Candidate.objects.select_for_update().filter(sr_no=sr_no).first()
        if person is None:
            return None
        for key, value in changes.items():
            if key in CANDIDATE_FIELDS:
                setattr(person, key, value)
        person.save()
        return _to_dict(person)


def delete_candidate(sr_no):
    """Remove one candidate. The Sr. No. counter is NOT lowered, so the number is never reused."""
    with transaction.atomic():
        person = Candidate.objects.filter(sr_no=sr_no).first()
        if person is None:
            return None
        removed = _to_dict(person)
        person.delete()
        return removed


def record_version(sr_no):
    """Short fingerprint of one candidate, so the Edit form can refuse a stale save."""
    person = Candidate.objects.filter(sr_no=sr_no).first()
    if person is None:
        return None
    saved = _saved(person)
    return hashlib.sha1(json.dumps(saved, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]
#-------------- End of the code ------------------------------


#-------------- Start Code for Dropdown lists and the (+) button -----------------
def same_text(text):
    return re.sub(r"[^0-9a-z\u0900-\u097f]", "", text.lower())


def option_extras(field):
    """Values added with (+). The built-in starting offices are not counted as additions."""
    builtin = {same_text(value) for value in DEFAULT_OPTIONS.get(field, [])}
    values = OptionValue.objects.filter(field=field).values_list("value", flat=True)
    return [value for value in values if same_text(value) not in builtin]


def option_lists(selected=None):
    """All choices of every (+) field: values used by candidates + added values + the referral source."""
    lists = {}
    for field in OPTION_FIELDS:
        values = set(Candidate.objects.exclude(**{f"{field}__isnull": True})
                     .exclude(**{field: ""}).values_list(field, flat=True))
        values.update(option_extras(field))
        if field == "source":
            values.add(REFERRAL_SOURCE)
        if selected and selected.get(field):
            values.add(selected[field])
        lists[field] = sorted((v for v in values if v.lower() not in PLACEHOLDER_VALUES), key=str.lower)
    return lists


def _is_protected(field, value):
    return field == "source" and same_text(value) == same_text(REFERRAL_SOURCE)


_PROTECTED_TEXT = "The portal uses this name for the Referred By rule, so it cannot be changed, merged or deleted."


def _check_value(field, value):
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


def add_option(field, value):
    """Add a dropdown choice. Returns (saved value, already existed, error text)."""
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
    for existing in option_lists()[field]:
        if same_text(existing) == same_text(value):
            return existing, True, ""
    try:
        OptionValue.objects.create(field=field, value=value)
    except IntegrityError:
        pass
    return value, False, ""


def _change_candidates(field, old, new):
    return Candidate.objects.filter(**{field: old}).update(**{field: new})


def _drop_extra(field, value):
    deleted, _ = OptionValue.objects.filter(field=field, value=value).delete()
    return bool(deleted)


def rename_option_value(field, old, new):
    """Rename one dropdown value everywhere. Returns (candidates changed, error text)."""
    if field not in OPTION_FIELDS:
        return 0, "Unknown list."
    new, error = _check_value(field, new)
    if error:
        return 0, error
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
    with transaction.atomic():
        changed = _change_candidates(field, old, new)
        if _drop_extra(field, old):
            OptionValue.objects.get_or_create(field=field, value=new)
    return changed, ""


def merge_option_values(field, old, target):
    """Move every candidate from `old` to `target`, then remove `old`."""
    if field not in OPTION_FIELDS:
        return 0, "Unknown list."
    existing = option_lists()[field]
    if old not in existing or target not in existing:
        return 0, "One of the two names was not found. It may have been changed by someone else."
    if old == target:
        return 0, "Choose a different name to merge into."
    if _is_protected(field, old) or _is_protected(field, target):
        return 0, _PROTECTED_TEXT
    with transaction.atomic():
        moved = _change_candidates(field, old, target)
        _drop_extra(field, old)
    return moved, ""


def delete_option_value(field, value):
    """Remove an UNUSED dropdown value. Returns error text ('' = deleted)."""
    if field not in OPTION_FIELDS:
        return "Unknown list."
    if value not in option_lists()[field]:
        return f"\u201c{value}\u201d was not found. It may already have been deleted."
    if _is_protected(field, value):
        return _PROTECTED_TEXT
    in_use = Candidate.objects.filter(**{field: value}).count()
    if in_use:
        return (f"\u201c{value}\u201d is used by {in_use} candidate{'s' if in_use != 1 else ''}. "
                "Merge it into another name instead.")
    _drop_extra(field, value)
    return ""
#-------------- End of the code ------------------------------


#-------------- Start Code for demo data, snapshot and reset (tools) -----------------
def seed_demo():
    """Create the demo candidates once, when the Candidate table is empty. Returns how many were added."""
    if Candidate.objects.exists():
        return 0
    rows = []
    for person in _demo_candidates():
        row = dict(person)
        row.pop("sr_no", None)
        row.pop("month_year", None)
        rows.append(row)
    return len(add_candidates(rows))


def export_snapshot():
    """The whole candidate table in the JSON file shape (used by the backup tool)."""
    people = list(Candidate.objects.all())
    highest = max((p.sr_no for p in people), default=0)
    return {
        "version": 1,
        "next_sr_no": highest + 1,
        "candidates": [_saved(p) for p in people],
    }


def import_snapshot(doc):
    """Insert candidates from a JSON snapshot, skipping Sr. No. values that already exist."""
    if not isinstance(doc, dict):
        raise ValueError("The snapshot is not a Recruitment Tracker data file.")
    rows = doc.get("candidates", [])
    if not isinstance(rows, list):
        raise ValueError("The snapshot has no candidate list.")
    added = 0
    with transaction.atomic():
        for item in rows:
            try:
                sr_no = int(item["sr_no"])
                interview_date = date.fromisoformat(str(item["interview_date"])[:10])
            except (KeyError, TypeError, ValueError):
                continue
            if Candidate.objects.filter(sr_no=sr_no).exists():
                continue
            values = {key: (item.get(key) or "") for key in CANDIDATE_FIELDS if key != "interview_date"}
            try:
                values["expected_ctc"] = float(values.get("expected_ctc") or 0)
            except (TypeError, ValueError):
                values["expected_ctc"] = 0
            Candidate.objects.create(sr_no=sr_no, interview_date=interview_date, **values)
            added += 1
        highest = Candidate.objects.order_by("-sr_no").values_list("sr_no", flat=True).first() or 0
        Sequence.objects.update_or_create(name=SEQUENCE_NAME, defaults={"value": highest})
    return added


def reset(seed_demo_data=False):
    """Remove every candidate and dropdown choice (tool: reset demo data)."""
    from .models import Document
    Document.objects.all().delete()
    Candidate.objects.all().delete()
    OptionValue.objects.all().delete()
    Sequence.objects.filter(name=SEQUENCE_NAME).delete()
    if seed_demo_data:
        seed_demo()
#-------------- End of the code ------------------------------


#-------------- Start Code for Names used by the rest of the portal -----------------
# clean_text is imported by views via data_store; keep it available here too.
__all__ = [
    "get_candidates", "get_candidate", "contact_digits", "existing_keys", "add_candidates",
    "add_candidate", "update_candidate", "delete_candidate", "record_version", "option_extras",
    "same_text", "option_lists", "add_option", "rename_option_value", "merge_option_values",
    "delete_option_value", "clean_text", "seed_demo", "export_snapshot", "import_snapshot", "reset",
]
#-------------- End of the code ------------------------------
