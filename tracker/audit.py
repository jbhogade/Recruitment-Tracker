# ==========================================================================
# File : tracker/audit.py
# What : Activity trail: records who changed a candidate, document, master list
#        value, login or setting, with the old / new values. Written from the
#        views with audit.record(...); never blocks a save when it fails.
# ==========================================================================

#-------------- Start Code for Imports, labels and limits -----------------
import json
import logging
from math import ceil

from django.conf import settings
from django.db import DatabaseError
from django.db.models import Q

from .models import AuditEntry

logger = logging.getLogger("tracker.audit")

PER_PAGE = 50
MAX_CHANGES = 4000                 # characters kept in the JSON detail

ACTION_LABELS = {
    "candidate_add": "Candidate added",
    "candidate_edit": "Candidate edited",
    "candidate_status": "Status changed",
    "interview_update": "Interview updated",
    "candidate_delete": "Candidate deleted",
    "document_add": "Document added",
    "document_delete": "Document deleted",
    "document_infected": "Document refused: virus scan",
    "document_scan_error": "Document refused: scan failed",
    "import_add": "Candidates imported",
    "master_add": "Master list value added",
    "master_rename": "Master list renamed",
    "master_merge": "Master list merged",
    "master_delete": "Master list value deleted",
    "settings_save": "Settings changed",
    "user_add": "Login created",
    "user_edit": "Login edited",
    "sql_backup": "SQL Server backup",
    "backup_zip": "Backup downloaded",
}

FIELD_LABELS = {
    "name": "Name", "education": "Education", "department": "Department", "office": "Office / Location",
    "position": "Position",
    "experience": "Fresher / Experienced", "contact": "Contact No.", "interview_date": "Interview date",
    "interview_status": "Interview Status", "interviewer": "Interviewer", "source": "Reference / Source",
    "referred_by": "Referred By", "remark": "Remark", "final_status": "Final Status",
    "expected_ctc": "Expected CTC",
}
#-------------- End of the code ------------------------------


#-------------- Start Code for Helpers -----------------
def enabled():
    """The activity trail needs a database and a signed-in person."""
    return bool(getattr(settings, "AUTH_ENABLED", False)) and bool(getattr(settings, "USE_SQL_STORAGE", False))


def label(action):
    return ACTION_LABELS.get(action, action.replace("_", " ").title())


def field_label(key):
    return FIELD_LABELS.get(key, str(key).replace("_", " ").capitalize())


def _text(value):
    if value is None:
        return ""
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _same(old, new):
    if isinstance(old, float) or isinstance(new, float):
        try:
            return abs(float(old) - float(new)) < 0.0001
        except (TypeError, ValueError):
            pass
    return _text(old) == _text(new)


def diff(before, after, fields=None):
    """{field: {old, new}} for the values that really changed."""
    changes = {}
    for key in (fields or after.keys()):
        old, new = before.get(key), after.get(key)
        if not _same(old, new):
            changes[key] = {"old": _text(old), "new": _text(new)}
    return changes


def summarize(changes, limit=3):
    """Short text for the table: 'Department IT -> HR; Final Status Pending -> Selected'."""
    parts = []
    for key, pair in list(changes.items())[:limit]:
        old = pair.get("old") or "-"
        new = pair.get("new") or "-"
        parts.append(f"{field_label(key)} {old} \u2192 {new}")
    if len(changes) > limit:
        parts.append(f"+{len(changes) - limit} more")
    return "; ".join(parts)
#-------------- End of the code ------------------------------


#-------------- Start Code for Writing one entry -----------------
def record(request, action, summary, sr_no=None, target="", changes=None):
    """Save one activity row. A database problem is logged, never shown to the person."""
    if not enabled():
        return None
    user = getattr(request, "user", None)
    actor = user if user is not None and user.is_authenticated else None
    name = actor.get_username() if actor else "system"
    role = ""
    if actor is not None:
        role = getattr(getattr(actor, "profile", None), "role", "") or ""
    detail = ""
    if changes:
        try:
            detail = json.dumps(changes, ensure_ascii=False, default=str)
        except (TypeError, ValueError):
            detail = str(changes)
        detail = detail[:MAX_CHANGES]
    try:
        entry = AuditEntry.objects.create(
            actor=actor, actor_name=name, actor_role=role, action=action, sr_no=sr_no,
            target=(target or "")[:150], summary=(summary or label(action))[:300], changes=detail,
        )
    except DatabaseError:
        logger.exception("Could not write the activity entry %s", action)
        return None
    # The permanent Admin report keeps the same activity with the IP address (never blocks the save).
    from . import log_report
    log_report.record(request, action, entry.summary, sr_no=sr_no, target=target, changes=changes)
    return entry
#-------------- End of the code ------------------------------


#-------------- Start Code for Reading entries -----------------
def for_candidate(sr_no, limit=30):
    """Newest first, for the History panel on the candidate page."""
    if not enabled():
        return []
    try:
        return list(AuditEntry.objects.filter(sr_no=sr_no)[:limit])
    except DatabaseError:
        return []


def search(query="", action="", page=1, per_page=PER_PAGE):
    """One page of activity, newest first. query searches summary, target and username."""
    empty = {"items": [], "total": 0, "page": 1, "pages": 1, "query": query, "action": action}
    if not enabled():
        return empty
    rows = AuditEntry.objects.all()
    text = (query or "").strip()
    if text:
        rows = rows.filter(Q(summary__icontains=text) | Q(target__icontains=text) | Q(actor_name__icontains=text))
    if action:
        rows = rows.filter(action=action)
    try:
        total = rows.count()
        pages = max(1, ceil(total / per_page))
        page = min(max(1, int(page or 1)), pages)
        items = list(rows[(page - 1) * per_page:page * per_page])
    except (DatabaseError, ValueError):
        return empty
    return {"items": items, "total": total, "page": page, "pages": pages, "query": text, "action": action}
#-------------- End of the code ------------------------------
