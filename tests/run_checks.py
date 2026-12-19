# ==========================================================================
# File : tests/run_checks.py
# What : Self-check of the whole portal. Runs every important feature on a
#        TEMPORARY copy of the data (your real candidates are never touched)
#        and prints PASS / FAIL for each check.
# Use  : python tests/run_checks.py            (all checks, FAIL lines are shown clearly)
#        python tests/run_checks.py --quiet    (only failures and the summary)
#        python tests/run_checks.py reports    (only sections whose name contains "reports")
#        python tests/run_checks.py tools settings   (several sections)
# When : after every update, before giving the portal to the HR team.
# Needs: nothing extra (same packages as the portal).
# ==========================================================================

#-------------- Start Code for Setup (temporary data folder, test browser) -----------------
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
os.environ.pop("RT_DATA_DIR", None)
# The normal checks stay independent of SQL Server and of the login (they use the JSON fallback).
# The database and login checks run in a separate process with a temporary SQLite database below.
os.environ["RT_DB_ENGINE"] = "none"
os.environ["RT_AUTH"] = "0"

import django

django.setup()

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile as Upload
from django.test import Client, override_settings

TEMP = Path(tempfile.mkdtemp(prefix="rt_checks_"))
settings.DATA_DIR = TEMP                       # everything below runs on this temporary folder

from tracker import app_settings, data_store as ds, documents, backups, interviews as interview_logic, reports as report_logic, sql_backup   # noqa: E402
from tracker.file_io import read_table, write_table                                  # noqa: E402

HOST = {"HTTP_HOST": "localhost"}
client = Client()
RESULTS = {"pass": 0, "fail": 0}
QUIET = "--quiet" in sys.argv
ONLY = [a.lower() for a in sys.argv[1:] if not a.startswith("--")]


def ok(condition, message):
    """Record one check."""
    RESULTS["pass" if condition else "fail"] += 1
    if not condition or not QUIET:
        print(("PASS  " if condition else "FAIL  ") + message)


def get(url, c=None):
    return (c or client).get(url, **HOST)


def post(url, data=None, c=None):
    return (c or client).post(url, data or {}, **HOST)


def page(url):
    return get(url).content.decode()


def follow(response):
    """Open the page a redirect points to (to read the message shown there)."""
    return page(response["Location"].split("#")[0])


def fresh():
    """Empty temporary folder: the next call creates new demo data."""
    import shutil
    for item in TEMP.iterdir():
        shutil.rmtree(item) if item.is_dir() else item.unlink()
    ds.get_candidates()


def rows_on(html):
    return len(re.findall(r'<td class="col-sr_no', html))


def candidate_form(**changes):
    values = {"name": "Check Person", "contact": "9811100001", "experience": "Fresher", "department": "IT",
              "office": "Pune", "position": "Developer", "interview_date": "2026-12-10", "expected_ctc": "2.5",
              "interview_status": "Scheduled", "final_status": "Pending", "education": "", "interviewer": "",
              "source": "", "referred_by": "", "remark": ""}
    values.update(changes)
    return values


PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n" + b"x" * 500
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 200


def docx_bytes():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", "x")
        archive.writestr("word/document.xml", "<w/>")
    return buffer.getvalue()
#-------------- End of the code ------------------------------


#-------------- Start Code for Section: pages -----------------
def check_pages():
    fresh()
    urls = ["/", "/candidates/", "/candidates/add/", "/candidates/import/", "/interviews/", "/interviews/?view=calendar",
            "/interviews/?range=all", "/departments/", "/departments/?tab=education", "/departments/?tab=offices",
            "/reports/", "/reports/?group=month_year", "/reports/?group=office",
            "/candidates/1/", "/candidates/1/edit/", "/candidates/1/delete/", "/candidates/export/?format=csv",
            "/candidates/export/?format=xlsx", "/candidates/export/?format=xls", "/candidates/template/?format=xlsx"]
    for url in urls:
        ok(get(url).status_code == 200, f"page opens: {url}")
    ok(len(ds.get_candidates()) == 34, "first run creates 34 demo candidates")
    ok(get("/candidates/9999/").status_code == 404, "unknown candidate -> 404")
    html = page("/")
    ok("Hiring pipeline" in html and 'class="name-link"' in html, "Dashboard shows the pipeline and links to candidates")
    for name in ("Dashboard", "Candidates", "Interviews", "Master Lists", "Reports"):
        ok(f">\n      {name}\n    </a>" in html or f"{name}\n" in html, f"menu has {name}")
#-------------- End of the code ------------------------------


#-------------- Start Code for Section: add, edit, delete -----------------
def check_candidates():
    fresh()
    response = post("/candidates/add/", candidate_form())
    ok(response.status_code == 302 and "?added=" in response["Location"], "add a candidate")
    person = [p for p in ds.get_candidates() if p["name"] == "Check Person"][0]
    ok(person["contact"] == "98111 00001" and person["source"] == "Not specified" and person["interviewer"] == "Not assigned", "values cleaned, blanks get defaults")
    ok(person["sr_no"] == 35 and person["month_year"] == "Dec 2026", "Sr. No. 35 and Month & Year are automatic")
    ok(person["office"] == "Pune", "Office / Location is saved after Department")
    ok(set(["Solapur", "Pune", "Mumbai HO", "Virar"]) <= set(ds.option_lists()["office"]), "the four offices are offered in the dropdown")
    for bad, why in [({"name": ""}, "empty name"), ({"contact": "123"}, "bad phone"), ({"interview_date": "31/02/2026"}, "bad date"),
                     ({"expected_ctc": "-1"}, "bad CTC"), ({"experience": ""}, "no experience")]:
        response = post("/candidates/add/", candidate_form(**{"contact": "9811100002", **bad}))
        ok(response.status_code == 200 and "Please correct" in response.content.decode(), f"refused: {why}")
    ok(len(ds.get_candidates()) == 35, "refused forms save nothing")
    response = post("/candidates/add/", candidate_form())
    ok(response.status_code == 200 and "already has an interview" in response.content.decode(), "same contact + same date = duplicate")
    ok(post("/candidates/add/", candidate_form(interview_date="2026-12-11")).status_code == 302, "same contact on another date is allowed")
    # referral rule
    r = post("/candidates/add/", candidate_form(contact="9811100003", source="Employee Referral"))
    ok(r.status_code == 200 and "Referred by (employee name) is required" in r.content.decode(), "Employee Referral needs an employee name")
    ok(post("/candidates/add/", candidate_form(contact="9811100003", source="Employee Referral", referred_by="Anil Pawar")).status_code == 302, "with a name it is saved")
    r = post("/candidates/add/", candidate_form(contact="9811100004", source="Walk-in", referred_by="Ignored Name"))
    ok([p for p in ds.get_candidates() if p["contact"] == "98111 00004"][0]["referred_by"] == "", "employee name is dropped for other sources")
    # save and add another
    r = post("/candidates/add/", candidate_form(contact="9811100005", save_and_new="1"))
    ok(r["Location"].startswith("/candidates/add/?n=") and "Candidate added" in follow(r), "Save and add another opens an empty form with a message")
    # edit
    sr = person["sr_no"]
    form = candidate_form(name="Check Person Edited", department="HR", office="Virar", expected_ctc="3.25", version=ds.record_version(sr))
    r = post(f"/candidates/{sr}/edit/", form)
    now = ds.get_candidate(sr)
    ok(r.status_code == 302 and now["name"] == "Check Person Edited" and now["department"] == "HR"
       and now["office"] == "Virar" and now["expected_ctc"] == 3.25, "edit saves the changes, including Office")
    stale = candidate_form(name="Stale Edit", version=form["version"])
    r = post(f"/candidates/{sr}/edit/", stale)
    ok(r.status_code == 200 and "Somebody changed this candidate" in r.content.decode() and ds.get_candidate(sr)["name"] == "Check Person Edited", "edit with an old version is refused (nothing overwritten)")
    # delete
    documents.add_document(sr, "CV / Resume", "cv", Upload("cv.pdf", PDF))
    folder = TEMP / "documents" / f"{sr:06d}"
    ok(get(f"/candidates/{sr}/delete/").status_code == 200 and ds.get_candidate(sr) is not None, "opening the delete page deletes nothing")
    post(f"/candidates/{sr}/delete/")
    ok(ds.get_candidate(sr) is None and not folder.exists() and documents.list_documents(sr) == [], "delete removes the candidate and all documents")
    top = max(p["sr_no"] for p in ds.get_candidates())
    post(f"/candidates/{top}/delete/")                                  # delete the HIGHEST number ...
    new = ds.add_candidate({k: v for k, v in ds.get_candidate(1).items() if k not in ("sr_no", "month_year")})
    ok(new["sr_no"] == top + 1, f"... and the next candidate gets {top + 1}, not the deleted {top} again")
    ok(Client(enforce_csrf_checks=True).post("/candidates/2/delete/", **HOST).status_code == 403 and ds.get_candidate(2) is not None, "delete without security token is refused")
    ok(get("/candidates/2/delete/").status_code == 200 and ds.get_candidate(2) is not None, "opening the delete address (GET) never deletes")
#-------------- End of the code ------------------------------


#-------------- Start Code for Section: Candidates list (search, filters, sort, paging, actions) -----------------
def check_list():
    fresh()
    people = ds.get_candidates()
    ok(rows_on(page("/candidates/")) == 15, "15 rows per page by default")
    ok(rows_on(page("/candidates/?per_page=100")) == 34 and rows_on(page("/candidates/?per_page=7")) == 15, "rows per page: 100 works, invalid falls back to 15")
    ok(rows_on(page("/candidates/?q=Aarav")) == 1, "search by name")
    ok(rows_on(page("/candidates/?department=IT&per_page=100")) == sum(p["department"] == "IT" for p in people), "department filter")
    ok(rows_on(page("/candidates/?office=Pune&per_page=100")) == sum(p["office"] == "Pune" for p in people), "office filter")
    ok(rows_on(page("/candidates/?position=Sales%20Executive&per_page=100")) == sum(p["position"] == "Sales Executive" for p in people), "position filter")
    html = page("/candidates/?sort=expected_ctc&dir=desc&per_page=100")
    values = [float(v) for v in re.findall(r'class="num">(\d+\.?\d*)</td>', html)][:5]
    ok(values == sorted(values, reverse=True), "sort by Expected CTC, highest first")
    dates = sorted(p["interview_date"] for p in people)
    lo, hi = dates[8], dates[19]
    ok(rows_on(page(f"/candidates/?date_from={lo}&date_to={hi}&per_page=100")) == sum(lo <= p["interview_date"] <= hi for p in people), "interview date range")
    ok(rows_on(page("/candidates/?date_from=zz")) == 15, "wrong dates are ignored")
    html = page("/candidates/")
    ok(html.count("data-row-actions") == 15 and 'id="row-menu"' in html and html.count('data-field="final_status"') == 5, "Actions menu on every row with the 5 final statuses")
    # quick status change
    r = post("/candidates/1/status/", {"field": "final_status", "value": "on hold", "next": "/candidates/?department=IT"})
    ok(ds.get_candidate(1)["final_status"] == "On Hold" and r["Location"].startswith("/candidates/?department=IT&n="), "quick status change returns to the same list")
    before = dict(ds.get_candidate(1))
    for field, value in [("name", "X"), ("final_status", "Hired"), ("sr_no", "9")]:
        post("/candidates/1/status/", {"field": field, "value": value})
    ok(ds.get_candidate(1) == before, "only the two statuses can be changed this way")
    ok("evil" not in post("/candidates/1/status/", {"field": "final_status", "value": "Joined", "next": "http://evil.com/"})["Location"], "no redirect to another website")
    # bulk actions
    ok('name="sel"' in html and "data-bulk-form" in html and "Set interview status" in html
       and "Delete selected" in html and "bulk__all" in html, "Candidates list has tick boxes and bulk actions")
    ticked = page("/candidates/?sel=1&sel=3")
    ok(ticked.count('name="sel"') == 15 and ticked.count(" checked>") == 2
       and 'value="2"' in ticked, "ticked rows stay ticked after a reload")
    response = post("/candidates/bulk/", {"action": "final_status", "final_status": "Selected",
                                          "sel": ["1", "2"], "next": "/candidates/?department=IT"})
    ok(ds.get_candidate(1)["final_status"] == "Selected" and ds.get_candidate(2)["final_status"] == "Selected"
       and ds.get_candidate(3)["final_status"] != "Selected", "bulk status change updates every ticked candidate only")
    ok(response["Location"].startswith("/candidates/?department=IT&n=")
       and "Bulk update" in follow(response), "bulk status change returns to the same filtered list with a message")
    response = post("/candidates/bulk/", {"action": "interview_status", "interview_status": "Completed",
                                          "sel": ["1"], "next": "/candidates/"})
    ok(ds.get_candidate(1)["interview_status"] == "Completed" and ds.get_candidate(1)["final_status"] == "Selected",
       "bulk interview status changes only the interview status")
    r = post("/candidates/bulk/", {"action": "final_status", "final_status": "Selected", "sel": ["1"]})
    ok("already Selected" in follow(r), "a bulk change with no difference says so")
    r = post("/candidates/bulk/", {"action": "final_status", "final_status": "Hired", "sel": ["1"]})
    ok(ds.get_candidate(1)["final_status"] == "Selected" and "not allowed" in follow(r), "a bulk status outside the list is refused")
    r = post("/candidates/bulk/", {"action": "final_status", "final_status": "Joined", "sel": []})
    ok("Tick at least one candidate" in follow(r) and ds.get_candidate(1)["final_status"] == "Selected",
       "a bulk change with nothing ticked changes nothing")
    r = post("/candidates/bulk/", {"action": "delete", "sel": ["1", "2"], "next": "/candidates/?q=zz"})
    ok(r.status_code == 200 and "Delete 2 candidates?" in r.content.decode() and ds.get_candidate(1) is not None
       and ds.get_candidate(2) is not None, "bulk delete asks for confirmation in the browser first")
    documents.add_document(1, "CV / Resume", "cv", Upload("cv.pdf", PDF))
    data = {"action": "delete", "confirmed": "1", "sel": ["1", "2"], "next": "/candidates/?q=zz"}
    r = post("/candidates/bulk/", data)
    ok(ds.get_candidate(1) is None and ds.get_candidate(2) is None and ds.get_candidate(3) is not None
       and "Deleted 2 candidates." in follow(r) and r["Location"].startswith("/candidates/?q=zz&n="),
       "confirmed bulk delete removes the ticked candidates, their documents and returns to the list")
    ok(Client(enforce_csrf_checks=True).post("/candidates/bulk/", data, **HOST).status_code == 403,
       "bulk delete without security token is refused")
    ok(get("/candidates/bulk/").status_code == 405, "bulk actions only accept a form post")
#-------------- End of the code ------------------------------


#-------------- Start Code for Section: import, export, template -----------------
def check_files():
    fresh()
    total = len(ds.get_candidates())
    for fmt, mime in (("csv", "text/csv"), ("xlsx", "spreadsheetml"), ("xls", "ms-excel")):
        response = get(f"/candidates/export/?format={fmt}")
        headings, rows = read_table(response.content, "x." + fmt)
        ok(mime in response["Content-Type"] and len(rows) == total and len(headings) == 17, f"export {fmt}: {len(rows)} rows, 17 columns")
        template = get(f"/candidates/template/?format={fmt}")
        headings, rows = read_table(template.content, "t." + fmt)
        ok(len(headings) == 17 and headings.index("Office / Location") == headings.index("Department") + 1
           and rows == [], f"template {fmt}: headings only, Office after Department")
        again = post("/candidates/import/", {"file": Upload("e." + fmt, response.content)})
        ok(f"{total} cannot be imported" in again.content.decode() and "Already saved" in again.content.decode(), f"re-importing the {fmt} export finds every row already saved")
    headings = ["Candidate Name", "Department", "Office / Location", "Position", "Fresher / Experienced", "Contact No.", "Date of Interview", "Expected CTC"]
    rows = [["Good One", "IT", "Pune", "Dev", "fresher", "9870000001", "01-Nov-2026", "3.5 LPA"],
            ["Bad Phone", "IT", "", "Dev", "Fresher", "123", "02-Nov-2026", "2"],
            ["Good Two", "HR", "Virar", "Recruiter", "Exp", "+91 9870000002", "03/11/2026", "2,5"]]
    for fmt in ("csv", "xlsx", "xls"):
        fresh()
        result = post("/candidates/import/", {"file": Upload("n." + fmt, write_table(fmt, headings, rows))}).content.decode()
        token = re.search(r'name="token" value="([0-9a-f]{32})"', result)
        ok(token and "2 ready to import" in result and "1 cannot be imported" in result, f"import {fmt}: 2 good rows, 1 problem row listed")
        ok(len(ds.get_candidates()) == 34, f"import {fmt}: nothing saved at the preview step")
        post("/candidates/import/confirm/", {"token": token.group(1)})
        added = {p["name"]: p for p in ds.get_candidates()}
        ok(len(ds.get_candidates()) == 36 and added["Good One"]["expected_ctc"] == 3.5 and added["Good Two"]["expected_ctc"] == 2.5
           and added["Good One"]["office"] == "Pune" and added["Good Two"]["office"] == "Virar", f"import {fmt}: confirmed rows saved with Office")
    for name, data in [("a.txt", b"hello"), ("a.csv", b""), ("fake.xlsx", b"not excel"), ("m.csv", b"Name,Phone\nA,9811100009\n")]:
        text = post("/candidates/import/", {"file": Upload(name, data)}).content.decode()
        ok("notice--error" in text and "ready to import" not in text.split("notice--error")[0], f"bad file refused with a clear message: {name}")
    ok(get("/candidates/export/?format=pdf").status_code == 404, "unknown export type -> 404")
    ds.update_candidate(1, {"remark": "=HYPERLINK(\"http://x\")"})
    export = get("/candidates/export/?format=csv&q=hyperlink").content.decode()
    ok("'=HYPERLINK" in export, "text starting with = is protected in exports (no Excel formula)")
#-------------- End of the code ------------------------------


#-------------- Start Code for Section: Marathi / Hindi text -----------------
def check_unicode():
    fresh()
    name, dept, remark = "प्रिया पाटील", "मानव संसाधन", "उत्तम संवाद कौशल्य"
    r = post("/candidates/add/", candidate_form(name=name, department=dept, position="भरती अधिकारी", education="बी.कॉम", remark=remark, contact="9822233344"))
    ok(r.status_code == 302, "Devanagari text accepted in the form")
    ok(rows_on(page("/candidates/?q=" + "पाटील")) == 1, "search finds Devanagari text")
    for fmt in ("csv", "xlsx", "xls"):
        headings, rows = read_table(get(f"/candidates/export/?format={fmt}&q=पाटील").content, "x." + fmt)
        ok(len(rows) == 1 and rows[0][1][1] == name and rows[0][1][14] == remark, f"Devanagari survives {fmt} export")
    sr = [p for p in ds.get_candidates() if p["name"] == name][0]["sr_no"]
    documents.add_document(sr, "CV / Resume", "", Upload("प्रिया_बायोडेटा.pdf", PDF))
    record = documents.list_documents(sr)[0]
    response = get(f"/candidates/{sr}/documents/{record['id']}/?download=1")
    ok("filename*=" in response["Content-Disposition"], "document with a Marathi file name downloads")
    ok(ds.add_option("education", "बी एससी")[2] == "" and ds.add_option("education", "बी.एससी.")[1], "duplicate Devanagari spelling recognised")
    ok(post("/departments/department/rename/", {"old": dept, "new": "मनुष्यबळ विकास"}).status_code == 302 and ds.get_candidate(sr)["department"] == "मनुष्यबळ विकास", "rename a Devanagari department")
#-------------- End of the code ------------------------------


#-------------- Start Code for Section: documents -----------------
def check_documents():
    fresh()
    good = [("cv.pdf", PDF), ("p.png", PNG), ("w.docx", docx_bytes()), ("x.jpg", b"\xff\xd8\xff\xe0" + b"0" * 50),
            ("g.gif", b"GIF89a" + b"0" * 30), ("t.tif", b"II*\x00" + b"0" * 30)]
    bad = [("virus.pdf", b"MZ\x90 program"), ("a.svg", b"<svg onload=alert(1)>"), ("macro.docx", None), ("note.txt", b"hi"), ("empty.pdf", b""), ("a.exe", b"MZ")]
    sheet = io.BytesIO()
    with zipfile.ZipFile(sheet, "w") as z:
        z.writestr("word/document.xml", "<w/>"); z.writestr("word/vbaProject.bin", "macro")
    for name, data in good:
        ok(documents.check_file(Upload(name, data))[1] == "", f"allowed: {name}")
    for name, data in bad:
        data = sheet.getvalue() if data is None else data
        ok(documents.check_file(Upload(name, data))[1] != "", f"refused: {name}")
    data = {"doc_type_0": "CV / Resume", "doc_file_0": Upload("cv.pdf", PDF), "doc_type_1": "Other", "doc_file_1": Upload("bad.pdf", b"MZ")}
    r = post("/candidates/1/documents/upload/", data)
    text = follow(r)
    ok("Document saved" in text and "not a real PDF" in text and len(documents.list_documents(1)) == 1, "upload: good file saved, wrong file refused with a reason")
    record = documents.list_documents(1)[0]
    view = get(f"/candidates/1/documents/{record['id']}/")
    ok(view["Content-Type"] == "application/pdf" and view["Content-Disposition"].startswith("inline") and view["X-Content-Type-Options"] == "nosniff", "PDF opens in the browser")
    ok(get(f"/candidates/2/documents/{record['id']}/").status_code == 404 and get("/candidates/1/documents/../../x/").status_code == 404, "another candidate's address or a bad id -> 404")
    ok(re.fullmatch(r"[0-9a-f]{16}\.pdf", record["stored_name"]) is not None, "files are stored under random names")
    r = post("/candidates/add/", candidate_form(contact="9811100077", doc_type_0="CV / Resume", doc_file_0=Upload("cv2.pdf", PDF)))
    ok(r.status_code == 302 and "/candidates/" in r["Location"] and "?n=" in r["Location"], "documents can be attached while adding a candidate")
    post(f"/candidates/1/documents/{record['id']}/delete/")
    ok(documents.list_documents(1) == [], "delete a document")
    settings.MAX_DOCUMENT_MB = 0.0001
    ok("larger than" in documents.check_file(Upload("big.pdf", PDF))[1], "size limit enforced")
    settings.MAX_DOCUMENT_MB = 10
    _check_antivirus()
#-------------- End of the code ------------------------------


#-------------- Start Code for Optional virus scan (fake scanner script) -----------------
def _check_antivirus():
    from tracker import antivirus
    fresh()
    script = str(PROJECT / "tests" / "fake_av.sh")
    ok(not antivirus.enabled() and antivirus.scan_file(TEMP / "x.pdf")[0] == "skipped",
       "virus scan is off by default (no RT_AV_SCAN_CMD)")
    with override_settings(AV_SCAN_CMD=f"{script} --scan", AV_SCAN_TIMEOUT=5):
        state = antivirus.state()
        ok(antivirus.enabled() and "On - fake_av.sh" in state["text"] and "--scan" in state["command"]
           and state["timeout"] == 5 and not state["fail_open"], "Settings facts show the scanner state")
        ok(antivirus.scan_file(TEMP / "clean.pdf", "clean.pdf") == ("clean", ""), "scanner exit 0 = clean")
        status, detail = antivirus.scan_file(TEMP / "infected.pdf", "infected.pdf")
        ok(status == "infected" and "found" in detail.lower(), "scanner exit 1 = infected")
        status, detail = antivirus.scan_file(TEMP / "error.pdf", "error.pdf")
        ok(status == "error" and "database missing" in detail, "scanner exit 2 = scanner error")
        ok(antivirus.detects_threat("Threat detected: Eicar") and not antivirus.detects_threat("No viruses found"),
           "detection words are recognised but 'no viruses found' is clean")
        ok("Virus scan" in page("/settings/") and "fake_av.sh" in page("/settings/"),
           "Settings page shows whether the scanner is on and its command")
        fresh()
        ds.get_candidates()
        good = {"doc_type_0": "CV / Resume", "doc_file_0": Upload("clean.pdf", PDF)}
        r = post("/candidates/1/documents/upload/", good)
        text = follow(r)
        ok("Document saved" in text and len(documents.list_documents(1)) == 1, "clean file is saved")
        infected = Upload("infected.pdf", PDF)
        r = post("/candidates/1/documents/upload/", {"doc_type_0": "CV / Resume", "doc_file_0": infected})
        text = follow(r)
        folder = TEMP / "documents" / "000001"
        ok("antivirus scanner found a threat" in text and "was not saved" in text
           and len(documents.list_documents(1)) == 1 and not any("infected" in f.name for f in folder.glob("*"))
           and not list((TEMP / "tmp").glob("scan_*.part")),
           "infected file is refused with a reason, not saved and the temporary copy is removed")
        r = post("/candidates/1/documents/upload/", {"doc_type_0": "CV / Resume", "doc_file_0": Upload("error.pdf", PDF)})
        text = follow(r)
        ok("could not check it" in text and len(documents.list_documents(1)) == 1,
           "scanner error refuses the file (no silent accept)")
        r = post("/candidates/1/documents/upload/", {"doc_type_0": "CV / Resume", "doc_file_0": Upload("clean2.pdf", PDF),
                                                     "doc_type_1": "Other", "doc_file_1": Upload("error.pdf", PDF)})
        text = follow(r)
        ok("Document saved: CV / Resume - clean2" in text and "could not check it" in text
           and len(documents.list_documents(1)) == 2, "a good row is saved while the next refused row is reported")
    with override_settings(AV_SCAN_CMD=f"{script} --scan", AV_SCAN_TIMEOUT=5, AV_FAIL_OPEN=True):
        fresh()
        ds.get_candidates()
        r = post("/candidates/1/documents/upload/", {"doc_type_0": "CV / Resume", "doc_file_0": Upload("error.pdf", PDF)})
        ok("Document saved" in follow(r) and len(documents.list_documents(1)) == 1,
           "RT_AV_FAIL_OPEN=1 lets the file through when the scanner fails")
        r = post("/candidates/1/documents/upload/", {"doc_type_0": "CV / Resume", "doc_file_0": Upload("infected.pdf", PDF)})
        ok("found a threat" in follow(r), "RT_AV_FAIL_OPEN=1 still refuses an infected file")
    with override_settings(AV_SCAN_CMD=f"{script} --scan", AV_SCAN_TIMEOUT=5):
        fresh()
        ds.get_candidates()
        r = post("/candidates/add/", candidate_form(contact="9811100099", doc_type_0="CV / Resume",
                                                    doc_file_0=Upload("infected.pdf", PDF)))
        text = follow(r)
        saved = ds.get_candidates()[-1]
        ok(saved["name"] == "Check Person" and f"/candidates/{saved['sr_no']}/" in r["Location"]
           and "antivirus scanner found a threat" in text and len(documents.list_documents(saved["sr_no"])) == 0,
           "infected file on the Add form is refused while the candidate is saved")
    with override_settings(AV_SCAN_CMD=str(PROJECT / "tests" / "missing_scanner"), AV_SCAN_TIMEOUT=5):
        status, detail = antivirus.scan_file(TEMP / "ok.pdf")
        ok(status == "error" and "could not be started" in detail, "a missing scanner program is an error")
        fresh()
        ds.get_candidates()
        r = post("/candidates/1/documents/upload/", {"doc_type_0": "CV / Resume", "doc_file_0": Upload("clean.pdf", PDF)})
        ok("could not check it" in follow(r) and len(documents.list_documents(1)) == 0,
           "a missing scanner refuses uploads when scanning is switched on")
#-------------- End of the code ------------------------------


#-------------- Start Code for Section: dropdown (+) and Master Lists -----------------
def check_masters():
    fresh()
    r = post("/candidates/options/add/", {"field": "education", "value": "B.C.A."})
    ok(r.json() == {"ok": True, "value": "B.C.A.", "existing": False}, "(+) adds a new Education")
    ok(post("/candidates/options/add/", {"field": "education", "value": "bca"}).json()["existing"], "(+) recognises another spelling of an existing value")
    ok(post("/candidates/options/add/", {"field": "nofield", "value": "x"}).status_code == 400, "(+) refuses an unknown list")
    for tab in ("departments", "education", "offices", "sources", "interviewers", "employees"):
        ok(get(f"/departments/?tab={tab}").status_code == 200, f"Master Lists tab opens: {tab}")
    n_it = sum(p["department"] == "IT" for p in ds.get_candidates())
    post("/departments/department/rename/", {"old": "IT", "new": "Information Technology"})
    ok(sum(p["department"] == "Information Technology" for p in ds.get_candidates()) == n_it, "rename a department changes every candidate that uses it")
    ok("already exists" in follow(post("/departments/department/rename/", {"old": "Sales", "new": "accounts"})), "renaming to an existing name is refused (use Merge)")
    post("/departments/department/add/", {"name": "Acounts"})
    ds.update_candidate(2, {"department": "Acounts"})
    post("/departments/department/merge/", {"old": "Acounts", "target": "Accounts"})
    ok(ds.get_candidate(2)["department"] == "Accounts" and "Acounts" not in ds.option_lists()["department"], "merge fixes a typo everywhere")
    ok("used by" in follow(post("/departments/department/delete/", {"old": "Sales"})), "a name in use cannot be deleted")
    post("/departments/department/add/", {"name": "Legal"})
    ok("deleted" in follow(post("/departments/department/delete/", {"old": "Legal"})), "an unused name can be deleted")
    before = [dict(p) for p in ds.get_candidates()]
    for action, data in [("rename", {"old": "Employee Referral", "new": "Referral"}), ("delete", {"old": "Employee Referral"}),
                         ("merge", {"old": "Employee Referral", "target": "Naukri"}), ("merge", {"old": "Naukri", "target": "Employee Referral"})]:
        post(f"/departments/source/{action}/", data)
    ok([dict(p) for p in ds.get_candidates()] == before, "the source Employee Referral is protected")
    ok(get("/departments/?sort=most&show=unused").status_code == 200 and "Unused" in page("/departments/?tab=education&sort=fewest"), "sort and show choices work")
    post("/departments/office/add/", {"name": "Nashik"})
    ok("Nashik" in ds.option_lists()["office"], "add an Office choice")
    post("/departments/office/rename/", {"old": "Nashik", "new": "Nashik City"})
    ok("Nashik City" in ds.option_lists()["office"] and "Nashik" not in ds.option_lists()["office"], "rename an Office choice")
    ok("deleted" in follow(post("/departments/office/delete/", {"old": "Nashik City"})), "delete an unused Office choice")
    ok(ds.option_extras("office") == [] and ds.option_lists()["office"].count("Solapur") == 1,
       "starting offices are offered but not counted as names added with +")
    post("/departments/office/rename/", {"old": "Solapur", "new": "Solapur HQ"})
    ok("Solapur HQ" in ds.option_lists()["office"] and "Solapur" not in ds.option_lists()["office"],
       "a starting Office can be renamed and stays renamed")
    post("/departments/office/rename/", {"old": "Solapur HQ", "new": "Solapur"})
    ok(Client(enforce_csrf_checks=True).post("/departments/department/rename/", {"old": "HR", "new": "H"}, **HOST).status_code == 403, "changes need a security token")
#-------------- End of the code ------------------------------


#-------------- Start Code for Section: interviews -----------------
def check_interviews():
    fresh()
    today = date.today()
    ds.update_candidate(29, {"interview_date": today - timedelta(days=3)})      # a past interview that is still Scheduled
    ds.update_candidate(30, {"interview_date": today})
    stats = {s["label"]: s["value"] for s in interview_logic.build_interviews_context({}, today)["stats"]}
    ok(stats["Need an update"] == 1 and stats["Today"] == 1, "Interviews: overdue and today are counted")
    for url in ["/interviews/?range=overdue", "/interviews/?range=week", "/interviews/?range=all", "/interviews/?view=calendar&month=2026-02", "/interviews/?date=2026-11-01", "/interviews/?range=bogus&page=zz"]:
        ok(get(url).status_code == 200, f"Interviews page opens: {url}")
    ok("Needs update" in page("/interviews/?range=overdue") and "iv--alert" in page("/interviews/?range=overdue"), "overdue list shows the flagged interview")
    before = dict(ds.get_candidate(5))
    new_date = (today + timedelta(days=12)).isoformat()
    r = post("/interviews/5/update/", {"interview_date": new_date, "interview_status": "rescheduled", "interviewer": "Priya Joshi",
                                       "final_status": "On Hold", "next": "/interviews/?range=all"})
    after = ds.get_candidate(5)
    ok(after["interview_status"] == "Rescheduled" and after["interviewer"] == "Priya Joshi" and after["interview_date"].isoformat() == new_date, "Update saves date, status, interviewer and final status")
    ok(all(after[k] == before[k] for k in before if k not in ("interview_date", "interview_status", "interviewer", "final_status", "month_year")), "Update changes nothing else")
    ok(r["Location"].startswith("/interviews/?range=all&n="), "returns to the same page")
    snapshot = dict(ds.get_candidate(5))
    post("/interviews/5/update/", {"interview_date": "31/02/2026", "interview_status": "Scheduled", "interviewer": "", "final_status": "Pending"})
    ok(ds.get_candidate(5) == snapshot, "a wrong date changes nothing")
    for nxt in ("http://evil.com/", "//evil.com/", "/candidates/"):
        loc = post("/interviews/5/update/", {"interview_date": new_date, "interview_status": "Scheduled", "interviewer": "", "final_status": "Pending", "next": nxt})["Location"]
        ok(loc.startswith("/interviews/") and "evil" not in loc, f"safe return address for next={nxt}")
#-------------- End of the code ------------------------------


#-------------- Start Code for Section: reports -----------------
def check_reports():
    fresh()
    today = date.today()
    people = ds.get_candidates()

    def manual(rows):
        f = lambda status: sum(p["final_status"] == status for p in rows)
        positive = f("Selected") + f("Joined")
        decided = positive + f("Rejected")
        return {"candidates": len(rows), "interviewed": sum(p["interview_status"] == "Completed" for p in rows),
                "no_show": sum(p["interview_status"] == "No Show" for p in rows), "selected": f("Selected"), "joined": f("Joined"),
                "rejected": f("Rejected"), "on_hold": f("On Hold"), "pending": f("Pending"),
                "selection_rate": round(positive / decided * 100) if decided else None,
                "join_rate": round(f("Joined") / positive * 100) if positive else None,
                "avg_ctc": round(sum(p["expected_ctc"] for p in rows) / len(rows), 1) if rows else None}

    for group, _, _ in report_logic.GROUPS:
        data = report_logic.report_data({"group": group}, today)
        pool = [p for p in people if p[group]] if group == "referred_by" else people
        correct = all(row["m"][k] == v for row in data["rows"] for k, v in manual([p for p in pool if p[group] == row["name"]]).items())
        ok(correct and data["total"]["candidates"] == len(pool), f"report by {group}: every number matches an independent count")
        if data["rows"]:
            row = data["rows"][0]
            counted = rows_on(page(row["url"] + "&per_page=100"))
            ok(counted == row["m"]["candidates"], f"report by {group}: the link of '{row['name']}' opens exactly the {counted} counted candidates")
    from tracker.services import build_dashboard_context
    dash = build_dashboard_context(today)
    rate = [s["value"] for s in dash["stats"] if "Selection rate" in s["label"]][0]
    ok(f"{report_logic.report_data({}, today)['all']['selection_rate']}%" == rate, f"selection rate equals the Dashboard's ({rate})")
    # periods
    count = lambda params: report_logic.report_data(params, today)["all"]["candidates"]
    within = lambda a, b: sum(a <= p["interview_date"] <= b for p in people)
    ok(count({"period": "last30"}) == within(today - timedelta(days=30), today), "period: last 30 days")
    ok(count({"period": "year"}) == within(date(today.year, 1, 1), date(today.year, 12, 31)), "period: this year")
    lo, hi = sorted(p["interview_date"] for p in people)[8], sorted(p["interview_date"] for p in people)[19]
    ok(count({"period": "custom", "date_from": lo.isoformat(), "date_to": hi.isoformat()}) == within(lo, hi), "period: custom dates, both ends included")
    ok(count({"office": "Pune"}) == sum(p["office"] == "Pune" for p in people), "office filter counts only that office")
    # previous period comparison
    fixed = date(2026, 12, 18)
    for period, expected in (("month", (date(2026, 10, 31), date(2026, 11, 30))),
                             ("last_month", (date(2026, 10, 2), date(2026, 10, 31))),
                             ("last30", (date(2026, 10, 18), date(2026, 11, 17))),
                             ("quarter", (date(2026, 7, 1), date(2026, 9, 30))),
                             ("year", (date(2025, 1, 1), date(2025, 12, 31)))):
        prev = report_logic.previous_range(period, fixed)
        ok(prev is not None and (prev[0], prev[1]) == expected, f"previous period for {period} ends the day before the period starts and has the same length")
    week = report_logic.previous_range("custom", fixed, "2026-12-08", "2026-12-14")
    ok(week is not None and (week[0], week[1]) == (date(2026, 12, 1), date(2026, 12, 7)),
       "previous period for custom dates is the same number of days just before")
    ok(report_logic.previous_range("all", fixed) is None
       and report_logic.previous_range("custom", fixed, "2026-12-08", "") is None
       and report_logic.previous_range("custom", fixed, "2026-12-14", "2026-12-08") is None,
       "no previous period for All dates or an incomplete / reversed custom range")
    compared = report_logic.build_reports_context({"period": "month"}, today)["comparison"]
    ok(len(compared) == 8 and compared[0]["label"] == "Candidates"
       and compared[0]["now"] == str(report_logic.report_data({"period": "month"}, today)["all"]["candidates"])
       and compared[0]["change"].startswith(("+", "-", "0")),
       "comparison panel has the 8 key numbers and this period matches the key numbers")
    real_today = report_logic.report_data({"period": "month"}, date(2026, 12, 18))
    ok(real_today["previous"] is not None and real_today["previous_text"].startswith("31 Oct 2026 to 30 Nov 2026"),
       "previous period for This month on 18 Dec 2026 is 31 Oct to 30 Nov (same length)")
    ok('id="compare-title"' in page("/reports/?period=month")
       and 'id="compare-title"' not in page("/reports/?period=all")
       and 'id="compare-title"' not in page("/reports/?period=custom"),
       "comparison is shown for a real period and hidden for All dates / incomplete custom range")
    months_now = report_logic.report_data({"period": "month", "date_from": "", "date_to": ""}, date(2026, 12, 18))
    prev_people = [p for p in people if date(2026, 10, 31) <= p["interview_date"] <= date(2026, 11, 30)]
    ok(months_now["previous"]["candidates"] == len(prev_people), "previous period counts candidates from that earlier range")
    ok(report_logic.report_data({"period": "custom", "date_from": hi.isoformat(), "date_to": lo.isoformat()}, today)["period_error"] != "", "from after to -> message")
    ok(get("/reports/?group=zz&period=zz&date_from=x&department=Nope").status_code == 200, "garbage in the address -> no crash")
    ok("No candidates in this period" in page("/reports/?department=Nope"), "empty result shows a friendly message")
    # sorting and chart
    for key in report_logic.METRIC_KEYS:
        data = report_logic.report_data({"group": "department", "sort": key, "dir": "desc"}, today)
        values = [row["m"][key] if row["m"][key] is not None else -1 for row in data["rows"]]
        ok(values == sorted(values, reverse=True), f"sort by {key}, highest first")
    months = report_logic.report_data({"group": "month_year", "sort": "name", "dir": "desc"}, today)["rows"]
    ok([r["first_date"] for r in months] == sorted([r["first_date"] for r in months], reverse=True), "months sort by time, not alphabetically")
    ok('class="r-chart"' in page("/reports/") and len(report_logic.build_reports_context({"group": "position"}, today)["chart"]) == 12, "bar chart shows at most 12 rows")
    # export
    for fmt in ("csv", "xlsx", "xls"):
        headings, rows = read_table(get(f"/reports/export/?format={fmt}&group=department&sort=joined&dir=desc").content, "r." + fmt)
        joined = [float(r[1][5]) for r in rows[:-1]]
        ok(headings[0] == "Department" and rows[-1][1][0] == "Total" and joined == sorted(joined, reverse=True), f"export {fmt}: follows the screen sort, Total row last")
        office_headings, _ = read_table(get(f"/reports/export/?format={fmt}&group=office").content, "o." + fmt)
        ok(office_headings[0] == "Office / Location", f"export {fmt}: By office uses the Office heading")
    ds.update_candidate(1, {"department": "<script>alert(1)</script>"})
    ok("<script>alert(1)" not in page("/reports/") and "&lt;script&gt;" in page("/reports/"), "markup in a name is escaped")
    ds.update_candidate(1, {"department": "IT"})
    for p in ds.get_candidates():
        ds.delete_candidate(p["sr_no"])
    ok(all(get(f"/reports/?group={g}").status_code == 200 for g, _, _ in report_logic.GROUPS) and get("/reports/export/?format=xlsx").status_code == 200, "empty portal: reports and export still work")
#-------------- End of the code ------------------------------


#-------------- Start Code for Section: safety (damaged file, backups, error pages) -----------------
def check_safety():
    fresh()
    good = (TEMP / "candidates.json").read_text(encoding="utf-8")
    for label, content in (("damaged", "{ not json"), ("empty", "")):
        (TEMP / "candidates.json").write_text(content, encoding="utf-8")
        r = get("/candidates/")
        ok(r.status_code == 503 and "cannot be read" in r.content.decode() and "restore_backup.py" in r.content.decode(), f"{label} data file: friendly help page")
        post("/candidates/add/", {"name": "x"})
        ok((TEMP / "candidates.json").read_text(encoding="utf-8") == content, f"{label} data file is never overwritten")
    (TEMP / "candidates.json").write_text(good, encoding="utf-8")
    ds.delete_candidate(34)
    today = date.today().isoformat()
    copy = TEMP / "backups" / f"candidates_{today}.json"
    ok(copy.exists() and len(json.loads(copy.read_text(encoding="utf-8"))["candidates"]) == 34, "daily safety copy holds the data from before the first change")
    ds.delete_candidate(33)
    ok(len(json.loads(copy.read_text(encoding="utf-8"))["candidates"]) == 34, "second change on the same day keeps the same copy")
    ok(backups.list_backups("candidates")[0] == copy.name, "backups are listed newest first")
    with override_settings(DEBUG=False):
        r = get("/candidates/9999/")
        ok(r.status_code == 404 and "This page was not found" in r.content.decode(), "friendly 404 page")
    c500 = Client(raise_request_exception=False)
    import tracker.views as views
    original = views.build_dashboard_context
    views.build_dashboard_context = lambda *a, **k: 1 / 0
    with override_settings(DEBUG=False):
        r = get("/", c500)
    views.build_dashboard_context = original
    ok(r.status_code == 500 and "Something went wrong" in r.content.decode() and "ZeroDivision" not in r.content.decode(), "friendly 500 page without technical details")
    r = Client(enforce_csrf_checks=True, raise_request_exception=False).post("/candidates/add/", {"name": "x"}, **HOST)
    ok(r.status_code == 403 and "This form has expired" in r.content.decode(), "friendly 'form expired' page")
    ok("data:image/svg+xml" in page("/"), "favicon is built into the page")
#-------------- End of the code ------------------------------


#-------------- Start Code for Section: settings -----------------
def check_settings():
    fresh()
    html = page("/settings/")
    ok(get("/settings/").status_code == 200 and "Download full backup" in html and "Portal version" in html, "Settings page opens with data overview, backup and system facts")
    ok("SQL Database Backup" in html and "Not available: the portal is not using SQL Server." in html
       and "data-sql-backup" not in html, "the SQL Database Backup container is shown as not available in JSON mode")
    ok(html.index("Saved data and backup") < html.index("SQL Database Backup") < html.index('id="system-title"'),
       "the SQL Database Backup container sits under Saved data and backup, before System")
    ok(sql_backup.backup_file_name(datetime(2026, 12, 14, 9, 5, 7)) == "Recruitment-Tracker-v1-0-14122026-090507.bak", "SQL backup name uses Recruitment-Tracker-v1-0-DDMMYYYY-HHMMSS.bak")
    sql = sql_backup.backup_sql("RecruitmentTracker-v1-0", r"D:\X\SQL-DB-Backup\a.bak")
    ok("BACKUP DATABASE [RecruitmentTracker-v1-0]" in sql and "WITH COMPRESSION, CHECKSUM" in sql and "INIT" not in sql, "SQL backup command is compressed and never overwrites")
    ok(sql_backup.backup_sql("a]b", "'c'") == "BACKUP DATABASE [a]]b] TO DISK = N'''c''' WITH COMPRESSION, CHECKSUM, STATS = 10;", "SQL backup command quotes names and paths safely")
    ok(sql_backup.backup_folder().name == "SQL-DB-Backup" and sql_backup.backup_folder().parent == Path(PROJECT), "SQL backup folder sits at the project root")

    # --- Wrong place / no file: ask SQL Server, then explain clearly ---
    from unittest.mock import patch as _patch
    calls = []
    class _FakeCursor:
        description = None
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def execute(self, sql): calls.append(sql)
        def fetchall(self): return []
        def nextset(self): return False
    class _FakeConn:
        def cursor(self): return _FakeCursor()
    class _FakeConnections(dict):
        def __getitem__(self, name): return _FakeConn()
    ok_diary = _FakeCursor()
    ok_diary.execute = lambda sql: calls.append(sql)
    ok_diary.fetchone = lambda: ("D",)
    class _DoneCursor(_FakeCursor):
        def execute(self, sql):
            calls.append(sql)
            self._sql = sql
        def fetchone(self):
            if "backupset" in self._sql: return ("D",)
            return ("NT SERVICE\MSSQLSERVER",)
    class _DoneConn:
        def cursor(self): return _DoneCursor()
    class _DoneConnections(dict):
        def __getitem__(self, name): return _DoneConn()
    with override_settings(DB_ENGINE_NAME="sqlserver", DB_NAME="RecruitmentTracker-v1-0"), \
         _patch("tracker.sql_backup.connections", _DoneConnections()), \
         _patch("tracker.sql_backup.backup_folder", return_value=TEMP / "SQL-DB-Backup"), \
         _patch("tracker.sql_backup._run", return_value=None):
        try:
            sql_backup.run_backup(datetime(2026, 12, 14, 9, 5, 7))
            wrong_place = ""
        except sql_backup.BackupError as problem:
            wrong_place = str(problem)
    ok("wrote the backup, but not on this PC" in wrong_place and "SQL Server PC" in wrong_place
       and any("msdb.dbo.backupset" in c for c in calls),
       "when the file is missing but SQL Server confirms the backup, the notice says it is on the SQL Server PC")
    no_confirm_calls = []
    class _DeniedCursor(_FakeCursor):
        def execute(self, sql):
            no_confirm_calls.append(sql)
            self._sql = sql
        def fetchone(self):
            if "backupset" in self._sql:
                raise RuntimeError("no permission on msdb")
            return ("NT SERVICE\\MSSQLSERVER",)
    class _DeniedConn:
        def cursor(self): return _DeniedCursor()
    class _DeniedConnections(dict):
        def __getitem__(self, name): return _DeniedConn()
    with override_settings(DB_ENGINE_NAME="sqlserver", DB_NAME="RecruitmentTracker-v1-0"), \
         _patch("tracker.sql_backup.connections", _DeniedConnections()), \
         _patch("tracker.sql_backup.backup_folder", return_value=TEMP / "SQL-DB-Backup"), \
         _patch("tracker.sql_backup._run", return_value=None):
        try:
            sql_backup.run_backup(datetime(2026, 12, 14, 9, 5, 7))
            unknown = ""
        except sql_backup.BackupError as problem:
            unknown = str(problem)
    ok("server could not confirm the backup" in unknown and "SUSER_SNAME" in " ".join(no_confirm_calls)
       and "NT SERVICE\\MSSQLSERVER" in unknown,
       "when SQL Server cannot confirm the backup the notice asks about folder write access and names the SQL login")
    class _EmptyBackupsCursor(_FakeCursor):
        def execute(self, sql):
            self._sql = sql
        def fetchone(self):
            return None
    class _EmptyBackupsConn:
        def cursor(self): return _EmptyBackupsCursor()
    class _EmptyBackupsConnections(dict):
        def __getitem__(self, name): return _EmptyBackupsConn()
    with override_settings(DB_ENGINE_NAME="sqlserver", DB_NAME="RecruitmentTracker-v1-0"), \
         _patch("tracker.sql_backup.connections", _EmptyBackupsConnections()), \
         _patch("tracker.sql_backup.backup_folder", return_value=TEMP / "SQL-DB-Backup"), \
         _patch("tracker.sql_backup._run", return_value=None):
        try:
            sql_backup.run_backup(datetime(2026, 12, 14, 9, 5, 7))
            not_written = ""
        except sql_backup.BackupError as problem:
            not_written = str(problem)
    ok("no backup file was written" in not_written and "service account can write" in not_written,
       "when SQL Server has no fresh backup row the notice reports the file was not written")
    with override_settings(DB_ENGINE_NAME="sqlserver", DB_SERVER=r"PC2\SQLEXPRESS"), \
         _patch("tracker.sql_backup.connections", _EmptyBackupsConnections()), \
         _patch("tracker.sql_backup.backup_folder", return_value=TEMP / "SQL-DB-Backup"), \
         _patch("tracker.sql_backup._run", return_value=None):
        try:
            sql_backup.run_backup(datetime(2026, 12, 14, 9, 5, 7))
            remote = ""
        except sql_backup.BackupError as problem:
            remote = str(problem)
    ok(r"PC2\SQLEXPRESS" in remote and "create the same folder there" in remote,
       "for a remote SQL Server the notice says to create the folder on the SQL Server PC")

    # --- Fallbacks: instance default backup folder when the project folder refuses ---
    import tempfile as _tempfile
    _fb_tmp = Path(_tempfile.mkdtemp(prefix="rt_bak_fallback_"))
    _fb_server = _fb_tmp / "ServerDefault"
    _fb_server.mkdir()
    _fb_project = _fb_tmp / "Project" / "SQL-DB-Backup"
    _fb_project.mkdir(parents=True)
    _fb_cmds = []
    def _fake_run(sql):
        _fb_cmds.append(sql)
        if f"TO DISK = N'{_fb_project / sql_backup.backup_file_name(datetime(2026, 12, 14, 9, 5, 7))}'" in sql:
            from django.db.utils import OperationalError
            raise OperationalError("Operating system error 5(Access is denied.) on backup device")
        (_fb_server / sql_backup.backup_file_name(datetime(2026, 12, 14, 9, 5, 7))).write_bytes(b"BAK-BYTES")
    class _DefaultDirCursor(_FakeCursor):
        def execute(self, sql):
            self._sql = sql
        def fetchone(self):
            if "InstanceDefaultBackupPath" in self._sql:
                return (str(_fb_server),)
            if "dm_server_services" in self._sql:
                return ("NT SERVICE\\MSSQLSERVER",)
            return ("sa",)
    class _DefaultDirConn:
        def cursor(self): return _DefaultDirCursor()
    class _DefaultDirConnections(dict):
        def __getitem__(self, name): return _DefaultDirConn()
    with override_settings(DB_ENGINE_NAME="sqlserver", DB_NAME="RecruitmentTracker-v1-0"), \
         _patch("tracker.sql_backup.connections", _DefaultDirConnections()), \
         _patch("tracker.sql_backup.backup_folder", return_value=_fb_project), \
         _patch("tracker.sql_backup._run", side_effect=_fake_run):
        try:
            _fb_result = sql_backup.run_backup(datetime(2026, 12, 14, 9, 5, 7))
        except sql_backup.BackupError as problem:
            _fb_result = {"error": str(problem)}
    ok("error" not in _fb_result and Path(_fb_result["path"]) == _fb_project / "Recruitment-Tracker-v1-0-14122026-090507.bak"
       and _fb_result["size"] == 9 and not (_fb_server / "Recruitment-Tracker-v1-0-14122026-090507.bak").exists()
       and any(str(_fb_server) in c for c in _fb_cmds),
       "when the project folder refuses the write, the backup is made in the SQL Server default backup folder and moved into SQL-DB-Backup")
    _fb_cmds.clear()
    _fb_empty_server = _fb_tmp / "EmptyDefault"
    _fb_empty_server.mkdir()
    class _EmptyDirCursor(_DefaultDirCursor):
        def fetchone(self):
            if "InstanceDefaultBackupPath" in self._sql:
                return (str(_fb_empty_server),)
            return super().fetchone()
    class _EmptyDirConn:
        def cursor(self): return _EmptyDirCursor()
    class _EmptyDirConnections(dict):
        def __getitem__(self, name): return _EmptyDirConn()
    def _fake_run_missing(sql):
        _fb_cmds.append(sql)
        if f"TO DISK = N'{_fb_project / sql_backup.backup_file_name(datetime(2026, 12, 14, 9, 5, 8))}'" in sql:
            from django.db.utils import OperationalError
            raise OperationalError("Operating system error 5(Access is denied.)")
    with override_settings(DB_ENGINE_NAME="sqlserver", DB_NAME="RecruitmentTracker-v1-0"), \
         _patch("tracker.sql_backup.connections", _EmptyDirConnections()), \
         _patch("tracker.sql_backup.backup_folder", return_value=_fb_project), \
         _patch("tracker.sql_backup._run", side_effect=_fake_run_missing):
        try:
            sql_backup.run_backup(datetime(2026, 12, 14, 9, 5, 8))
            _fb_missing = ""
        except sql_backup.BackupError as problem:
            _fb_missing = str(problem)
    ok("SQL Server could not create the backup" in _fb_missing and "NT SERVICE\\MSSQLSERVER" in _fb_missing,
       "a refused fallback write names the SQL Server service account in the error")

    # --- .bak retention (keep newest N portal backups, never other files) ---
    import tempfile as _tempfile
    tmp = Path(_tempfile.mkdtemp(prefix="rt_bak_keep_"))
    earlier = [datetime(2026, 12, 1, 9, 0, 0) + timedelta(seconds=n) for n in range(5)]
    for moment in earlier:
        (tmp / sql_backup.backup_file_name(moment)).write_bytes(b"BAK")
    (tmp / "Notes.txt").write_text("keep me", encoding="utf-8")
    (tmp / "Other-backup.bak").write_bytes(b"other")
    removed = sql_backup.prune_old(tmp, keep=2)
    remaining = sorted(p.name for p in tmp.glob("*.bak"))
    ok(sorted(p.name for p in removed) == sorted(sql_backup.backup_file_name(m) for m in earlier[:3])
          and remaining == sorted([sql_backup.backup_file_name(m) for m in earlier[3:]] + ["Other-backup.bak"])
          and (tmp / "Notes.txt").exists(),
          "prune_old keeps the newest .bak files and leaves other files alone")
    ok(sql_backup.keep_count() == 14 and sql_backup.old_backups(tmp, keep=14) == []
          and sql_backup.prune_old(tmp, keep=14) == [],
          "default retention keeps up to 14 portal .bak files")
    with override_settings(SQL_BACKUP_KEEP=0):
        ok(sql_backup.keep_count() == sql_backup.DEFAULT_KEEP, "an invalid retention value falls back to 14")
    page_html = page("/")
    ok("Recruitment Tracker" in page_html and "HR Team" in page_html and 'data-theme="dark"' in page_html and ">RT<" in page_html, "standard portal name, team name, theme and initials")
    ok(app_settings.initials("Recruitment Tracker") == "RT" and app_settings.initials("Acme") == "AC" and app_settings.initials("") == "RT", "initials of the portal name")

    # --- saving ---
    r = post("/settings/save/", {"portal_name": "Acme Hiring", "team_name": "Acme HR", "default_theme": "blue", "rows_per_page": "25"})
    ok(r.status_code == 302 and "Settings saved" in follow(r), "valid settings are saved with a message")
    ok(json.loads((TEMP / "app_settings.json").read_text(encoding="utf-8")) == {"portal_name": "Acme Hiring", "team_name": "Acme HR", "default_theme": "blue", "rows_per_page": 25}, "stored in data/app_settings.json")
    home = page("/")
    ok("Acme Hiring" in home and "Acme HR" in home and ">AH<" in home and "<title>Dashboard | Acme Hiring</title>" in home, "menu, initials and browser title follow the settings")
    ok('data-theme="blue"' in home, "default theme is written into every page")
    ok(rows_on(page("/candidates/")) == 25 and '<option value="25" selected>' in page("/candidates/"), "Candidates list uses the standard rows per page (25)")
    ok(rows_on(page("/candidates/?per_page=15")) == 15, "the list's own choice still wins")
    ok("per_page=25" not in page("/candidates/"), "links stay short when the standard is used")
    ok(len(read_table(get("/candidates/export/?format=csv").content, "x.csv")[1]) == 34, "export is not limited by rows per page")
    ok("Acme Hiring" in page("/reports/") and "Acme HR" in page("/reports/"), "printed report heading names the team")
    r = post("/settings/save/", {"portal_name": "Acme Hiring", "team_name": "Acme HR", "default_theme": "lite", "rows_per_page": "50"})
    ok((TEMP / "backups" / f"app_settings_{date.today().isoformat()}.json").exists(), "daily safety copy of the settings file")

    # --- refused values ---
    saved = (TEMP / "app_settings.json").read_text(encoding="utf-8")
    for values, why in [({"portal_name": ""}, "empty portal name"), ({"team_name": "x" * 41}, "team name too long"),
                        ({"default_theme": "purple"}, "unknown theme"), ({"rows_per_page": "7"}, "rows per page not in the list"),
                        ({"rows_per_page": "abc"}, "rows per page not a number")]:
        data = {"portal_name": "P", "team_name": "T", "default_theme": "dark", "rows_per_page": "15", **values}
        r = post("/settings/save/", data)
        ok(r.status_code == 200 and "Nothing was saved" in r.content.decode() and (TEMP / "app_settings.json").read_text(encoding="utf-8") == saved, f"refused: {why}")
    r = post("/settings/save/", {"portal_name": "Typed Name", "team_name": "", "default_theme": "dark", "rows_per_page": "15"})
    ok('value="Typed Name"' in r.content.decode(), "typed values stay in the form after an error")
    r = post("/settings/save/", {"portal_name": "<b>Hack</b>", "team_name": "<script>alert(1)</script>", "default_theme": "dark", "rows_per_page": "15"})
    html = page("/")
    ok("<script>alert(1)" not in html and "<b>Hack</b>" not in html and "&lt;script&gt;" in html, "markup in the names is escaped")
    ok(get("/settings/save/").status_code == 405 and get("/settings/backup/").status_code == 405, "changes and the backup need POST")
    ok(Client(enforce_csrf_checks=True).post("/settings/save/", {"portal_name": "x"}, **HOST).status_code == 403, "saving needs the security token")

    # --- damaged settings file ---
    (TEMP / "app_settings.json").write_text("{ broken", encoding="utf-8")
    ok(get("/").status_code == 200 and "Recruitment Tracker" in page("/") and get("/settings/").status_code == 200, "a damaged settings file means standard values, no crash")
    (TEMP / "app_settings.json").write_text(json.dumps({"portal_name": "", "default_theme": "zzz", "rows_per_page": 999}), encoding="utf-8")
    ok(app_settings.load() == app_settings.DEFAULTS, "wrong values in the file fall back to the standard ones")
    (TEMP / "app_settings.json").unlink()

    # --- overview and backup ---
    fresh()
    documents.add_document(1, "CV / Resume", "t", Upload("a.pdf", PDF))
    ds.add_option("education", "B.C.A.")
    (TEMP / "notices").mkdir(exist_ok=True)
    (TEMP / "notices" / "x.json").write_text("{}")
    overview = page("/settings/")
    ok("<dt>Candidates</dt><dd>34</dd>" in overview and "1 file" in overview and "<dt>Names added with +</dt><dd>1</dd>" in overview, "overview numbers: candidates, documents, added names")
    response = post("/settings/backup/")
    names = zipfile.ZipFile(io.BytesIO(b"".join(response.streaming_content))).namelist()
    ok(response.status_code == 200 and response["Content-Type"] == "application/zip" and "attachment" in response["Content-Disposition"], "backup downloads as a zip")
    ok("data/candidates.json" in names and "data/documents.json" in names and "data/options.json" in names and any(n.startswith("data/documents/000001/") for n in names), "zip holds candidates, document list, choices and the document files")
    ok(not any("notices" in n or "import_staging" in n for n in names), "temporary files are left out of the zip")
    ok([documents.human_size(n) for n in (500, 2048, 5 * 1024 * 1024, 3 * 1024 ** 3)] == ["500 bytes", "2.0 KB", "5.0 MB", "3.0 GB"], "sizes are shown in bytes, KB, MB or GB")
    import shutil as _shutil
    for item in TEMP.iterdir():
        _shutil.rmtree(item) if item.is_dir() else item.unlink()                 # a brand-new install: nothing exists yet
    ok("<dt>Candidates</dt><dd>34</dd>" in page("/settings/") and "<dt>Everything together</dt><dd>0 bytes" not in page("/settings/"), "first visit on a new install already counts the demo data")
    ok("Technical (developer mode)" in overview and "RT_DEBUG=0" in overview and "openpyxl" in overview and "Biggest document" in overview, "system facts are shown (versions, mode, limits)")
#-------------- End of the code ------------------------------


#-------------- Start Code for Section: dashboard alert strip -----------------
def check_dashboard():
    fresh()
    today = date.today()
    html = page("/")
    waiting = sum(p["interview_status"] == "Completed" and p["final_status"] == "Pending" for p in ds.get_candidates())
    ok('class="attention"' in html and f"{waiting} candidates were interviewed" in html and "range=awaiting" in html, f"alert strip: {waiting} candidates wait for a decision")
    ds.update_candidate(29, {"interview_date": today - timedelta(days=3)})            # past date, still Scheduled
    html = page("/")
    ok("1 interview is past the date" in html and "range=overdue" in html, "alert strip: an interview past its date")
    ok(get("/interviews/?range=overdue").status_code == 200 and "Needs update" in page("/interviews/?range=overdue"), "the alert link opens the matching Interviews list")
    for person in ds.get_candidates():
        if person["interview_status"] == "Completed" and person["final_status"] == "Pending":
            ds.update_candidate(person["sr_no"], {"final_status": "Selected"})
    ds.update_candidate(29, {"interview_status": "Completed", "final_status": "Selected"})
    ok('class="attention"' not in page("/"), "alert strip is hidden when nothing needs attention")
#-------------- End of the code ------------------------------


#-------------- Start Code for Section: tools (backup, restore, reset) -----------------
def check_tools():
    fresh()
    env = {**os.environ, "RT_DATA_DIR": str(TEMP)}

    def run(script, *args, answer=""):
        return subprocess.run([sys.executable, str(PROJECT / "tools" / script), *args], env=env, input=answer,
                              capture_output=True, text=True)

    ds.delete_candidate(34)                                                    # makes today's safety copy
    documents.add_document(1, "CV / Resume", "", Upload("cv.pdf", PDF))
    out = Path(tempfile.mkdtemp(prefix="rt_backup_"))
    result = run("backup_data.py", str(out))
    zips = list(out.glob("RecruitmentTracker_data_*.zip"))
    names = zipfile.ZipFile(zips[0]).namelist() if zips else []
    ok(result.returncode == 0 and len(zips) == 1 and "data/candidates.json" in names and any(n.startswith("data/documents/000001/") for n in names), "backup_data.py writes one zip with candidates and documents")
    ok(not any("notices" in n or "import_staging" in n for n in names), "backup_data.py leaves temporary files out")
    result = run("restore_backup.py", answer="1\n")
    ok("Restored" in result.stdout and len(ds.get_candidates()) == 34 and (TEMP / "candidates.json.damaged").exists(), "restore_backup.py brings back the deleted candidate and keeps the replaced file")
    ok("Cancelled" in run("restore_backup.py", answer="\n").stdout and len(ds.get_candidates()) == 34, "restore_backup.py: pressing Enter cancels")
    doc_list = TEMP / "documents.json"
    saved_docs = json.loads(doc_list.read_text(encoding="utf-8"))
    doc_list.write_text(json.dumps(saved_docs + [{"id": "ffffffffffffffff", "sr_no": 999,
                                                  "doc_type": "Other", "title": "Orphan"}]), encoding="utf-8")
    result = run("restore_backup.py", answer="1\n")
    listing = {item.get("sr_no") for item in json.loads(doc_list.read_text(encoding="utf-8"))}
    ok("document-list row(s) of missing candidates were removed" in result.stdout and 999 not in listing and 1 in listing,
       "restore_backup.py removes document-list rows of candidates that are not in the restored file")
    ok("Cancelled" in run("reset_demo_data.py", answer="no\n").stdout and (TEMP / "candidates.json").exists(), "reset_demo_data.py: anything but YES cancels")
    post("/settings/save/", {"portal_name": "Temp", "team_name": "T", "default_theme": "dark", "rows_per_page": "15"})
    result = run("reset_demo_data.py", answer="YES\n")
    ok("Done" in result.stdout and not (TEMP / "candidates.json").exists() and not (TEMP / "app_settings.json").exists() and not (TEMP / "documents").exists(), "reset_demo_data.py (YES) removes candidates, settings and documents in the RT_DATA_DIR folder")
    ok(len(ds.get_candidates()) == 34, "the portal creates fresh demo data afterwards")
#-------------- End of the code ------------------------------


#-------------- Start Code for Section: conventions (the rules you asked for) -----------------
def check_conventions():
    code_files = [f for f in PROJECT.rglob("*") if f.is_file() and f.suffix in (".py", ".css", ".js", ".html", ".bat")
                  and "__pycache__" not in f.parts and "data" not in f.relative_to(PROJECT).parts[:1] and f.read_text(encoding="utf-8").strip()]
    unequal, missing = [], []
    for f in code_files:
        text = f.read_text(encoding="utf-8")
        starts, ends = len(re.findall("Start Code for", text)), len(re.findall("End of the code", text))
        if not starts and not ends:
            missing.append(f.name)
        elif starts != ends:
            unequal.append(f"{f.name} ({starts}/{ends})")
    ok(not missing, f"every code file has start / end comment blocks ({len(code_files)} files)" + (f" - missing in: {missing}" if missing else ""))
    ok(not unequal, "every Start comment has its End comment" + (f" - unequal in: {unequal}" if unequal else ""))
    ok(all(b"\r\n" in (PROJECT / name).read_bytes() and b"\n" not in (PROJECT / name).read_bytes().replace(b"\r\n", b"") for name in ("run_server.bat", "run_server_network.bat")), "batch files use Windows line endings")
    # colours readable in every theme (WCAG AA 4.5:1)
    css = (PROJECT / "static" / "css" / "themes.css").read_text(encoding="utf-8")
    themes = {}
    for match in re.finditer(r'(?:\[data-theme="(\w+)"\]|:root,\s*\[data-theme="dark"\])\s*\{(.*?)\}', css, re.S):
        found = dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})", match.group(2)))
        if found:
            themes[match.group(1) or "dark"] = found

    def luminance(color):
        r, g, b = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
        return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)

    def contrast(a, b):
        return (max(luminance(a), luminance(b)) + 0.05) / (min(luminance(a), luminance(b)) + 0.05)

    def tint(fg, bg, part):
        return "#%02x%02x%02x" % tuple(int(int(fg[i:i + 2], 16) * part + int(bg[i:i + 2], 16) * (1 - part)) for i in (1, 3, 5))

    low = []
    for name, v in themes.items():
        for label, value in (("text", contrast(v["text"], v["panel"])), ("dim text", contrast(v["text-dim"], v["panel"])),
                             ("link colour", contrast(v["accent"], v["panel"])), ("button text", contrast(v["accent-ink"], v["accent"]))):
            if value < 4.5:
                low.append(f"{name} {label} {value:.1f}")
        for status in ("s-pending", "s-hold", "s-selected", "s-joined", "s-rejected"):
            value = min(contrast(v[status], tint(v[status], v["panel"], 0.16)), contrast(v[status], v["panel"]))
            if value < 4.5:
                low.append(f"{name} {status} chip {value:.1f}")
    ok(len(themes) == 5 and not low, "all 5 themes: text, links, buttons and status chips are readable (4.5:1)" + (f" - too low: {low}" if low else ""))
    js = "".join(f.read_text(encoding="utf-8") for f in (PROJECT / "static" / "js").glob("*.js"))
    ok(len(re.findall(r"\.requestSubmit\(\)", js)) == len(re.findall(r"if \(\w+\.requestSubmit\)", js)), "every requestSubmit() has a fallback for older browsers")
    ok("@supports not (background: color-mix" in (PROJECT / "static" / "css" / "base.css").read_text(encoding="utf-8"), "fallback colours exist for browsers without color-mix()")
    ok("max-width: 1280px" not in "".join(f.read_text(encoding="utf-8") for f in (PROJECT / "static" / "css").glob("*.css")), "no page is capped at 1280 px")
    # nothing private can reach GitHub
    ignore = (PROJECT / ".gitignore").read_text(encoding="utf-8").splitlines() if (PROJECT / ".gitignore").exists() else []
    needed = ["data/", "Backups/", "venv/", "__pycache__/", ".env", "*.zip"]
    ok(all(line in ignore for line in needed), "GitHub safety: .gitignore keeps data/, Backups/, venv/, caches, .env and zips out" + (f" - missing: {[n for n in needed if n not in ignore]}" if not all(n in ignore for n in needed) else ""))
    attributes = (PROJECT / ".gitattributes").read_text(encoding="utf-8") if (PROJECT / ".gitattributes").exists() else ""
    ok("*.bat text eol=crlf" in attributes, "GitHub safety: .gitattributes keeps Windows line endings for .bat files")
    try:
        probe = Path(tempfile.mkdtemp(prefix="rt_git_"))
        (probe / ".gitignore").write_text("\n".join(ignore), encoding="utf-8")
        subprocess.run(["git", "init", "-q"], cwd=probe, check=True, capture_output=True)
        listed = {name: subprocess.run(["git", "check-ignore", "-q", name], cwd=probe).returncode == 0
                  for name in ("data/candidates.json", "data/documents/000001/cv.pdf", "Backups/x.zip", "venv/Lib/a.py", "tracker/__pycache__/a.pyc", ".env")}
        ok(all(listed.values()), "GitHub safety (tested with Git): candidate data, documents, backups, venv and .env are ignored")
    except (OSError, subprocess.CalledProcessError):
        ok(True, "GitHub safety: Git is not installed here, only the text of .gitignore was checked")
    # documentation lists every module
    docs = (PROJECT / "README.md").read_text(encoding="utf-8") + (PROJECT / "CLAUDE.md").read_text(encoding="utf-8")
    skip = {"__init__.py", "apps.py", "wsgi.py", "asgi.py"}
    undocumented = [f.name for folder in ("tracker", "tools", "tests") for f in (PROJECT / folder).glob("*.py") if f.name not in skip and f.name not in docs]
    ok(not undocumented, "README / CLAUDE.md mention every module and tool" + (f" - missing: {undocumented}" if undocumented else ""))
    templates = [f.name for f in (PROJECT / "templates").rglob("*.html")]
    gone = [t for t in templates if t.replace(".html", "") not in docs]
    ok(not gone, "README / CLAUDE.md mention every page template" + (f" - missing: {gone}" if gone else ""))
#-------------- End of the code ------------------------------


#-------------- Start Code for Section: security headers and damaged temporary files -----------------
def check_security():
    fresh()
    response = get("/")
    ok(response["X-Content-Type-Options"] == "nosniff", "every page is sent with X-Content-Type-Options: nosniff")
    ok(response["X-Frame-Options"] == "DENY", "every page is sent with X-Frame-Options: DENY (no clickjacking)")
    ok(response["Referrer-Policy"] == "same-origin", "every page is sent with Referrer-Policy: same-origin")
    ok(len(settings.SECRET_KEY) >= 50 and "dev-only" not in settings.SECRET_KEY,
       "SECRET_KEY is long and random (RT_SECRET_KEY or a saved random key)")
    ok(settings.CSRF_COOKIE_HTTPONLY is True, "the CSRF cookie is HttpOnly")

    import logging
    logging.getLogger("tracker.checks").warning("self-check log line")
    log_file = TEMP / "logs" / "portal.log"
    ok(log_file.exists() and "self-check log line" in log_file.read_text(encoding="utf-8"),
       "warnings are written to logs/portal.log in the data folder")

    # A damaged one-time message file must not crash the page.
    notice = TEMP / "notices" / ("a" * 32 + ".json")
    notice.parent.mkdir(parents=True, exist_ok=True)
    notice.write_text("not json", encoding="utf-8")
    ok(get("/candidates/?n=" + "a" * 32).status_code == 200, "a damaged notice file does not stop the Candidates page")

    # A damaged staged-import file must show the friendly 'expired' message, not crash.
    staged = TEMP / "import_staging" / ("b" * 32 + ".json")
    staged.parent.mkdir(parents=True, exist_ok=True)
    staged.write_text("not json", encoding="utf-8")
    ok(post("/candidates/import/confirm/", {"token": "b" * 32}).status_code == 200,
       "a damaged staged import shows the friendly message instead of crashing")
#-------------- End of the code ------------------------------


#-------------- Start Code for Section: Admin Report / Log Report (offline fallback) -----------------
def check_log_report():
    """With login off / no database the report is hidden behind the normal redirect and writes nothing."""
    fresh()
    ok("Admin Report" not in page("/"), "offline fallback: no Admin Report link in the menu")
    ok(get("/admin-report/").status_code == 302 and get("/admin-report/download/?format=csv").status_code == 302,
       "offline fallback: the Admin Report addresses redirect (nothing is recorded without a database)")
    from tracker import log_report
    ok(not log_report.enabled() and log_report.search({"q": "x"})["total"] == 0
       and log_report.export_rows({})[1] == [], "offline fallback: no log rows are read or written")
    ok(log_report.label("login") == "Signed in" and log_report.category_label("security") == "Refused actions",
       "the report labels are available to templates")
#-------------- End of the code ------------------------------


#-------------- Start Code for Section: SQL database and login / roles -----------------
def run_database_script(mode, auth):
    """Run tests/db_checks.py in a separate process with a temporary SQLite database."""
    base = Path(tempfile.mkdtemp(prefix=f"rt_{mode}_"))
    env = {**os.environ, "RT_DB_ENGINE": "sqlite", "RT_DB_PATH": str(base / "checks.sqlite3"),
           "RT_DATA_DIR": str(base / "data"), "RT_AUTH": auth}
    result = subprocess.run([sys.executable, str(PROJECT / "tests" / "db_checks.py"), mode],
                            env=env, capture_output=True, text=True)
    detail = ""
    if result.returncode != 0:
        text = (result.stdout + "\n" + result.stderr).strip()
        detail = "\n" + text[-1600:]
    ok(result.returncode == 0, f"database checks ({mode}) run without failures" + detail)


def check_database():
    run_database_script("data", "0")


def check_auth():
    run_database_script("auth", "1")
#-------------- End of the code ------------------------------


#-------------- Start Code for Run all sections -----------------
SECTIONS = [("pages", check_pages), ("candidates", check_candidates), ("list", check_list), ("files", check_files),
            ("unicode", check_unicode), ("documents", check_documents), ("masters", check_masters),
            ("interviews", check_interviews), ("reports", check_reports), ("settings", check_settings), ("dashboard", check_dashboard), ("tools", check_tools),
            ("security", check_security), ("safety", check_safety), ("logreport", check_log_report), ("conventions", check_conventions),
            ("database", check_database), ("auth", check_auth)]


def main():
    started = datetime.now()
    for name, function in SECTIONS:
        if ONLY and not any(word in name for word in ONLY):
            continue
        if not QUIET:
            print(f"\n=== {name} ===")
        try:
            function()
        except Exception as problem:                      # a crash inside a section counts as a failure
            ok(False, f"section '{name}' stopped with an error: {type(problem).__name__}: {problem}")
    seconds = (datetime.now() - started).total_seconds()
    print(f"\n{RESULTS['pass'] + RESULTS['fail']} checks, {RESULTS['pass']} passed, {RESULTS['fail']} FAILED  ({seconds:.0f} s)")
    sys.exit(1 if RESULTS["fail"] else 0)


if __name__ == "__main__":
    main()
#-------------- End of the code ------------------------------
