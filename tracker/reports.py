# ==========================================================================
# File : tracker/reports.py
# What : Everything behind the Reports page:
#        - period choice (this month, last 30 days, custom dates ...) and filters
#        - key numbers and the hiring funnel
#        - one table that can be grouped by department, position, source,
#          interviewer, referring employee or month
#        - the rows used for the CSV / XLSX / XLS export
# Words : Interviewed = Interview Status "Completed".  Selected / Joined /
#         Rejected / On hold / Pending = Final Status.
#         Selection rate = (Selected + Joined) / (Selected + Joined + Rejected)
#         Join rate      = Joined / (Selected + Joined)
#         (the same rule as the Dashboard "Selection rate")
# ==========================================================================

#-------------- Start Code for Imports and settings -----------------
from calendar import monthrange
from datetime import date, timedelta
from urllib.parse import urlencode

from django.urls import reverse

from .data_store import get_candidates, option_lists

# (key in the address ?group=, tab title, column heading in the table / file)
GROUPS = [
    ("department",  "By department",         "Department"),
    ("office",      "By office",             "Office / Location"),
    ("position",    "By position",           "Position"),
    ("source",      "By source",             "Reference / Source"),
    ("interviewer", "By interviewer",        "Interviewer"),
    ("referred_by", "By referring employee", "Referring employee"),
    ("month_year",  "By month",              "Month & Year"),
]

# (key in the address ?period=, label)
PERIODS = [
    ("all",        "All dates"),
    ("month",      "This month"),
    ("last_month", "Last month"),
    ("last30",     "Last 30 days"),
    ("quarter",    "This quarter"),
    ("year",       "This year"),
    ("custom",     "Custom dates"),
]

# Key of each metric column (same order as METRIC_HEADINGS); these are the values allowed in ?sort=
METRIC_KEYS = ["candidates", "interviewed", "no_show", "selected", "joined", "rejected", "on_hold", "pending",
               "selection_rate", "join_rate", "avg_ctc"]

# Column headings of the table and of the exported files (after the group column).
METRIC_HEADINGS = ["Candidates", "Interviewed", "No-show", "Selected", "Joined", "Rejected", "On hold", "Pending",
                   "Selection rate (%)", "Join rate (%)", "Average expected CTC (LPA)"]
#-------------- End of the code ------------------------------


#-------------- Start Code for Period -----------------
def _iso(text):
    try:
        return date.fromisoformat((text or "").strip())
    except ValueError:
        return None


def period_range(period, today, date_from="", date_to=""):
    """Returns (start, end, text, error). start / end can be None (= no limit)."""
    first_of_month = today.replace(day=1)
    if period == "month":
        start, end = first_of_month, today.replace(day=monthrange(today.year, today.month)[1])
    elif period == "last_month":
        end = first_of_month - timedelta(days=1)
        start = end.replace(day=1)
    elif period == "last30":
        start, end = today - timedelta(days=30), today
    elif period == "quarter":
        first_month = 3 * ((today.month - 1) // 3) + 1
        start = date(today.year, first_month, 1)
        last_month = first_month + 2
        end = date(today.year, last_month, monthrange(today.year, last_month)[1])
    elif period == "year":
        start, end = date(today.year, 1, 1), date(today.year, 12, 31)
    elif period == "custom":
        start, end = _iso(date_from), _iso(date_to)
        if start and end and start > end:
            return None, None, "All dates", "The \"from\" date is after the \"to\" date, so all dates are shown."
    else:
        start = end = None

    if start and end:
        text = f"{start:%d %b %Y} to {end:%d %b %Y}"
    elif start:
        text = f"from {start:%d %b %Y}"
    elif end:
        text = f"until {end:%d %b %Y}"
    else:
        text = "All dates"
    return start, end, text, ""
#-------------- End of the code ------------------------------


#-------------- Start Code for Previous period (compare with) -----------------
def _quarter_start(day):
    """First day of the quarter `day` is in."""
    first_month = 3 * ((day.month - 1) // 3) + 1
    return date(day.year, first_month, 1)


def _quarter_end(day):
    """Last day of the quarter `day` is in."""
    start = _quarter_start(day)
    last_month = start.month + 2
    return date(start.year, last_month, monthrange(start.year, last_month)[1])


def _period_bounds(period, today, date_from="", date_to=""):
    """Start and end of the chosen period (both can be None = no limit). Same rule as period_range()."""
    first_of_month = today.replace(day=1)
    if period == "month":
        return first_of_month, today.replace(day=monthrange(today.year, today.month)[1])
    if period == "last_month":
        end = first_of_month - timedelta(days=1)
        return end.replace(day=1), end
    if period == "last30":
        return today - timedelta(days=30), today
    if period == "quarter":
        return _quarter_start(today), _quarter_end(today)
    if period == "year":
        return date(today.year, 1, 1), date(today.year, 12, 31)
    if period == "custom":
        start, end = _iso(date_from), _iso(date_to)
        if not start or not end or start > end:
            return None, None
        return start, end
    return None, None


def previous_range(period, today, date_from="", date_to=""):
    """The same length of time just before the chosen period, for the comparison panel.
    Returns (start, end, text) or None when there is nothing to compare (All dates, or a custom
    range without both ends)."""
    start, end = _period_bounds(period, today, date_from, date_to)
    if not start or not end:
        return None
    span = (end - start).days + 1
    prev_end = start - timedelta(days=1)
    prev_start = prev_end - timedelta(days=span - 1)
    return prev_start, prev_end, f"{prev_start:%d %b %Y} to {prev_end:%d %b %Y}"


def comparison_rows(current, previous):
    """Rows for the "Compared with the previous period" panel: label, this period, previous period, change."""
    def shown(key, value):
        if value is None:
            return "\u2013"
        if key in ("selection_rate", "join_rate"):
            return f"{value}%"
        return str(value)

    def change(key, now, before):
        if now is None or before is None:
            return "\u2013"
        diff = now - before
        if key in ("selection_rate", "join_rate"):
            diff = round(diff)
            text = f"{diff:+d} pts" if diff else "0 pts"
        elif key == "avg_ctc":
            text = f"{diff:+.1f}" if diff else "0.0"
        else:
            text = f"{diff:+d}" if diff else "0"
        return text

    rows = []
    for label, key in (("Candidates", "candidates"), ("Interviewed", "interviewed"), ("Selected", "selected"),
                       ("Joined", "joined"), ("Rejected", "rejected"), ("Selection rate", "selection_rate"),
                       ("Join rate", "join_rate"), ("Average expected CTC (LPA)", "avg_ctc")):
        now, before = current.get(key), previous.get(key)
        rows.append({"label": label, "now": shown(key, now), "before": shown(key, before),
                     "change": change(key, now, before)})
    return rows
#-------------- End of the code ------------------------------


#-------------- Start Code for Numbers of one group of candidates -----------------
def _rate(part, whole):
    return round(part / whole * 100) if whole else None


def metrics(rows):
    """All numbers of the table for a list of candidates."""
    final = {status: sum(1 for p in rows if p["final_status"] == status)
             for status in ("Selected", "Joined", "Rejected", "On Hold", "Pending")}
    positive = final["Selected"] + final["Joined"]
    return {
        "candidates": len(rows),
        "interviewed": sum(1 for p in rows if p["interview_status"] == "Completed"),
        "no_show": sum(1 for p in rows if p["interview_status"] == "No Show"),
        "selected": final["Selected"], "joined": final["Joined"], "rejected": final["Rejected"],
        "on_hold": final["On Hold"], "pending": final["Pending"],
        "in_process": final["On Hold"] + final["Pending"],
        "selection_rate": _rate(positive, positive + final["Rejected"]),
        "join_rate": _rate(final["Joined"], positive),
        "avg_ctc": round(sum(p["expected_ctc"] for p in rows) / len(rows), 1) if rows else None,
    }


def _numbers(m):
    """The metric values in the same order as METRIC_HEADINGS (for the table and the files)."""
    return [m["candidates"], m["interviewed"], m["no_show"], m["selected"], m["joined"], m["rejected"],
            m["on_hold"], m["pending"], m["selection_rate"], m["join_rate"], m["avg_ctc"]]
#-------------- End of the code ------------------------------


#-------------- Start Code for Report data (page and export) -----------------
def report_data(params, today=None):
    """Read the address options, filter the candidates and build everything both the page and the export need."""
    today = today or date.today()
    group = params.get("group", "department")
    if group not in dict((g[0], g) for g in GROUPS):
        group = "department"
    group_title, group_heading = next((g[1], g[2]) for g in GROUPS if g[0] == group)

    period = params.get("period", "all")
    if period not in dict(PERIODS):
        period = "all"
    start, end, period_text, period_error = period_range(period, today, params.get("date_from", ""), params.get("date_to", ""))

    department = params.get("department", "").strip()
    office = params.get("office", "").strip()
    source = params.get("source", "").strip()
    everyone = get_candidates()

    def pick(lo, hi):
        """Candidates in a date range (or without a limit) that match the filters."""
        return [p for p in everyone
                if (not lo or p["interview_date"] >= lo) and (not hi or p["interview_date"] <= hi)
                and (not department or p["department"] == department)
                and (not office or p.get("office", "") == office)
                and (not source or p["source"] == source)]

    chosen = pick(start, end)

    # --- the grouped table ---
    pool = [p for p in chosen if p[group]] if group == "referred_by" else chosen     # only referred candidates have an employee
    buckets = {}
    for person in pool:
        buckets.setdefault(person[group], []).append(person)

    carry = {k: v for k, v in (("date_from", start.isoformat() if start else ""), ("date_to", end.isoformat() if end else ""),
                              ("department", department), ("office", office), ("source", source)) if v}

    def candidates_url(extra):
        return reverse("tracker:candidates") + "?" + urlencode({**carry, **extra})

    rows = [{"name": name, "m": metrics(people), "url": candidates_url({group: name}),
             "first_date": min(p["interview_date"] for p in people)} for name, people in buckets.items()]

    # Sorting: a clicked column (?sort=...&dir=...) or the default (months in time order, others most candidates first)
    sort = params.get("sort", "")
    sort = sort if sort == "name" or sort in METRIC_KEYS else ""
    direction = "desc" if params.get("dir") == "desc" else "asc"
    if sort == "name":
        rows.sort(key=(lambda r: r["first_date"]) if group == "month_year" else (lambda r: r["name"].lower()), reverse=direction == "desc")
    elif sort:                                                   # numbers; "no value" (a dash) always counts as the lowest
        rows.sort(key=lambda r: (r["m"][sort] is not None, r["m"][sort] or 0, r["name"].lower()), reverse=direction == "desc")
    elif group == "month_year":
        rows.sort(key=lambda r: r["first_date"])
    else:
        rows.sort(key=lambda r: (-r["m"]["candidates"], r["name"].lower()))
    total = metrics(pool)

    # Previous period (same length of time as this one, just before it) for the comparison panel
    previous = None
    if start and end and not period_error:
        span = (end - start).days + 1
        prev_end = start - timedelta(days=1)
        prev_start = prev_end - timedelta(days=span - 1)
        previous = (prev_start, prev_end, f"{prev_start:%d %b %Y} to {prev_end:%d %b %Y}")
    if previous:
        prev_start, prev_end, prev_text = previous
        prev_all = metrics(pick(prev_start, prev_end))
    else:
        prev_text, prev_all = "", None

    return {
        "group": group, "group_title": group_title, "group_heading": group_heading,
        "period": period, "period_text": period_text, "period_error": period_error,
        "department": department, "office": office, "source": source,
        "date_from": params.get("date_from", ""), "date_to": params.get("date_to", ""),
        "sort": sort, "dir": direction,
        "rows": rows, "total": total, "total_url": candidates_url({}),
        "all": metrics(chosen),                        # key numbers: every candidate of the period and filters
        "previous_text": prev_text,                    # "" when there is nothing to compare with
        "previous": prev_all,                          # key numbers of the previous period (or None)
        "today": today,
    }
#-------------- End of the code ------------------------------


#-------------- Start Code for Page data -----------------
def build_reports_context(params, today=None):
    data = report_data(params, today)
    lists = option_lists()

    def link(**extra):
        keep = {k: data[k] for k in ("period", "department", "office", "source") if data[k] and not (k == "period" and data[k] == "all")}
        if data["period"] == "custom":
            keep.update({k: data[k] for k in ("date_from", "date_to") if data[k]})
        return "?" + urlencode({**keep, **extra})

    allm = data["all"]
    top = allm["candidates"] or 1
    funnel = [
        {"label": "Candidates", "count": allm["candidates"]},
        {"label": "Interviewed", "count": allm["interviewed"]},
        {"label": "Selected or joined", "count": allm["selected"] + allm["joined"]},
        {"label": "Joined", "count": allm["joined"]},
    ]
    for step in funnel:
        step["width"] = f"{step['count'] / top * 100:.1f}"
        step["percent"] = round(step["count"] / top * 100) if allm["candidates"] else 0

    # Column headings as links (click = sort, click again = reverse)
    def sort_link(key):
        again = data["sort"] == key and data["dir"] == "asc"
        return link(group=data["group"], sort=key, dir="desc" if again else "asc")

    columns = [{"label": data["group_heading"], "url": sort_link("name"), "is_sorted": data["sort"] == "name",
                "arrow": ("\u25b2" if data["dir"] == "asc" else "\u25bc") if data["sort"] == "name" else "", "numeric": False}]
    for key, heading in zip(METRIC_KEYS, METRIC_HEADINGS):
        sorted_here = data["sort"] == key
        columns.append({"label": heading, "url": sort_link(key), "is_sorted": sorted_here, "numeric": True,
                        "arrow": ("\u25b2" if data["dir"] == "asc" else "\u25bc") if sorted_here else ""})

    # Bar chart: Candidates (bar) and Joined (darker part) for up to 12 rows of the table (latest 12 for months)
    shown = data["rows"][-12:] if data["group"] == "month_year" else data["rows"][:12]
    biggest = max([r["m"]["candidates"] for r in shown] + [1])
    chart = [{"name": r["name"], "candidates": r["m"]["candidates"], "joined": r["m"]["joined"], "url": r["url"],
              "width": f"{r['m']['candidates'] / biggest * 100:.1f}",
              "joined_width": f"{(r['m']['joined'] / r['m']['candidates'] * 100) if r['m']['candidates'] else 0:.1f}"} for r in shown]

    data.update({
        "columns": columns,
        "chart": chart,
        "chart_note": f"first 12 of {len(data['rows'])}" if len(data["rows"]) > 12 and data["group"] != "month_year" else
                      (f"latest 12 of {len(data['rows'])} months" if len(data["rows"]) > 12 else ""),
        "groups": [{"key": k, "title": t, "url": link(group=k), "is_current": k == data["group"]} for k, t, _ in GROUPS],
        "periods": PERIODS,
        "department_options": lists["department"],
        "office_options": lists["office"],
        "source_options": lists["source"],
        "metric_headings": METRIC_HEADINGS,
        "funnel": funnel,
        "export_query": urlencode({**{k: data[k] for k in ("group", "period", "department", "office", "source", "date_from", "date_to", "sort") if data[k]},
                                   **({"dir": data["dir"]} if data["sort"] else {})}),
        "has_filters": bool(data["department"] or data["office"] or data["source"] or data["period"] != "all"),
        "comparison": comparison_rows(data["all"], data["previous"]) if data["previous"] else [],
        "today_label": data["today"].strftime("%A, %d %B %Y"),
    })
    return data


def export_table(params, today=None):
    """(headings, rows) for the CSV / XLSX / XLS export of the table on the page, with a Total row at the end."""
    data = report_data(params, today)
    headings = [data["group_heading"]] + METRIC_HEADINGS
    rows = [[r["name"]] + _numbers(r["m"]) for r in data["rows"]]
    rows.append(["Total"] + _numbers(data["total"]))
    return data, headings, rows
#-------------- End of the code ------------------------------
