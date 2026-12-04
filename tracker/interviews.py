# ==========================================================================
# File : tracker/interviews.py
# What : Everything behind the Interviews page (schedule view):
#        - key numbers (today, next 7 days, needs update, awaiting decision)
#        - Agenda view : interviews grouped by day
#        - Calendar view: one month grid
#        - filters (interviewer, department, interview status) and ranges
# Note  : there is one interview per candidate record (date, status,
#         interviewer). There is no interview TIME field yet.
# ==========================================================================

#-------------- Start Code for Imports and settings -----------------
from calendar import Calendar
from datetime import date, timedelta
from urllib.parse import urlencode

from .data_store import get_candidates, option_lists
from .dummy_data import FINAL_STATUSES, INTERVIEW_STATUSES
from .services import _page_numbers, _slug

PAGE_SIZE = 40                                   # interviews per page in the Agenda view
OPEN_STATUSES = ("Scheduled", "Rescheduled")     # interview still to happen (or not yet updated)

# (key in the web address ?range=..., label on the button)
RANGES = [
    ("upcoming", "Upcoming"),
    ("today",    "Today"),
    ("week",     "Next 7 days"),
    ("month",    "This month"),
    ("overdue",  "Needs update"),
    ("awaiting", "Awaiting decision"),
    ("past30",   "Last 30 days"),
    ("all",      "All"),
]
NEWEST_FIRST = ("past30", "all")                 # these ranges list the latest interview first

# Dropdown filters: (record key = ?name= in the address, label)
FILTER_FIELDS = [
    ("interviewer",      "Interviewer"),
    ("department",       "Department"),
    ("interview_status", "Interview status"),
]
#-------------- End of the code ------------------------------


#-------------- Start Code for Range rules -----------------
def _days_from(person, today):
    """Whole days from today to the interview (negative = in the past)."""
    return (person["interview_date"] - today).days


def _matches(person, key, today, day):
    """Does this interview belong to the chosen range?"""
    days = _days_from(person, today)
    status = person["interview_status"]
    if key == "day":
        return person["interview_date"] == day
    if key == "upcoming":
        return days >= 0
    if key == "today":
        return days == 0
    if key == "week":                            # same rule as the Dashboard "next 7 days"
        return 0 <= days <= 7 and status in OPEN_STATUSES
    if key == "month":
        d = person["interview_date"]
        return (d.year, d.month) == (today.year, today.month)
    if key == "overdue":                         # date passed but still Scheduled / Rescheduled
        return days < 0 and status in OPEN_STATUSES
    if key == "awaiting":                        # interview done, no decision yet
        return status == "Completed" and person["final_status"] == "Pending"
    if key == "past30":
        return -30 <= days <= 0
    return True                                  # "all"


def _when_text(days):
    if days == 0:
        return "Today"
    if days == 1:
        return "Tomorrow"
    if days == -1:
        return "Yesterday"
    return f"in {days} days" if days > 0 else f"{-days} days ago"
#-------------- End of the code ------------------------------


#-------------- Start Code for Row formatting -----------------
def _row(person, today, here):
    """One interview prepared for the template."""
    days = _days_from(person, today)
    return {
        "sr_no": person["sr_no"],
        "name": person["name"],
        "position": person["position"],
        "department": person["department"],
        "contact": person["contact"],
        "interviewer": person["interviewer"],
        "date_iso": person["interview_date"].isoformat(),
        "date_text": person["interview_date"].strftime("%a, %d %b %Y"),
        "when": _when_text(days),
        "interview_status": person["interview_status"],
        "interview_slug": _slug(person["interview_status"]),
        "final_status": person["final_status"],
        "final_slug": _slug(person["final_status"]),
        "needs_update": days < 0 and person["interview_status"] in OPEN_STATUSES,
        "selected_interviewer": "" if person["interviewer"] == "Not assigned" else person["interviewer"],
        "here": here,                            # where to return after "Update"
    }
#-------------- End of the code ------------------------------


#-------------- Start Code for Main builder -----------------
def build_interviews_context(params, today=None, here=""):
    """Prepare the Interviews page. `params` = web address options (request.GET)."""
    today = today or date.today()
    everyone = get_candidates()

    # ---- 1. Read the address ----
    active = {key: params.get(key, "").strip() for key, _ in FILTER_FIELDS if params.get(key, "").strip()}
    view = "calendar" if params.get("view") == "calendar" else "agenda"
    range_key = params.get("range", "upcoming")
    if range_key not in dict(RANGES):
        range_key = "upcoming"
    day = None
    try:
        day = date.fromisoformat(params.get("date", ""))
        range_key = "day"                        # one chosen day (from the calendar)
    except ValueError:
        pass

    # ---- 2. Filters (apply to both views) ----
    people = [p for p in everyone if all(str(p[k]) == v for k, v in active.items())]

    def link(**extra):
        data = {**active, **extra}
        return "?" + urlencode({k: v for k, v in data.items() if v})

    # ---- 3. Key numbers (all interviews, filters not applied) ----
    stats = [
        {"label": "Today", "value": sum(_matches(p, "today", today, None) for p in everyone), "url": link(range="today")},
        {"label": "Next 7 days", "value": sum(_matches(p, "week", today, None) for p in everyone), "url": link(range="week")},
        {"label": "Need an update", "value": sum(_matches(p, "overdue", today, None) for p in everyone), "url": link(range="overdue"),
         "hint": "date passed, still Scheduled", "alert": True},
        {"label": "Awaiting decision", "value": sum(_matches(p, "awaiting", today, None) for p in everyone), "url": link(range="awaiting"),
         "hint": "interviewed, final status Pending"},
    ]
    for s in stats:
        s["alert"] = bool(s.get("alert") and s["value"])

    # ---- 4. Range buttons (with counts) ----
    ranges = [{"key": k, "label": label, "count": sum(_matches(p, k, today, None) for p in people),
               "url": link(range=k), "is_current": k == range_key} for k, label in RANGES]

    context = {
        "today_label": today.strftime("%A, %d %B %Y"),
        "view": view,
        "range_key": range_key,
        "ranges": ranges,
        "stats": stats,
        "has_filters": bool(active),
        "agenda_url": link(range=params.get("range", "") if range_key != "day" else "") ,
        "calendar_url": link(view="calendar"),
        "clear_url": "?" + urlencode({"view": view} if view == "calendar" else {}),
        "filters": [{"name": key, "label": label, "selected": active.get(key, ""),
                     "options": _filter_options(everyone, key)} for key, label in FILTER_FIELDS],
        "interviewer_choices": option_lists()["interviewer"],
        "interview_statuses": INTERVIEW_STATUSES,
        "final_statuses": FINAL_STATUSES,
        "keep": {"view": view, "range": range_key if range_key != "day" else "",
                 "date": params.get("date", "") if range_key == "day" else "",
                 "month": params.get("month", "")},
    }

    if view == "calendar":
        context.update(_calendar(people, params, today, link))
    else:
        context.update(_agenda(people, params, today, range_key, day, link, here))
    return context
#-------------- End of the code ------------------------------


#-------------- Start Code for Filter dropdown options -----------------
def _filter_options(everyone, key):
    if key == "interview_status":
        return list(INTERVIEW_STATUSES)
    return sorted({p[key] for p in everyone if p[key]})
#-------------- End of the code ------------------------------


#-------------- Start Code for Agenda view (grouped by day) -----------------
def _agenda(people, params, today, range_key, day, link, here):
    chosen = sorted((p for p in people if _matches(p, range_key, today, day)),
                    key=lambda p: (p["interview_date"], p["name"].lower()),
                    reverse=range_key in NEWEST_FIRST)
    total = len(chosen)
    last_page = max(1, -(-total // PAGE_SIZE))
    try:
        page = min(max(int(params.get("page", 1)), 1), last_page)
    except ValueError:
        page = 1
    first = (page - 1) * PAGE_SIZE
    shown = chosen[first:first + PAGE_SIZE]

    groups = []                                          # [{date_text, when, rows: [...]}]
    for person in shown:
        row = _row(person, today, here)
        if not groups or groups[-1]["date_iso"] != row["date_iso"]:
            groups.append({"date_iso": row["date_iso"], "date_text": row["date_text"], "when": row["when"], "rows": []})
        groups[-1]["rows"].append(row)

    base = {"range": "" if range_key == "day" else range_key, "date": day.isoformat() if day else ""}
    return {
        "groups": groups,
        "result_count": total,
        "showing_from": first + 1 if total else 0,
        "showing_to": first + len(shown),
        "pages": [{"number": n, "url": link(**base, page=n), "is_current": n == page} if n else None
                  for n in _page_numbers(page, last_page)],
        "prev_url": link(**base, page=page - 1) if page > 1 else "",
        "next_url": link(**base, page=page + 1) if page < last_page else "",
        "day_text": day.strftime("%A, %d %B %Y") if day else "",
    }
#-------------- End of the code ------------------------------


#-------------- Start Code for Calendar view (one month, Monday first) -----------------
def _calendar(people, params, today, link):
    try:
        year, month = (int(x) for x in params.get("month", "").split("-"))
        first_day = date(year, month, 1)
    except ValueError:
        first_day = today.replace(day=1)

    by_day = {}
    for person in people:
        by_day.setdefault(person["interview_date"], []).append(person)

    weeks = []
    for week in Calendar(firstweekday=0).monthdatescalendar(first_day.year, first_day.month):
        cells = []
        for d in week:
            items = sorted(by_day.get(d, []), key=lambda p: p["name"].lower())
            cells.append({
                "day": d.day,
                "in_month": d.month == first_day.month,
                "is_today": d == today,
                "date_iso": d.isoformat(),
                "url": link(date=d.isoformat()),
                "total": len(items),
                "items": [{"sr_no": p["sr_no"], "name": p["name"], "slug": _slug(p["interview_status"]),
                           "status": p["interview_status"]} for p in items[:3]],
                "more": max(len(items) - 3, 0),
            })
        weeks.append(cells)

    previous_month = (first_day - timedelta(days=1)).replace(day=1)
    next_month = (first_day + timedelta(days=32)).replace(day=1)
    month_total = sum(c["total"] for w in weeks for c in w if c["in_month"])
    return {
        "weeks": weeks,
        "month_title": first_day.strftime("%B %Y"),
        "month_total": month_total,
        "prev_month_url": link(view="calendar", month=previous_month.strftime("%Y-%m")),
        "next_month_url": link(view="calendar", month=next_month.strftime("%Y-%m")),
        "this_month_url": link(view="calendar"),
        "weekdays": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    }
#-------------- End of the code ------------------------------
