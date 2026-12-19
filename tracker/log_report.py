# ==========================================================================
# File : tracker/log_report.py
# What : Admin Report / Log Report. Every portal activity is written to the
#        PortalLog table: who did what, when and from which IP address.
#        Sign-ins, sign-outs, wrong passwords, locks, profile changes, refused
#        actions and every change recorded by tracker/audit.py are kept here.
#        The page is Admin only and read only: the report can be downloaded
#        (CSV / XLSX / XLS), never cleared or removed.
# ==========================================================================

#-------------- Start Code for Imports, labels and limits -----------------
import json
import logging
from datetime import date, datetime, time, timedelta
from math import ceil

from django.conf import settings
from django.db import DatabaseError
from django.db.models import Q
from django.utils import timezone

from .models import PortalLog

logger = logging.getLogger("tracker.log_report")

PER_PAGE = 50
MAX_CHANGES = 4000

CATEGORY_LABELS = {
    "sign_in":  "Sign-in / Profile",
    "candidates": "Candidates & Interviews",
    "documents": "Documents",
    "master_lists": "Master Lists",
    "settings": "Settings",
    "users": "Users",
    "backup": "Backup",
    "security": "Refused actions",
    "other": "Other",
}

# Kept here so the report has its own labels; audit labels are used as they are.
ACTION_LABELS = {
    "login": "Signed in",
    "logout": "Signed out",
    "login_failed": "Wrong password",
    "login_locked": "Sign-in locked",
    "admin_recovery": "Admin recreated",
    "profile_save": "Profile saved",
    "access_denied": "Action refused (role)",
    "log_report_download": "Admin Report downloaded",
}

# Which category an action belongs to (unknown actions -> other).
_ACTION_CATEGORY = {
    "login": "sign_in", "logout": "sign_in", "login_failed": "sign_in",
    "login_locked": "sign_in", "admin_recovery": "sign_in", "profile_save": "sign_in",
    "access_denied": "security", "log_report_download": "security",
    "candidate_add": "candidates", "candidate_edit": "candidates", "candidate_status": "candidates",
    "interview_update": "candidates", "candidate_delete": "candidates", "import_add": "candidates",
    "document_add": "documents", "document_delete": "documents", "document_infected": "documents",
    "document_scan_error": "documents",
    "master_add": "master_lists", "master_rename": "master_lists", "master_merge": "master_lists",
    "master_delete": "master_lists",
    "settings_save": "settings",
    "user_add": "users", "user_edit": "users",
    "sql_backup": "backup", "backup_zip": "backup",
}
#-------------- End of the code ------------------------------


#-------------- Start Code for Helpers -----------------
def enabled():
    """The log report needs a database and a signed-in person (same rule as Activity)."""
    return bool(getattr(settings, "AUTH_ENABLED", False)) and bool(getattr(settings, "USE_SQL_STORAGE", False))


def category_for(action):
    return _ACTION_CATEGORY.get(action, "other")


def category_label(category):
    return CATEGORY_LABELS.get(category, CATEGORY_LABELS["other"])


def label(action):
    if action in ACTION_LABELS:
        return ACTION_LABELS[action]
    from . import audit
    return audit.label(action)


def _all_action_labels():
    from . import audit
    merged = dict(audit.ACTION_LABELS)
    merged.update(ACTION_LABELS)
    return merged


def action_choices():
    """[(action key, label)] sorted by label for the filter drop-down."""
    return sorted(_all_action_labels().items(), key=lambda pair: pair[1].lower())


def category_choices():
    return [(key, text) for key, text in CATEGORY_LABELS.items()]


def _text(value):
    if value is None:
        return ""
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _changes_json(changes):
    if not changes:
        return ""
    try:
        detail = json.dumps(changes, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        detail = str(changes)
    return detail[:MAX_CHANGES]
#-------------- End of the code ------------------------------


#-------------- Start Code for Writing one log row -----------------
def record(request, action, summary, sr_no=None, target="", changes=None, category=None,
           actor_name="", actor_role="", ip=""):
    """Add one permanent log row. A database problem is logged, never shown to the person."""
    if not enabled():
        return None
    user = getattr(request, "user", None) if request is not None else None
    actor = user if user is not None and getattr(user, "is_authenticated", False) else None
    name = (actor_name or (actor.get_username() if actor else "system"))[:150]
    role = actor_role or ""
    if actor is not None and not role:
        role = getattr(getattr(actor, "profile", None), "role", "") or ""
    if not ip and request is not None:
        from . import login_guard
        ip = login_guard.client_ip(request)
    try:
        return PortalLog.objects.create(
            actor=actor,
            actor_name=name,
            actor_role=role,
            ip=(ip or "")[:45],
            action=(action or "other")[:40],
            category=category or category_for(action),
            sr_no=sr_no,
            target=(target or "")[:150],
            summary=(summary or label(action))[:300],
            changes=_changes_json(changes),
        )
    except DatabaseError:
        logger.exception("Could not write the log report entry %s", action)
        return None
#-------------- End of the code ------------------------------


#-------------- Start Code for Reading the report -----------------
def _iso_date(text):
    try:
        return date.fromisoformat((text or "").strip())
    except (TypeError, ValueError):
        return None


def _filters(params):
    query = (params.get("q", "") or "").strip()
    category = (params.get("category", "") or "").strip()
    if category not in CATEGORY_LABELS:
        category = ""
    action = (params.get("action", "") or "").strip()
    if action and action not in _all_action_labels():
        action = ""
    date_from = _iso_date(params.get("date_from", ""))
    date_to = _iso_date(params.get("date_to", ""))
    return {"query": query, "category": category, "action": action,
            "date_from": date_from, "date_to": date_to}


def _apply_filters(rows, filters):
    text = filters["query"]
    if text:
        rows = rows.filter(Q(summary__icontains=text) | Q(target__icontains=text)
                           | Q(actor_name__icontains=text) | Q(ip__icontains=text))
    if filters["category"]:
        rows = rows.filter(category=filters["category"])
    if filters["action"]:
        rows = rows.filter(action=filters["action"])
    tz = timezone.get_current_timezone()
    if filters["date_from"]:
        start = timezone.make_aware(datetime.combine(filters["date_from"], time.min), tz)
        rows = rows.filter(created_at__gte=start)
    if filters["date_to"]:
        end = timezone.make_aware(datetime.combine(filters["date_to"] + timedelta(days=1), time.min), tz)
        rows = rows.filter(created_at__lt=end)
    return rows


def search(params, page=1, per_page=PER_PAGE):
    """One page of the log report, newest first. params = request.GET."""
    empty = {"items": [], "total": 0, "page": 1, "pages": 1,
             "query": "", "category": "", "action": "", "date_from": "", "date_to": "",
             "has_filters": False}
    if not enabled():
        return empty
    filters = _filters(params)
    rows = _apply_filters(PortalLog.objects.all(), filters)
    try:
        total = rows.count()
        pages = max(1, ceil(total / per_page))
        page = min(max(1, int(page or 1)), pages)
        items = list(rows[(page - 1) * per_page:page * per_page])
    except (DatabaseError, ValueError):
        return empty
    return {
        "items": items, "total": total, "page": page, "pages": pages,
        "query": filters["query"], "category": filters["category"], "action": filters["action"],
        "date_from": filters["date_from"].isoformat() if filters["date_from"] else "",
        "date_to": filters["date_to"].isoformat() if filters["date_to"] else "",
        "has_filters": bool(filters["query"] or filters["category"] or filters["action"]
                            or filters["date_from"] or filters["date_to"]),
    }


def _when_text(moment):
    """Local date and time in the report's text form (same in every file type)."""
    if not moment:
        return ""
    return timezone.localtime(moment).strftime("%d %b %Y %H:%M:%S")


EXPORT_HEADINGS = ["When", "Username", "Role", "IP address", "Category", "Action",
                   "Summary", "Target", "Sr. No.", "Details (old / new)"]


def export_row(entry):
    """One PortalLog row -> the values of the downloaded file."""
    return [
        _when_text(entry.created_at),
        entry.actor_name or "",
        entry.role_label,
        entry.ip or "",
        entry.category_label,
        entry.action_label,
        entry.summary,
        entry.target or "",
        entry.sr_no if entry.sr_no is not None else "",
        entry.changes or "",
    ]


def export_rows(params):
    """Every row matching the filters (not only one page) -> (headings, rows)."""
    headings = list(EXPORT_HEADINGS)
    if not enabled():
        return headings, []
    rows = _apply_filters(PortalLog.objects.all(), _filters(params))
    try:
        records = list(rows.order_by("-created_at", "-id"))
    except DatabaseError:
        records = []
    return headings, [export_row(entry) for entry in records]


def query_string(params):
    """Same filters for the Export links (?q=...&category=... etc.)."""
    from urllib.parse import urlencode
    data = {key: params.get(key, "") for key in ("q", "category", "action", "date_from", "date_to")}
    return urlencode({key: value for key, value in data.items() if value})
#-------------- End of the code ------------------------------
