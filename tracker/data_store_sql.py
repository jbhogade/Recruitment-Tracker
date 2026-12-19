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
import os
import re
from datetime import date, datetime

from django.conf import settings
from django.db import IntegrityError, transaction

from .candidate_rules import (DEFAULT_OPTIONS, OPTION_FIELDS, PLACEHOLDER_VALUES, REFERRAL_SOURCE,
                              clean_text)
from .dummy_data import get_candidates as _demo_candidates
from .models import Candidate, Document, OptionValue, Sequence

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


def candidate_sr_nos():
    """The Sr. No. values that still exist (used so History / Admin Report link only to saved candidates)."""
    return set(Candidate.objects.values_list("sr_no", flat=True))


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


def _exported_document(item):
    return {
        "id": item.id, "sr_no": item.candidate_id, "doc_type": item.doc_type, "title": item.title,
        "original_name": item.original_name, "stored_name": item.stored_name, "ext": item.ext,
        "size": item.size, "uploaded_at": item.uploaded_at.isoformat(timespec="seconds"),
    }


def _snapshot_next_sr_no(people=None):
    """Next free Sr. No. Counter row can be above the highest remaining row after a delete."""
    highest = max((p.sr_no for p in people), default=0) if people is not None else (
        Candidate.objects.order_by("-sr_no").values_list("sr_no", flat=True).first() or 0)
    counter = Sequence.objects.filter(name=SEQUENCE_NAME).values_list("value", flat=True).first() or 0
    return max(highest + 1, counter + 1)


def export_snapshot():
    """The whole candidate table plus dropdown values and document metadata (used by the backup tool)."""
    people = list(Candidate.objects.all())
    return {
        "version": 2,
        "next_sr_no": _snapshot_next_sr_no(people),
        "candidates": [_saved(p) for p in people],
        "option_values": [{"field": item.field, "value": item.value}
                          for item in OptionValue.objects.order_by("field", "value")],
        "documents": [_exported_document(item) for item in Document.objects.order_by("uploaded_at")],
    }


def _snapshot_parts(doc):
    """Validate a snapshot before anything is changed. Returns clean candidates, options and documents."""
    if not isinstance(doc, dict):
        raise ValueError("The snapshot is not a Recruitment Tracker data file.")
    rows = doc.get("candidates", [])
    if not isinstance(rows, list):
        raise ValueError("The snapshot has no candidate list.")
    clean, seen = [], set()
    for item in rows:
        if not isinstance(item, dict):
            raise ValueError("The snapshot has a damaged candidate row.")
        try:
            sr_no = int(item["sr_no"])
            interview_date = date.fromisoformat(str(item["interview_date"])[:10])
        except (KeyError, TypeError, ValueError) as problem:
            raise ValueError("The snapshot has a candidate row with a missing or wrong Sr. No. / date.") from problem
        if sr_no <= 0 or sr_no in seen:
            raise ValueError("The snapshot has a repeated or invalid Sr. No.")
        seen.add(sr_no)
        values = {key: (item.get(key) or "") for key in CANDIDATE_FIELDS if key != "interview_date"}
        try:
            values["expected_ctc"] = float(values.get("expected_ctc") or 0)
        except (TypeError, ValueError) as problem:
            raise ValueError("The snapshot has a candidate with a wrong Expected CTC.") from problem
        clean.append({"sr_no": sr_no, "interview_date": interview_date, **values})

    option_rows = doc.get("option_values", [])
    if not isinstance(option_rows, list):
        raise ValueError("The snapshot has a damaged dropdown list.")
    options, option_seen = [], set()
    for item in option_rows:
        if not isinstance(item, dict):
            raise ValueError("The snapshot has a damaged dropdown value.")
        field, value = str(item.get("field") or "").strip(), str(item.get("value") or "").strip()
        if not field or not value or len(field) > 20 or len(value) > 80:
            raise ValueError("The snapshot has an invalid dropdown value.")
        if (field, value) not in option_seen:
            option_seen.add((field, value))
            options.append((field, value))

    document_rows = doc.get("documents", [])
    if not isinstance(document_rows, list):
        raise ValueError("The snapshot has a damaged document list.")
    document_clean, document_seen = [], set()
    for item in document_rows:
        if not isinstance(item, dict):
            raise ValueError("The snapshot has a damaged document row.")
        doc_id, stored_name = str(item.get("id") or ""), str(item.get("stored_name") or "")
        try:
            sr_no = int(item["sr_no"])
            size = int(item.get("size") or 0)
            uploaded_at = datetime.fromisoformat(str(item["uploaded_at"]))
        except (KeyError, TypeError, ValueError) as problem:
            raise ValueError("The snapshot has a document row with a missing or wrong Sr. No. / size / time.") from problem
        if len(doc_id) != 16 or not re.fullmatch(r"[0-9a-f]{16}", doc_id) or doc_id in document_seen:
            raise ValueError("The snapshot has an invalid or repeated document id.")
        if not stored_name or stored_name != os.path.basename(stored_name) or ".." in stored_name:
            raise ValueError("The snapshot has an invalid document file name.")
        document_seen.add(doc_id)
        document_clean.append({
            "id": doc_id, "sr_no": sr_no, "doc_type": str(item.get("doc_type") or "Other")[:40],
            "title": str(item.get("title") or "")[:80], "original_name": str(item.get("original_name") or "")[:150],
            "stored_name": stored_name[:150], "ext": str(item.get("ext") or "")[:10],
            "size": max(0, size), "uploaded_at": uploaded_at,
        })

    highest = max((row["sr_no"] for row in clean), default=0)
    try:
        saved_next = int(doc.get("next_sr_no") or 0)
    except (TypeError, ValueError):
        saved_next = 0
    return clean, options, document_clean, max(highest + 1, saved_next)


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
        try:
            saved_next = int(doc.get("next_sr_no") or 0)
        except (TypeError, ValueError):
            saved_next = 0
        wanted = max(highest, saved_next - 1)
        sequence = Sequence.objects.select_for_update().filter(name=SEQUENCE_NAME).first()
        if sequence is None:
            Sequence.objects.create(name=SEQUENCE_NAME, value=wanted)
        elif sequence.value < wanted:
            sequence.value = wanted
            sequence.save(update_fields=["value"])
    return added


def restore_snapshot(doc):
    """Replace every candidate, dropdown value and document row from one snapshot, atomically.
    Document rows are restored only when their file is still on disk; files are never deleted."""
    clean, options, document_rows, next_sr_no = _snapshot_parts(doc)
    known_ids = {row["sr_no"] for row in clean}
    documents_added = documents_skipped = 0
    with transaction.atomic():
        Document.objects.all().delete()
        Candidate.objects.all().delete()
        OptionValue.objects.all().delete()
        Sequence.objects.filter(name=SEQUENCE_NAME).delete()
        for row in clean:
            Candidate.objects.create(**row)
        if options:
            OptionValue.objects.bulk_create([OptionValue(field=f, value=v) for f, v in options])
        for item in document_rows:
            if item["sr_no"] not in known_ids:
                documents_skipped += 1
                continue
            path = settings.DATA_DIR / "documents" / f"{item['sr_no']:06d}" / item["stored_name"]
            if not path.is_file():
                documents_skipped += 1
                continue
            Document.objects.create(candidate_id=item["sr_no"], **{
                key: item[key] for key in ("id", "doc_type", "title", "original_name", "stored_name",
                                           "ext", "size", "uploaded_at")})
            documents_added += 1
        highest = max((row["sr_no"] for row in clean), default=0)
        Sequence.objects.create(name=SEQUENCE_NAME, value=max(highest, next_sr_no - 1))
    return {"candidates": len(clean), "options": len(options), "documents": documents_added,
            "documents_skipped": documents_skipped}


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
    "delete_option_value", "clean_text", "seed_demo", "export_snapshot", "import_snapshot",
    "restore_snapshot", "reset",
]
#-------------- End of the code ------------------------------
