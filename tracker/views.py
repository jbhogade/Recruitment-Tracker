# ==========================================================================
# File : tracker/views.py
# What : One function per page. Each function prepares data and chooses
#        the HTML template to show (or the file to download).
# ==========================================================================

#-------------- Start Code for Imports -----------------
import logging
import re
import tempfile
from datetime import datetime

from django.conf import settings
from django.contrib.auth import update_session_auth_hash
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from . import app_settings, audit, backups, data_store, documents, import_export, interviews as interview_schedule, log_report, masters, notices, profile as own_profile, reports as report_logic, sql_backup, system_info, users as user_accounts
from .access import is_admin, require_roles
from .candidate_rules import (OPTION_FIELDS, REFERRAL_SOURCE, STATUS_FIELDS, clean_candidate, clean_interview_update,
                              clean_status_value)
from .dummy_data import FINAL_STATUSES, INTERVIEW_STATUSES
from .candidate_rules import EXPERIENCE_TYPES
from .file_io import FORMATS
from .services import _ctc_text, build_candidate_detail, build_candidates_context, build_dashboard_context, select_candidates, selected_sr_nos

logger = logging.getLogger("tracker")
#-------------- End of the code ------------------------------


#-------------- Start Code for Dashboard page view -----------------
def dashboard(request):
    """Dashboard page: summary numbers, pipeline, charts and recent candidates."""
    context = build_dashboard_context()   # all calculations live in services.py
    context["page_title"] = "Dashboard"
    context["active_nav"] = "dashboard"
    context["notices_good"], context["notices_bad"] = notices.take(request.GET.get("n", ""))
    return render(request, "tracker/dashboard.html", context)
#-------------- End of the code ------------------------------


#-------------- Start Code for Candidates page view -----------------
def _whole_number(text):
    """'12' -> 12, anything else -> None (safe reading of numbers from the web address)."""
    return int(text) if text and text.isdigit() and len(text) < 7 else None


def _notice(request):
    """Green message shown after Add / Import (?added=35 or ?imported=12&skipped=2)."""
    added = _whole_number(request.GET.get("added"))
    if added:
        match = [p for p in data_store.get_candidates() if p["sr_no"] == added]
        if match:
            return f"Candidate added: {match[0]['name']} (Sr. No. {added})."
    imported = _whole_number(request.GET.get("imported"))
    if imported is not None:
        skipped = _whole_number(request.GET.get("skipped")) or 0
        text = f"Import finished: {imported} candidate{'s' if imported != 1 else ''} added"
        return text + (f", {skipped} skipped because they were already saved." if skipped else ".")
    return ""


def _file_links(route_name, query=""):
    """One download link per file type (CSV, XLSX, XLS) for the Export / Template menus."""
    base = reverse(route_name)
    return [{"label": info["label"], "url": f"{base}?{query + '&' if query else ''}format={key}"}
            for key, info in FORMATS.items()]


def candidates(request):
    """Candidates page: full list with search, filters, sorting and paging."""
    context = build_candidates_context(request.GET)   # request.GET = options in the web address
    context["page_title"] = "Candidates"
    context["active_nav"] = "candidates"
    context["notice"] = _notice(request)
    context["notices_good"], context["notices_bad"] = notices.take(request.GET.get("n", ""))   # e.g. after Delete
    keep = request.GET.copy()                              # same list page (search / filters / page) to return to
    for one_time in ("n", "added", "imported", "skipped"):
        keep.pop(one_time, None)
    context["here"] = request.path + ("?" + keep.urlencode() if keep else "")
    context["interview_statuses"] = INTERVIEW_STATUSES
    context["final_statuses"] = FINAL_STATUSES
    context["export_links"] = _file_links("tracker:candidates_export", context["export_query"])
    context["template_links"] = _file_links("tracker:candidates_template")
    return render(request, "tracker/candidates.html", context)
#-------------- End of the code ------------------------------


#-------------- Start Code for Export button (download file) -----------------
def _download(content, kind, name):
    """Send bytes to the browser as a downloadable file."""
    response = HttpResponse(content, content_type=FORMATS[kind]["type"])
    response["Content-Disposition"] = f'attachment; filename="{name}"'
    return response


def _requested_format(request):
    kind = request.GET.get("format", "xlsx")
    if kind not in FORMATS:
        raise Http404("Unknown file type")
    return kind


def candidates_export(request):
    """Download ALL candidates matching the current search / filters / sorting (not only the visible page)."""
    kind = _requested_format(request)
    _, matched, query, active, _, _ = select_candidates(request.GET)
    prefix = "Candidates_filtered" if (query or active) else "Candidates"
    return _download(import_export.build_export(kind, matched), kind, import_export.file_name(prefix, kind))
#-------------- End of the code ------------------------------


#-------------- Start Code for Template button (download empty import file) -----------------
def candidates_template(request):
    """Download an empty import file (headings + instructions)."""
    kind = _requested_format(request)
    return _download(import_export.build_template(kind), kind, import_export.file_name("Candidates_Import_Template", kind))
#-------------- End of the code ------------------------------


#-------------- Start Code for Add / Edit Candidate form (shared) -----------------
_FORM_KEYS = ["name", "education", "department", "office", "position", "experience", "contact", "interview_date",
              "interview_status", "interviewer", "source", "referred_by", "remark", "final_status", "expected_ctc"]


def _render_form(request, values, errors, person=None, version="", form_error="", good=None, bad=None):
    """Show the candidate form. person=None means Add, otherwise Edit of that candidate."""
    return render(request, "tracker/candidate_form.html", {
        "notices_good": good or [],
        "notices_bad": bad or [],
        "page_title": f"Edit candidate: {person['name']}" if person else "Add candidate",
        "active_nav": "candidates",
        "is_edit": person is not None,
        "person": person,
        "version": version,
        "form_error": form_error,
        "values": values,
        "errors": errors,
        "error_count": len(errors),
        "experience_types": EXPERIENCE_TYPES,
        "referral_source": REFERRAL_SOURCE,
        "interview_statuses": INTERVIEW_STATUSES,
        "final_statuses": FINAL_STATUSES,
        "option_lists": data_store.option_lists(values),   # dropdown choices (values typed before an error are kept)
        **_document_context(),
    })


def _duplicate_error(clean, own_sr_no=None):
    """Same contact number + same interview date as ANOTHER candidate = duplicate. Returns message or ''."""
    known = data_store.existing_keys()
    key = (data_store.contact_digits(clean["contact"]), clean["interview_date"])
    if key in known and known[key] != own_sr_no:
        return f"This contact number already has an interview on this date (Sr. No. {known[key]})."
    return ""
#-------------- End of the code ------------------------------


#-------------- Start Code for Add Candidate page view -----------------
@require_roles("Admin", "HR")
def candidate_add(request):
    """Add Candidate form. Checks every field with the same rules as Import."""
    values = {"interview_status": "Scheduled", "final_status": "Pending"}
    errors = {}

    if request.method == "POST":
        values = {key: request.POST.get(key, "").strip() for key in _FORM_KEYS}
        clean, errors = clean_candidate(values)
        if not errors and (message := _duplicate_error(clean)):
            errors["contact"] = message
        if not errors:
            saved = data_store.add_candidate(clean)
            audit.record(request, "candidate_add", f"{saved['name']} (Sr. No. {saved['sr_no']})",
                         sr_no=saved["sr_no"], target=saved["name"])
            good, bad = [f"Candidate added: {saved['name']} (Sr. No. {saved['sr_no']})."], []
            if _has_document_rows(request):
                more_good, bad = _save_documents(request, saved["sr_no"])
                good += more_good
            if request.POST.get("save_and_new"):         # "Save and add another": back to an empty form with a message
                return redirect(f"{reverse('tracker:candidate_add')}?n={notices.stash(good, bad)}")
            if _has_document_rows(request):              # documents were attached: show the details page
                return redirect(f"{reverse('tracker:candidate_detail', args=[saved['sr_no']])}?n={notices.stash(good, bad)}")
            return redirect(f"{reverse('tracker:candidates')}?added={saved['sr_no']}")

    good, bad = notices.take(request.GET.get("n", "")) if request.method != "POST" else ([], [])
    return _render_form(request, values, errors, good=good, bad=bad)
#-------------- End of the code ------------------------------


#-------------- Start Code for Edit Candidate page view -----------------
def _values_from_person(person):
    """Saved candidate -> text values for the form fields."""
    return {
        "name": person["name"], "education": person["education"], "department": person["department"],
        "office": person.get("office", ""), "position": person["position"],
        "experience": person["experience"], "contact": person["contact"],
        "interview_date": person["interview_date"].isoformat(),
        "interview_status": person["interview_status"],
        "interviewer": "" if person["interviewer"] == "Not assigned" else person["interviewer"],
        "source": "" if person["source"] == "Not specified" else person["source"],
        "referred_by": person["referred_by"], "remark": person["remark"],
        "final_status": person["final_status"], "expected_ctc": _ctc_text(person["expected_ctc"]),
    }


@require_roles("Admin", "HR")
def candidate_edit(request, sr_no):
    """Edit Candidate form: same fields and rules as Add. Documents are managed on the details page.
    A hidden "version" stops one user overwriting changes another user made while this form was open."""
    person = _candidate_or_404(sr_no)

    if request.method != "POST":
        return _render_form(request, _values_from_person(person), {}, person, version=data_store.record_version(sr_no))

    values = {key: request.POST.get(key, "").strip() for key in _FORM_KEYS}
    version = request.POST.get("version", "")
    clean, errors = clean_candidate(values)
    if not errors and (message := _duplicate_error(clean, own_sr_no=sr_no)):
        errors["contact"] = message

    form_error = ""
    if not errors and version != data_store.record_version(sr_no):
        form_error = ("Somebody changed this candidate while you were editing (for example an interview update). "
                      "Nothing was saved. Open the candidate again to see the latest data, then make your change again.")
    if not errors and not form_error:
        clean.pop("month_year", None)                     # calculated again from the interview date
        changes = audit.diff(person, clean, fields=_FORM_KEYS)
        data_store.update_candidate(sr_no, clean)
        audit.record(request, "candidate_edit",
                     f"{clean['name']} (Sr. No. {sr_no}): {audit.summarize(changes) or 'no visible change'}",
                     sr_no=sr_no, target=clean["name"], changes=changes)
        token = notices.stash([f"Candidate updated: {clean['name']} (Sr. No. {sr_no})."])
        return redirect(f"{reverse('tracker:candidate_detail', args=[sr_no])}?n={token}")
    return _render_form(request, values, errors, person, version=version, form_error=form_error)
#-------------- End of the code ------------------------------


#-------------- Start Code for Bulk actions on the Candidates list -----------------
def _bulk_return_url(request):
    """Same Candidates list page (search / filters / sort kept), with the ticked rows and old message removed."""
    target = _safe_return_url(request, prefixes=("/candidates/",), default="tracker:candidates")
    from urllib.parse import parse_qsl, urlencode, urlsplit
    parts = urlsplit(target)
    keep = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k not in ("sel", "n")]
    return parts.path + ("?" + urlencode(keep) if keep else "")


@require_POST
@require_roles("Admin", "HR")
def candidates_bulk(request):
    """Change the status of many ticked candidates at once, or delete the ticked candidates (Admin only).
    Deleting asks for confirmation first (same as deleting one candidate)."""
    action = request.POST.get("action", "")
    raw = request.POST.getlist("sel")
    selected = selected_sr_nos(raw)
    back = _bulk_return_url(request)
    to_list = lambda good=None, bad=None: redirect(f"{back}{'&' if '?' in back else '?'}n={notices.stash(good, bad)}")

    if not selected:
        return to_list(bad=["Tick at least one candidate first. Nothing was changed."])
    people = [p for p in (data_store.get_candidate(sr_no) for sr_no in selected) if p is not None]
    if not people:
        return to_list(bad=["The ticked candidates no longer exist. Nothing was changed."])

    if action in ("interview_status", "final_status"):
        value = clean_status_value(action, request.POST.get(action, ""))
        if value is None:
            return to_list(bad=["That status is not allowed. Nothing was changed."])
        label = STATUS_FIELDS[action][0]
        changed, same = 0, 0
        for person in people:
            if person[action] == value:
                same += 1
                continue
            data_store.update_candidate(person["sr_no"], {action: value})
            changes = {action: {"old": person[action], "new": value}}
            audit.record(request, "candidate_status",
                         f"{person['name']}: {label} {person[action]} \u2192 {value} (bulk)",
                         sr_no=person["sr_no"], target=person["name"], changes=changes)
            changed += 1
        if not changed:
            return to_list([f"{label} is already {value} for the {len(people)} ticked candidate{'s' if len(people) != 1 else ''}."])
        extra = f" ({same} already {value})" if same else ""
        return to_list([f"Bulk update: {label} set to {value} for {changed} candidate{'s' if changed != 1 else ''}{extra}."])

    if action == "delete":
        if settings.AUTH_ENABLED and not is_admin(request.user):
            log_report.record(request, "access_denied", "Bulk delete refused for this role",
                              target=request.path[:150], category="security")
            raise PermissionDenied("Your role does not allow this action.")
        if request.POST.get("confirmed") != "1":
            docs = documents.counts_by_candidate()
            return render(request, "tracker/candidates_bulk_delete.html", {
                "page_title": f"Delete {len(people)} candidate{'s' if len(people) != 1 else ''}",
                "active_nav": "candidates",
                "people": [{**p, "doc_count": docs.get(p["sr_no"], 0)} for p in people],
                "selected": [p["sr_no"] for p in people],
                "next_url": back,
            })
        deleted = 0
        for person in people:
            sr_no = person["sr_no"]
            data_store.delete_candidate(sr_no)
            removed_docs = documents.delete_all_for_candidate(sr_no)
            text = f"{person['name']} (Sr. No. {sr_no})"
            text += f" and {removed_docs} document{'s' if removed_docs != 1 else ''}" if removed_docs else ""
            audit.record(request, "candidate_delete", f"Bulk delete: {text}", sr_no=sr_no, target=person["name"])
            deleted += 1
        return to_list([f"Deleted {deleted} candidate{'s' if deleted != 1 else ''}."])

    return to_list(bad=["That bulk action is not known. Nothing was changed."])
#-------------- End of the code ------------------------------


#-------------- Start Code for Delete Candidate page view -----------------
@require_roles("Admin")
def candidate_delete(request, sr_no):
    """Delete a candidate. GET shows a confirmation page (nothing is deleted). POST deletes the
    candidate AND all of the candidate's documents, then returns to the list."""
    person = _candidate_or_404(sr_no)

    if request.method == "POST":
        data_store.delete_candidate(sr_no)
        removed_docs = documents.delete_all_for_candidate(sr_no)
        text = f"Candidate deleted: {person['name']} (Sr. No. {sr_no})"
        text += f" and {removed_docs} document{'s' if removed_docs != 1 else ''}." if removed_docs else "."
        audit.record(request, "candidate_delete", text.rstrip("."), sr_no=sr_no, target=person["name"])
        return redirect(f"{reverse('tracker:candidates')}?n={notices.stash([text])}")

    return render(request, "tracker/candidate_delete.html", {
        "page_title": f"Delete candidate: {person['name']}",
        "active_nav": "candidates",
        "person": person,
        "fields": build_candidate_detail(person),
        "docs": documents.list_documents(sr_no),
    })
#-------------- End of the code ------------------------------


#-------------- Start Code for Import page views -----------------
def _import_context(**extra):
    return {
        "page_title": "Import candidates",
        "active_nav": "candidates",
        "template_links": _file_links("tracker:candidates_template"),
        **extra,
    }


@require_roles("Admin", "HR")
def candidates_import(request):
    """Import page. GET = upload form. POST = check the file and show a preview (nothing is saved yet)."""
    if request.method != "POST":
        return render(request, "tracker/candidates_import.html", _import_context())

    upload = request.FILES.get("file")
    if not upload:
        return render(request, "tracker/candidates_import.html",
                      _import_context(error="Choose a .csv, .xlsx or .xls file first."))

    result = import_export.check_upload(upload.read(), upload.name)
    token = import_export.save_staged(result["valid"]) if result["valid"] else ""
    return render(request, "tracker/candidates_import.html", _import_context(
        result=result, token=token, filename=upload.name,
        error=result["error"],
        preview=[{**row, "ctc": _ctc_text(row["expected_ctc"])} for row in result["valid"][:10]],
        problem_count=len(result["problems"]), valid_count=len(result["valid"]),
    ))


@require_POST
@require_roles("Admin", "HR")
def candidates_import_confirm(request):
    """Second step: really save the rows that passed the check."""
    token = request.POST.get("token", "")
    rows = import_export.load_staged(token)
    if rows is None:
        return render(request, "tracker/candidates_import.html", _import_context(
            error="This import has expired or was already completed. Please upload the file again."))

    known = data_store.existing_keys()       # check again: someone may have added the same person meanwhile
    to_save, skipped = [], 0
    for row in rows:
        key = (data_store.contact_digits(row["contact"]), row["interview_date"])
        if key in known:
            skipped += 1
        else:
            known[key] = 0
            to_save.append(row)
    if to_save:
        data_store.add_candidates(to_save)
        audit.record(request, "import_add", f"{len(to_save)} candidate{'s' if len(to_save) != 1 else ''} added"
                     + (f", {skipped} skipped" if skipped else ""))
    import_export.delete_staged(token)
    return redirect(f"{reverse('tracker:candidates')}?imported={len(to_save)}&skipped={skipped}")
#-------------- End of the code ------------------------------


#-------------- Start Code for (+) button: add a new dropdown choice -----------------
@require_POST
@require_roles("Admin", "HR")
def option_add(request):
    """Called by the (+) button on the Add form. Saves a new choice (for example a new
    Education) and answers with JSON so the page can add it to the dropdown without reloading."""
    saved, existed, error = data_store.add_option(request.POST.get("field", ""), request.POST.get("value", ""))
    if error:
        return JsonResponse({"ok": False, "error": error}, status=400)
    return JsonResponse({"ok": True, "value": saved, "existing": existed})
#-------------- End of the code ------------------------------


#-------------- Start Code for Candidate documents: helpers -----------------
def _document_context():
    """Values the document upload rows need (Add form and Candidate details page)."""
    return {
        "doc_types": documents.DOCUMENT_TYPES,
        "doc_accept": documents.ACCEPT_ATTRIBUTE,
        "doc_allowed_text": documents.ALLOWED_TEXT,
        "doc_max_mb": settings.MAX_DOCUMENT_MB,
        "doc_max_files": settings.MAX_FILES_PER_UPLOAD,
    }


def _document_rows(request):
    """Row numbers of the files sent in this request (inputs are named doc_file_0, doc_file_1 ...)."""
    found = (re.fullmatch(r"doc_file_(\d+)", key) for key in request.FILES)
    return sorted(int(match.group(1)) for match in found if match)


def _has_document_rows(request):
    return bool(_document_rows(request))


def _save_documents(request, sr_no):
    """Check and save every file sent with the form. Returns (good messages, problem messages)."""
    good, bad = [], []
    rows = _document_rows(request)
    if len(rows) > settings.MAX_FILES_PER_UPLOAD:
        bad.append(f"Only {settings.MAX_FILES_PER_UPLOAD} documents can be added at once. The extra ones were not saved.")
        rows = rows[:settings.MAX_FILES_PER_UPLOAD]
    for number in rows:
        uploaded = request.FILES[f"doc_file_{number}"]
        _, error = documents.check_file(uploaded)
        if error:
            bad.append(error)
            continue
        try:
            record = documents.add_document(sr_no, request.POST.get(f"doc_type_{number}", ""),
                                            request.POST.get(f"doc_title_{number}", ""), uploaded)
        except documents.DocumentRefused as refusal:
            bad.append(str(refusal))
            action = "document_infected" if refusal.status == "infected" else "document_scan_error"
            audit.record(request, action, f"{refusal.filename or uploaded.name}: {refusal.detail or refusal.status}"[:300], sr_no=sr_no)
            if refusal.status == "infected":
                logger.warning("Virus scan refused an uploaded document for Sr. No. %s: %s (%s)",
                               sr_no, refusal.filename or "?", refusal.detail or "infected")
            continue
        except ValueError as problem:
            bad.append(str(problem))
            break
        good.append(f"Document saved: {record['doc_type']} - {record['title']}.")
        audit.record(request, "document_add", f"{record['doc_type']} - {record['title']}", sr_no=sr_no)
    return good, bad
#-------------- End of the code ------------------------------


#-------------- Start Code for Candidate details page (documents) -----------------
def _candidate_or_404(sr_no):
    person = data_store.get_candidate(sr_no)
    if person is None:
        raise Http404("No such candidate")
    return person


def candidate_detail(request, sr_no):
    """All details of one candidate plus the documents panel (view, download, add, delete)."""
    person = _candidate_or_404(sr_no)
    good, bad = notices.take(request.GET.get("n", ""))
    return render(request, "tracker/candidate_detail.html", {
        "page_title": person["name"],
        "active_nav": "candidates",
        "person": person,
        "fields": build_candidate_detail(person),
        "docs": documents.list_documents(sr_no),
        "history": audit.for_candidate(sr_no),
        "notices_good": good,
        "notices_bad": bad,
        **_document_context(),
    })


@require_POST
@require_roles("Admin", "HR")
def document_upload(request, sr_no):
    """Add documents to an existing candidate."""
    _candidate_or_404(sr_no)
    if not _has_document_rows(request):
        token = notices.stash(bad=["Choose at least one file to upload."])
    else:
        good, bad = _save_documents(request, sr_no)
        token = notices.stash(good, bad)
    return redirect(f"{reverse('tracker:candidate_detail', args=[sr_no])}?n={token}#documents")


def document_file(request, sr_no, doc_id):
    """Open (PDF / images) or download (all types) one document. Only for the candidate it belongs to."""
    record = documents.get_document(sr_no, doc_id)
    path = documents.file_path(record) if record else None
    if record is None or not path.exists():
        raise Http404("No such document")
    _, content_type, can_view = documents.ALLOWED_TYPES[record["ext"]]
    show_inside_browser = can_view and not request.GET.get("download")
    response = FileResponse(open(path, "rb"), content_type=content_type,
                            as_attachment=not show_inside_browser, filename=record["original_name"])
    response["X-Content-Type-Options"] = "nosniff"
    return response


@require_POST
@require_roles("Admin", "HR")
def document_delete(request, sr_no, doc_id):
    """Delete one document (the file and its entry)."""
    removed = documents.delete_document(sr_no, doc_id)
    if removed:
        audit.record(request, "document_delete", f"{removed['doc_type']} - {removed['title']}", sr_no=sr_no)
        token = notices.stash([f"Document deleted: {removed['doc_type']} - {removed['title']}."])
    else:
        token = notices.stash(bad=["That document was not found. It may already have been deleted."])
    return redirect(f"{reverse('tracker:candidate_detail', args=[sr_no])}?n={token}#documents")
#-------------- End of the code ------------------------------


#-------------- Start Code for Interviews page (schedule) -----------------
def interviews(request):
    """Interviews page: Agenda (grouped by day) or Calendar (one month), with filters and quick Update."""
    keep = request.GET.copy()
    keep.pop("n", None)                                   # one-time message token is not part of the page address
    here = request.path + ("?" + keep.urlencode() if keep else "")
    context = interview_schedule.build_interviews_context(request.GET, here=here)
    good, bad = notices.take(request.GET.get("n", ""))
    context.update({"page_title": "Interviews", "active_nav": "interviews", "notices_good": good, "notices_bad": bad})
    return render(request, "tracker/interviews.html", context)


def _safe_return_url(request, prefixes=("/interviews/",), default="tracker:interviews"):
    """Where to go after Update / quick status change: only pages inside this portal that start with one
    of `prefixes` (never another website)."""
    target = request.POST.get("next", "")
    if target.startswith(prefixes) and url_has_allowed_host_and_scheme(target, allowed_hosts=None):
        return target.split("#")[0]
    return reverse(default)


@require_POST
@require_roles("Admin", "HR")
def interview_update(request, sr_no):
    """Quick update of one interview: date, interview status, interviewer and final status.
    (All other candidate fields stay as they are; the full Edit page comes later.)"""
    person = _candidate_or_404(sr_no)
    clean, errors = clean_interview_update({key: request.POST.get(key, "") for key in
                                            ("interview_date", "interview_status", "interviewer", "final_status")})
    if not errors:                                        # moving to a date where this contact already has an interview?
        known = data_store.existing_keys()
        key = (data_store.contact_digits(person["contact"]), clean["interview_date"])
        if known.get(key, sr_no) != sr_no:
            errors["interview_date"] = f"This contact number already has an interview on that date (Sr. No. {known[key]})."

    if errors:
        token = notices.stash(bad=[f"{person['name']} was not updated: {message}" for message in errors.values()])
    else:
        data_store.update_candidate(sr_no, clean)
        changes = audit.diff(person, clean, fields=("interview_date", "interview_status", "interviewer", "final_status"))
        audit.record(request, "interview_update",
                     f"{person['name']}: {audit.summarize(changes) or 'no visible change'}",
                     sr_no=sr_no, target=person["name"], changes=changes)
        token = notices.stash([
            f"Interview updated: {person['name']} - {clean['interview_date'].strftime('%d %b %Y')}, "
            f"{clean['interview_status']}, final status {clean['final_status']}."])
    target = _safe_return_url(request)
    return redirect(f"{target}{'&' if '?' in target else '?'}n={token}")
#-------------- End of the code ------------------------------


#-------------- Start Code for Quick status change (Actions menu on the Candidates list) -----------------
@require_POST
@require_roles("Admin", "HR")
def candidate_status(request, sr_no):
    """Change ONE status of a candidate with one click: Interview Status or Final Status.
    Nothing else on the candidate changes."""
    person = _candidate_or_404(sr_no)
    field = request.POST.get("field", "")
    value = clean_status_value(field, request.POST.get("value", ""))
    target = _safe_return_url(request, prefixes=("/candidates/", "/interviews/"), default="tracker:candidates")

    if value is None:
        token = notices.stash(bad=["That status is not allowed. Nothing was changed."])
    else:
        label = STATUS_FIELDS[field][0]
        if person[field] == value:
            token = notices.stash([f"{person['name']}: {label} is already {value}."])
        else:
            data_store.update_candidate(sr_no, {field: value})
            changes = {field: {"old": person[field], "new": value}}
            audit.record(request, "candidate_status", f"{person['name']}: {label} {person[field]} \u2192 {value}",
                         sr_no=sr_no, target=person["name"], changes=changes)
            token = notices.stash([f"Status updated: {person['name']} - {label}: {person[field]} \u2192 {value}."])
    return redirect(f"{target}{'&' if '?' in target else '?'}n={token}")
#-------------- End of the code ------------------------------


#-------------- Start Code for Departments & Positions page (master lists) -----------------
def departments(request):
    """Master Lists: see how each name of the dropdown lists is used, add new ones, rename, merge duplicates,
    delete unused ones. Tabs: Departments & Positions, Education, Reference / Source, Interviewers, Referring employees."""
    good, bad = notices.take(request.GET.get("n", ""))
    context = masters.build_masters_context(request.GET.get("tab", "departments"), request.GET.get("sort", "name"),
                                            request.GET.get("show", "all"))
    for panel in context["panels"]:
        panel["limit"] = OPTION_FIELDS[panel["kind"]][1]
    context.update({"page_title": "Master Lists", "active_nav": "departments", "notices_good": good, "notices_bad": bad})
    return render(request, "tracker/departments.html", context)


def _master_field(kind):
    """'department' / 'position' from the web address, or 404."""
    if kind not in masters.MASTER_LISTS:
        raise Http404("No such list")
    return kind


def _back_to_masters(kind, good=None, bad=None):
    token = notices.stash(good, bad)
    return redirect(f"{reverse('tracker:departments')}?tab={masters.tab_of(kind)}&n={token}#{kind}")


@require_POST
@require_roles("Admin", "HR")
def master_add(request, kind):
    """Add a new department / position (same list the (+) button on the Add form uses)."""
    field = _master_field(kind)
    value, existed, error = data_store.add_option(field, request.POST.get("name", ""))
    label = masters.MASTER_LISTS[field]["label"]
    if error:
        return _back_to_masters(field, bad=[error])
    if existed:
        return _back_to_masters(field, bad=[f"\u201c{value}\u201d already exists."])
    audit.record(request, "master_add", f"{label}: {value}", target=value)
    return _back_to_masters(field, good=[f"{label} added: {value}."])


@require_POST
@require_roles("Admin", "HR")
def master_rename(request, kind):
    """Rename a department / position everywhere (all candidates that use it change too)."""
    field = _master_field(kind)
    old, new = request.POST.get("old", ""), request.POST.get("new", "")
    changed, error = data_store.rename_option_value(field, old, new)
    if error:
        return _back_to_masters(field, bad=[error])
    label = masters.MASTER_LISTS[field]["label"]
    audit.record(request, "master_rename", f"{label}: {old} \u2192 {data_store.clean_text(new)} ({changed} candidates)",
                 target=data_store.clean_text(new), changes={"old": old, "new": data_store.clean_text(new)})
    return _back_to_masters(field, good=[f"{label} renamed: {old} \u2192 {data_store.clean_text(new)}"
                                         f" ({changed} candidate{'s' if changed != 1 else ''} updated)."])


@require_POST
@require_roles("Admin", "HR")
def master_merge(request, kind):
    """Move every candidate from one department / position to another and remove the first."""
    field = _master_field(kind)
    old, target = request.POST.get("old", ""), request.POST.get("target", "")
    moved, error = data_store.merge_option_values(field, old, target)
    if error:
        return _back_to_masters(field, bad=[error])
    label = masters.MASTER_LISTS[field]["label"]
    audit.record(request, "master_merge", f"{label}: {old} \u2192 {target} ({moved} candidates)",
                 target=target, changes={"old": old, "new": target})
    return _back_to_masters(field, good=[f"{label} merged: {old} \u2192 {target} "
                                         f"({moved} candidate{'s' if moved != 1 else ''} moved, \u201c{old}\u201d removed)."])


@require_POST
@require_roles("Admin")
def master_delete(request, kind):
    """Delete a department / position that no candidate uses."""
    field = _master_field(kind)
    old = request.POST.get("old", "")
    error = data_store.delete_option_value(field, old)
    if error:
        return _back_to_masters(field, bad=[error])
    audit.record(request, "master_delete", f"{masters.MASTER_LISTS[field]['label']}: {old}", target=old)
    return _back_to_masters(field, good=[f"{masters.MASTER_LISTS[field]['label']} deleted: {old}."])
#-------------- End of the code ------------------------------


#-------------- Start Code for "form expired" page (security token missing) -----------------
def csrf_failure(request, reason=""):
    """Friendly page instead of a technical error when a form is sent without a valid security token."""
    return render(request, "403_csrf.html", status=403)
#-------------- End of the code ------------------------------


#-------------- Start Code for Reports page and its export -----------------
def reports(request):
    """Reports: key numbers, hiring funnel and one table grouped by department / position / source /
    interviewer / referring employee / month, for a chosen period."""
    context = report_logic.build_reports_context(request.GET)
    context.update({"page_title": "Reports", "active_nav": "reports",
                    "export_links": _file_links("tracker:reports_export", context["export_query"])})
    return render(request, "tracker/reports.html", context)


def reports_export(request):
    """Download the table that is shown on the Reports page (CSV, XLSX or XLS), with a Total row."""
    kind = _requested_format(request)
    data, headings, rows = report_logic.export_table(request.GET)
    content = import_export.write_table(kind, headings, rows, number_columns=(len(headings) - 1,))     # only the CTC column needs decimals
    return _download(content, kind, import_export.file_name(f"Report_{data['group']}", kind))
#-------------- End of the code ------------------------------


#-------------- Start Code for Activity page (Admin only) -----------------
@require_roles("Admin")
def activity(request):
    """Who changed what: one searchable list of the recorded changes (newest first)."""
    if not settings.AUTH_ENABLED:
        return redirect("tracker:dashboard")
    page = _whole_number(request.GET.get("page", "1")) or 1
    data = audit.search(query=request.GET.get("q", ""), action=request.GET.get("action", ""), page=page)
    return render(request, "tracker/activity.html", {
        "page_title": "Activity",
        "active_nav": "activity",
        "data": data,
        "actions": audit.ACTION_LABELS,
        "existing_sr_nos": data_store.candidate_sr_nos(),
    })
#-------------- End of the code ------------------------------


#-------------- Start Code for Admin Report / Log Report page (Admin only, read only) -----------------
@require_roles("Admin")
def log_report_page(request):
    """Admin Report / Log Report: every portal activity with who, when and IP address.
    Read only: rows can only be downloaded (CSV / XLSX / XLS), never changed or cleared."""
    if not settings.AUTH_ENABLED:
        return redirect("tracker:dashboard")
    page = _whole_number(request.GET.get("page", "1")) or 1
    data = log_report.search(request.GET, page=page)
    query = log_report.query_string(request.GET)
    return render(request, "tracker/log_report.html", {
        "page_title": "Admin Report",
        "active_nav": "log_report",
        "data": data,
        "categories": log_report.category_choices(),
        "actions": log_report.action_choices(),
        "existing_sr_nos": data_store.candidate_sr_nos(),
        "export_links": _file_links("tracker:log_report_export", query),
    })


@require_roles("Admin")
def log_report_export(request):
    """Download the rows shown on the Admin Report page (all matching rows, not only one page)."""
    if not settings.AUTH_ENABLED:
        return redirect("tracker:dashboard")
    kind = _requested_format(request)
    headings, rows = log_report.export_rows(request.GET)
    content = import_export.write_table(kind, headings, rows, text_columns=tuple(range(len(headings))))
    log_report.record(request, "log_report_download",
                      f"Downloaded the Admin Report ({len(rows)} rows, {kind.upper()})", category="security")
    return _download(content, kind, import_export.file_name("Log_Report", kind))
#-------------- End of the code ------------------------------


#-------------- Start Code for Settings page -----------------
def _settings_page(request, values=None, errors=None):
    """Show the Settings page. values / errors are given when a save was refused (typed values are kept)."""
    good, bad = notices.take(request.GET.get("n", ""))
    current = values or app_settings.load()
    return render(request, "tracker/settings.html", {
        "page_title": "Settings", "active_nav": "settings",
        "notices_good": good, "notices_bad": bad,
        "values": current, "errors": errors or {}, "error_count": len(errors or {}),
        "standard": app_settings.DEFAULTS,
        "page_sizes": app_settings.PAGE_SIZES,
        "data": system_info.data_overview(),
        "system": system_info.system_overview(),
    }, status=200)


@require_roles("Admin")
def settings_page(request):
    """Settings: portal name, team name, default theme, default rows per page; what is saved and the backup;
    system facts."""
    return _settings_page(request)


@require_POST
@require_roles("Admin")
def settings_save(request):
    """Save the four editable settings (nothing is saved while any value is wrong)."""
    values = {key: request.POST.get(key, "") for key in app_settings.DEFAULTS}
    before = app_settings.load()
    clean, errors = app_settings.save(values)
    if errors:
        return _settings_page(request, values=values, errors=errors)
    changes = audit.diff(before, clean)
    audit.record(request, "settings_save", audit.summarize(changes) or "Saved with no change", changes=changes)
    token = notices.stash(["Settings saved."])
    return redirect(f"{reverse('tracker:settings')}?n={token}")


@require_POST
@require_roles("Admin")
def settings_backup(request):
    """Download one zip with everything the portal saved (candidates, documents, settings, daily copies)."""
    handle = tempfile.TemporaryFile()                  # removed automatically when the download is finished
    backups.write_backup_zip(handle)
    handle.seek(0)
    name = f"RecruitmentTracker_data_{datetime.now():%Y-%m-%d_%H-%M-%S}.zip"
    audit.record(request, "backup_zip", "Full backup zip downloaded")
    return FileResponse(handle, as_attachment=True, filename=name, content_type="application/zip")


@require_POST
@require_roles("Admin")
def settings_sql_backup(request):
    """Create one compressed SQL Server .bak on the server PC (Admin only)."""
    if not settings.AUTH_ENABLED:
        return redirect("tracker:dashboard")
    try:
        result = sql_backup.run_backup()
    except sql_backup.BackupError as problem:
        audit.record(request, "sql_backup", f"Failed: {problem}")
        token = notices.stash(bad=[str(problem)])
    else:
        label = "compressed" if result["compressed"] else "uncompressed"
        removed = result.get("removed") or []
        audit.record(request, "sql_backup", f"{result['path']} ({label})"
                     + (f"; removed {len(removed)} old .bak file(s)" if removed else ""))
        message = f"SQL Server backup saved ({label}, {documents.human_size(result['size'])}): {result['path']}"
        if removed:
            message += f" Removed {len(removed)} old backup file(s); newest {result.get('keep', sql_backup.keep_count())} kept."
        token = notices.stash(good=[message])
    return redirect(f"{reverse('tracker:settings')}?n={token}")
#-------------- End of the code ------------------------------


#-------------- Start Code for Users page (Admin only) -----------------
def _users_page(request, values=None, errors=None):
    """Show the list and the Add form. Typed values stay when a save was refused."""
    if not settings.AUTH_ENABLED:
        return redirect("tracker:dashboard")
    good, bad = notices.take(request.GET.get("n", ""))
    return render(request, "tracker/users.html", {
        "page_title": "Users",
        "active_nav": "users",
        "notices_good": good,
        "notices_bad": bad,
        "accounts": user_accounts.list_accounts(request.user.get_username() if request.user.is_authenticated else ""),
        "role_options": user_accounts.ROLE_OPTIONS,
        "values": values or {"username": "", "full_name": "", "role": "HR"},
        "errors": errors or {},
        "error_count": len([k for k in (errors or {}) if k != "form"]),
    })


@require_roles("Admin")
def users_page(request):
    """Users: list of logins and the form to add one."""
    if not settings.AUTH_ENABLED:
        return redirect("tracker:dashboard")
    if request.method == "POST":
        values = {
            "username": request.POST.get("username", ""),
            "full_name": request.POST.get("full_name", ""),
            "role": request.POST.get("role", ""),
        }
        created, errors = user_accounts.create_account(
            values["username"],
            request.POST.get("password1", ""),
            request.POST.get("password2", ""),
            values["role"],
            values["full_name"],
        )
        if errors:
            return _users_page(request, values=values, errors=errors)
        audit.record(request, "user_add", f"{created.get_username()} ({user_accounts.role_label(created.profile.role)})",
                     target=created.get_username())
        token = notices.stash([
            f"Login created: {created.get_username()} ({user_accounts.role_label(created.profile.role)}). "
            "They must choose a new password at first sign-in."
        ])
        return redirect(f"{reverse('tracker:users')}?n={token}")
    return _users_page(request)


def _user_form(request, account, values=None, errors=None):
    """Show the Edit form for one login."""
    profile = user_accounts.profile_of(account)
    current = values or {
        "full_name": profile.full_name,
        "role": profile.role,
        "is_active": account.is_active,
    }
    good, bad = notices.take(request.GET.get("n", ""))
    return render(request, "tracker/user_form.html", {
        "page_title": f"Edit user {account.get_username()}",
        "active_nav": "users",
        "notices_good": good,
        "notices_bad": bad,
        "account": account,
        "username": account.get_username(),
        "role_options": user_accounts.ROLE_OPTIONS,
        "values": current,
        "errors": errors or {},
        "error_count": len([k for k in (errors or {}) if k != "form"]),
        "is_self": request.user.is_authenticated and account.pk == request.user.pk,
    })


@require_roles("Admin")
def user_edit(request, username):
    """Edit one login: role, Active / Off, optional password reset."""
    if not settings.AUTH_ENABLED:
        return redirect("tracker:dashboard")
    account = user_accounts.get_account(username)
    if account is None:
        raise Http404("Unknown user.")
    if request.method != "POST":
        return _user_form(request, account)
    values = {
        "full_name": request.POST.get("full_name", ""),
        "role": request.POST.get("role", ""),
        "is_active": request.POST.get("is_active") == "1",
    }
    before_profile = user_accounts.profile_of(account)
    before = {"full_name": before_profile.full_name, "role": before_profile.role,
              "active": "On" if account.is_active else "Off"}
    _user, errors = user_accounts.update_account(
        account,
        values["role"],
        values["is_active"],
        request.POST.get("password1", ""),
        request.POST.get("password2", ""),
        request.user,
        values["full_name"],
    )
    if errors:
        return _user_form(request, account, values=values, errors=errors)
    after = {"full_name": account.profile.full_name, "role": account.profile.role,
             "active": "On" if account.is_active else "Off"}
    changes = audit.diff(before, after)
    if request.POST.get("password1"):
        changes["password"] = {"old": "Set", "new": "Reset"}
    audit.record(request, "user_edit", audit.summarize(changes) or "Saved with no change",
                 target=account.get_username(), changes=changes)
    token = notices.stash([f"Login updated: {account.get_username()}."])
    return redirect(f"{reverse('tracker:users')}?n={token}")
#-------------- End of the code ------------------------------


#-------------- Start Code for Own Profile page -----------------
def profile_page(request):
    """Own Profile: Full Name and optional password. Role is not edited here."""
    if not settings.AUTH_ENABLED:
        return redirect("tracker:dashboard")
    if not request.user.is_authenticated:
        return redirect(settings.LOGIN_URL)

    must_change, missing_name = own_profile._profile_flags(request.user)
    values = {"full_name": (request.user.profile.full_name if hasattr(request.user, "profile") else "") or ""}
    errors = {}
    if request.method == "POST":
        values["full_name"] = request.POST.get("full_name", "")
        saved, errors = own_profile.save_own_profile(
            request.user,
            values["full_name"],
            request.POST.get("current_password", ""),
            request.POST.get("new_password1", ""),
            request.POST.get("new_password2", ""),
        )
        if not errors:
            if request.POST.get("current_password") or request.POST.get("new_password1"):
                update_session_auth_hash(request, request.user)
                log_report.record(request, "profile_save", "Profile saved (password changed)", target=request.user.get_username(), category="sign_in")
            else:
                log_report.record(request, "profile_save", "Profile saved", target=request.user.get_username(), category="sign_in")
            token = notices.stash(["Profile saved."])
            return redirect(f"{reverse('tracker:profile')}?n={token}")

    good, bad = notices.take(request.GET.get("n", ""))
    return render(request, "tracker/profile.html", {
        "page_title": "Profile",
        "active_nav": "profile",
        "notices_good": good,
        "notices_bad": bad,
        "username": request.user.get_username(),
        "values": values,
        "errors": errors,
        "error_count": len(errors),
        "must_change": must_change,
        "missing_name": missing_name,
        "forced": must_change or missing_name,
    })
#-------------- End of the code ------------------------------
