# ==========================================================================
# File : tracker/masters.py
# What : Data for the "Master Lists" page: every name of the dropdown lists
#        (departments, positions, education, sources, interviewers, referring
#        employees) with how many candidates use it, how many are still in
#        process, and where it is used.
# Note : These are plain lists (the dropdowns of the Add / Edit form).
#        A position is NOT tied to one department.
# ==========================================================================

#-------------- Start Code for Imports and settings -----------------
from collections import Counter
from urllib.parse import urlencode

from django.urls import reverse

from .candidate_rules import REFERRAL_SOURCE
from .data_store import get_candidates, option_lists

# Every list managed on the page.  key = record field (also the word used in the web address).
#   related = (field to summarise, column heading)  e.g. for a department: which positions are used in it
# To manage one more dropdown: add a line here, add the field to OPTION_FIELDS in candidate_rules.py and
# put it in a tab below.
MASTER_LISTS = {
    "department":  {"label": "Department",         "plural": "Departments",          "related": ("position",   "Positions used")},
    "position":    {"label": "Position",           "plural": "Positions",            "related": ("department", "Used in departments")},
    "education":   {"label": "Education",          "plural": "Education",            "related": ("department", "Used in departments")},
    "office":      {"label": "Office / Location",  "plural": "Offices",              "related": ("department", "Departments used")},
    "source":      {"label": "Reference / Source", "plural": "Reference / Sources",  "related": ("department", "Used in departments")},
    "interviewer": {"label": "Interviewer",        "plural": "Interviewers",         "related": ("department", "Interviews for departments")},
    "referred_by": {"label": "Referring employee", "plural": "Referring employees",  "related": ("department", "Candidates for departments")},
}

# Tabs of the page: (key in the address ?tab=, tab title, lists shown in it)
TABS = [
    ("departments",  "Departments & Positions", ["department", "position"]),
    ("education",    "Education",               ["education"]),
    ("offices",      "Offices",                 ["office"]),
    ("sources",      "Reference / Source",      ["source"]),
    ("interviewers", "Interviewers",            ["interviewer"]),
    ("employees",    "Referring employees",     ["referred_by"]),
]

# Names the portal itself relies on. They cannot be renamed, merged or deleted (see data_store.py).
PROTECTED = {("source", REFERRAL_SOURCE): "The portal uses this name for the Referred By rule, so it cannot be changed."}

IN_PROCESS = ("Pending", "On Hold")         # Final Status values that mean "no decision yet"
SORTS = [("name", "Name (A to Z)"), ("most", "Most candidates first"), ("fewest", "Fewest candidates first")]
SHOW = [("all", "All names"), ("unused", "Unused names only")]
#-------------- End of the code ------------------------------


#-------------- Start Code for Small helpers -----------------
def tab_of(field):
    """Tab key that contains a list (so actions can return to the same tab)."""
    return next((key for key, _, lists in TABS if field in lists), TABS[0][0])


def _list_url(field, value):
    """Candidates list filtered by this name."""
    return reverse("tracker:candidates") + "?" + urlencode({field: value})


def _top(counter, limit=3):
    """'Sales (4), Marketing (1)' style summary, most used first."""
    items = counter.most_common()
    text = ", ".join(f"{name} ({count})" for name, count in items[:limit])
    return text + (f" +{len(items) - limit} more" if len(items) > limit else "")
#-------------- End of the code ------------------------------


#-------------- Start Code for Page data -----------------
def build_masters_context(tab="departments", sort="name", show="all"):
    """Everything the Master Lists page shows for one tab."""
    tabs = {key: lists for key, _, lists in TABS}
    tab = tab if tab in tabs else TABS[0][0]
    sort = sort if sort in dict(SORTS) else "name"
    show = show if show in dict(SHOW) else "all"

    people = get_candidates()
    lists = option_lists()
    panels, unused_total, name_total = [], 0, 0

    for field in tabs[tab]:
        info = MASTER_LISTS[field]
        related_field = info["related"][0]
        rows = []
        for name in lists[field]:
            mine = [p for p in people if p[field] == name]
            related = Counter(p[related_field] for p in mine if p[related_field])
            protected = PROTECTED.get((field, name), "")
            rows.append({
                "name": name,
                "candidates": len(mine),
                "in_process": sum(p["final_status"] in IN_PROCESS for p in mine),
                "joined": sum(p["final_status"] == "Joined" for p in mine),
                "url": _list_url(field, name),
                "related": _top(related),
                "protected": protected,
                "can_delete": not mine and not protected,
                "merge_targets": [other for other in lists[field] if other != name and (field, other) not in PROTECTED],
            })
        name_total += len(rows)
        unused_total += sum(1 for r in rows if not r["candidates"])

        if show == "unused":
            rows = [r for r in rows if not r["candidates"]]
        if sort == "most":
            rows.sort(key=lambda r: (-r["candidates"], r["name"].lower()))
        elif sort == "fewest":
            rows.sort(key=lambda r: (r["candidates"], r["name"].lower()))
        panels.append({"kind": field, **info, "related_heading": info["related"][1], "rows": rows,
                       "count": len(lists[field]), "shown": len(rows)})

    return {
        "tab": tab, "sort": sort, "show": show,
        "tabs": [{"key": key, "title": title, "is_current": key == tab,
                  "unused": sum(1 for f in flds for n in lists[f] if not any(p[f] == n for p in people))}
                 for key, title, flds in TABS],
        "sorts": SORTS, "shows": SHOW,
        "panels": panels,
        "name_total": name_total,
        "unused_total": unused_total,
        "candidate_total": len(people),
    }
#-------------- End of the code ------------------------------
