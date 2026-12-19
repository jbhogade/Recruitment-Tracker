# ==========================================================================
# File : tests/db_checks.py
# What : Checks the SQL Server storage and the login / roles, using a temporary
#        SQLite database (the same Django models and code, no SQL Server needed).
#        Started by tests/run_checks.py, not by hand.
# Use  : python tests/db_checks.py data     (candidates, options, documents)
#        python tests/db_checks.py auth     (login, Admin / Operator (HR) / Viewer Only / Auditor, Users, Profile)
# ==========================================================================

#-------------- Start Code for Setup (temporary database and data folder) -----------------
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
os.environ.setdefault("RT_DB_ENGINE", "sqlite")
BASE = Path(tempfile.mkdtemp(prefix="rt_db_checks_"))
os.environ.setdefault("RT_DB_PATH", str(BASE / "checks.sqlite3"))
os.environ.setdefault("RT_DATA_DIR", str(BASE / "data"))
Mode = (sys.argv[1] if len(sys.argv) > 1 else "data").lower()

import django

django.setup()

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile as Upload
from django.core.management import call_command
from django.db import connections

settings.DATA_DIR = Path(os.environ["RT_DATA_DIR"])
settings.DATA_DIR.mkdir(parents=True, exist_ok=True)

from tracker import data_store as ds, documents, login_guard, sql_backup          # noqa: E402
from tracker.candidate_rules import clean_candidate                  # noqa: E402

RESULTS = {"pass": 0, "fail": 0}


def check(condition, message):
    RESULTS["pass" if condition else "fail"] += 1
    print(("PASS  " if condition else "FAIL  ") + message)


def raw_person(**changes):
    values = {"name": "Checked Person", "contact": "9811100001", "experience": "Fresher",
              "department": "IT", "office": "", "position": "Developer", "interview_date": "2026-12-10",
              "expected_ctc": "2.5", "interview_status": "", "final_status": "", "education": "",
              "interviewer": "", "source": "", "referred_by": "", "remark": ""}
    values.update(changes)
    return values


def person(**changes):
    clean, errors = clean_candidate(raw_person(**changes))
    return clean, errors


call_command("migrate", interactive=False, verbosity=0, run_syncdb=True)
check(connections["default"].settings_dict["ENGINE"].endswith("sqlite3"), "temporary database is SQLite")
#-------------- End of the code ------------------------------


#-------------- Start Code for Candidate storage -----------------
def check_storage():
    ds.reset()
    added = ds.seed_demo()
    people = ds.get_candidates()
    check(added == 34 and len(people) == 34 and [p["sr_no"] for p in people] == list(range(1, 35)),
          "demo data: 34 rows with Sr. No. 1-34")
    check({"Solapur", "Pune", "Mumbai HO", "Virar"} <= set(ds.option_lists()["office"]),
          "the four starting offices are offered")
    check(all(p["office"] for p in people), "demo data: every candidate carries an office")

    clean, errors = person()
    saved = ds.add_candidate(clean)
    check(not errors and saved["sr_no"] == 35 and saved["month_year"] == "Dec 2026",
          "add candidate: next Sr. No. and Month & Year")
    check(saved["interview_status"] == "Scheduled" and saved["interviewer"] == "Not assigned"
          and saved["source"] == "Not specified" and saved["office"] == "",
          "add candidate: blanks get the same defaults as the JSON store")

    key = (ds.contact_digits(clean["contact"]), clean["interview_date"])
    check(ds.existing_keys().get(key) == 35, "duplicate key (contact + date) is available to the Add form")

    before = ds.record_version(35)
    changed = ds.update_candidate(35, {"interviewer": "Ms Rao", "final_status": "Selected", "office": "Virar"})
    after = ds.record_version(35)
    check(changed["interviewer"] == "Ms Rao" and changed["final_status"] == "Selected"
          and changed["office"] == "Virar", "update candidate saves only the given fields, including Office")
    check(before != after and ds.record_version(35) == after, "record version changes when a record changes")

    ds.delete_candidate(35)
    again = ds.add_candidate(person(name="Second Person", contact="9811100002")[0])
    check(again["sr_no"] == 36, "a deleted Sr. No. is never reused")

    reminder = ds.get_candidate(36)
    check(reminder["name"] == "Second Person" and ds.get_candidate(9999) is None, "get_candidate returns one person or None")


#-------------- End of the code ------------------------------


#-------------- Start Code for Dropdown choices -----------------
def check_options():
    saved, existed, error = ds.add_option("department", "Quality")
    check(saved == "Quality" and not existed and not error and "Quality" in ds.option_lists()["department"],
          "add a dropdown choice")
    saved, existed, error = ds.add_option("department", "quality")
    check(saved == "Quality" and existed, "the same name in another spelling reuses the saved value")

    changed, error = ds.rename_option_value("department", "Quality", "Quality Assurance")
    check(not error and "Quality Assurance" in ds.option_lists()["department"]
          and "Quality" not in ds.option_lists()["department"], "rename a dropdown choice")

    moved, error = ds.merge_option_values("department", "Quality Assurance", "IT")
    check(not error and "Quality Assurance" not in ds.option_lists()["department"], "merge a dropdown choice into another")

    ds.add_option("department", "Temporary")
    check(ds.delete_option_value("department", "Temporary") == "", "delete an unused dropdown choice")
    check("cannot be changed" in ds.rename_option_value("source", ds.REFERRAL_SOURCE, "Other")[1],
          "the protected Employee Referral name cannot be renamed")
    check("cannot be changed" in ds.delete_option_value("source", ds.REFERRAL_SOURCE),
          "the protected Employee Referral name cannot be deleted")
    check(ds.add_option("fresher", "Maybe")[2] != "", "an unknown list is refused")

    saved, existed, error = ds.add_option("office", "Nagpur")
    check(saved == "Nagpur" and not existed and not error and "Nagpur" in ds.option_lists()["office"],
          "add an Office choice")
    changed, error = ds.rename_option_value("office", "Nagpur", "Nagpur City")
    check(not error and "Nagpur City" in ds.option_lists()["office"], "rename an Office choice")
    check(ds.delete_option_value("office", "Nagpur City") == "", "delete an unused Office choice")
    check(ds.option_extras("office") == [], "starting offices are not counted as names added with +")


#-------------- End of the code ------------------------------


#-------------- Start Code for Documents in the database -----------------
PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n" + b"x" * 200


def check_documents():
    from tracker.models import Document
    document = documents.add_document(1, "CV / Resume", "SQL CV", Upload("cv.pdf", PDF))
    check(Document.objects.filter(id=document["id"], candidate_id=1).count() == 1, "a document row is saved in the database")
    check(any(item["id"] == document["id"] for item in documents.list_documents(1)), "the document is listed for its candidate")
    check(documents.file_path(document).exists(), "the document file stays in data/documents/<Sr. No.>/")

    removed = documents.delete_document(1, document["id"])
    check(removed and not Document.objects.filter(id=document["id"]).exists()
          and not documents.file_path(document).exists(), "delete a document removes the row and the file")

    documents.add_document(1, "Other", "One", Upload("one.pdf", PDF))
    documents.add_document(1, "Other", "Two", Upload("two.pdf", PDF))
    check(documents.counts_by_candidate().get(1) == 2, "documents are counted per candidate")
    documents.delete_all_for_candidate(1)
    check(Document.objects.filter(candidate_id=1).count() == 0, "deleting a candidate removes all its document rows")


#-------------- End of the code ------------------------------


#-------------- Start Code for Snapshot and reset (tools) -----------------
def check_snapshot():
    # indexes on Candidate and AuditEntry
    with connections["default"].cursor() as cursor:
        constraints = connections["default"].introspection.get_constraints(cursor, "tracker_candidate")
        audit_constraints = connections["default"].introspection.get_constraints(cursor, "tracker_auditentry")
    wanted = ["tracker_cand_education_idx", "tracker_cand_department_idx", "tracker_cand_office_idx",
              "tracker_cand_position_idx", "tracker_cand_source_idx", "tracker_cand_interviewer_idx",
              "tracker_cand_referred_idx", "tracker_cand_date_idx"]
    check(all(name in constraints for name in wanted), "Candidate table has indexes on the list / filter columns")
    check("tracker_audit_created_idx" in audit_constraints, "AuditEntry table has an index on created_at")

    snapshot = ds.export_snapshot()
    count = len(snapshot["candidates"])
    check(snapshot["version"] == 2 and snapshot["next_sr_no"] > max(item["sr_no"] for item in snapshot["candidates"]),
          "export snapshot v2 has every candidate and the next Sr. No.")

    ds.reset()
    check(ds.get_candidates() == [], "reset removes every candidate")
    added = ds.import_snapshot(snapshot)
    check(added == count and len(ds.get_candidates()) == count, "import snapshot brings the candidates back")
    check(any(p.get("office") for p in ds.get_candidates()), "import snapshot keeps Office / Location")
    check(ds.add_candidate(person(name="After Restore", contact="9811100003")[0])["sr_no"] > max(
        item["sr_no"] for item in snapshot["candidates"]), "imported Snr. No. values keep the counter growing")

    # version 1 snapshot without options / documents still imports
    v1 = {"version": 1, "next_sr_no": 50,
          "candidates": [{"sr_no": 49, "name": "Old File", "education": "", "department": "IT", "position": "Dev",
                          "experience": "Fresher", "contact": "9811100004", "interview_date": "2026-12-11",
                          "interview_status": "Scheduled", "interviewer": "Not assigned", "source": "Not specified",
                          "referred_by": "", "remark": "", "final_status": "Pending", "expected_ctc": 3}]}
    ds.reset()
    check(ds.import_snapshot(v1) == 1 and ds.add_candidate(person(contact="9811100005")[0])["sr_no"] == 50,
          "version 1 snapshot still imports and keeps the next Sr. No.")

    # restore_snapshot replaces candidates, options and document rows; next number never goes back
    ds.reset()
    ds.seed_demo()
    ds.add_option("office", "Nagpur")
    ds.delete_candidate(34)
    with_file = documents.add_document(1, "CV / Resume", "Snapshot CV", Upload("cv.pdf", PDF))
    missing = documents.add_document(2, "Other", "Gone File", Upload("gone.pdf", PDF))
    documents.file_path(missing).unlink()
    snap = ds.export_snapshot()
    check(snap["next_sr_no"] == 35 and any(v["value"] == "Nagpur" for v in snap["option_values"]),
          "v2 snapshot keeps the next Sr. No. after deleting the highest row and keeps added dropdown values")
    check(len(snap["documents"]) == 2, "v2 snapshot keeps document rows")

    ds.reset()
    ds.add_option("department", "Temporary")
    result = ds.restore_snapshot(snap)
    check(result["candidates"] == 33 and len(ds.get_candidates()) == 33,
          "restore_snapshot replaces the candidates from the snapshot")
    check("Nagpur" in ds.option_lists()["office"] and "Temporary" not in ds.option_lists()["department"],
          "restore_snapshot replaces dropdown rows with the saved ones")
    check(result["documents"] == 1 and result["documents_skipped"] == 1,
          "restore_snapshot restores documents whose file exists and skips a missing file")
    check(any(item["id"] == with_file["id"] for item in documents.list_documents(1))
          and not any(item["id"] == missing["id"] for item in documents.list_documents(2)),
          "restored document rows follow file availability")
    check(ds.add_candidate(person(contact="9811100006", name="After V2")[0])["sr_no"] == 35,
          "restore_snapshot never lowers the Sr. No. counter")

    before = (len(ds.get_candidates()), len(ds.option_lists()["department"]))
    bad = dict(snap, candidates=[{"sr_no": "not a number"}])
    try:
        ds.restore_snapshot(bad)
        refused = False
    except ValueError:
        refused = True
    check(refused and (len(ds.get_candidates()), len(ds.option_lists()["department"])) == before,
          "an invalid snapshot is refused before anything is changed")


def check_tool_restore():
    """tools/restore_backup.py against the SQLite database: confirmation, YES, counts."""
    import json
    folder = settings.DATA_DIR / "backups"
    folder.mkdir(parents=True, exist_ok=True)
    ds.reset()
    ds.seed_demo()
    ds.add_option("office", "Nagpur")
    documents.add_document(1, "CV / Resume", "Tool CV", Upload("tool.pdf", PDF))
    snapshot = ds.export_snapshot()
    export = folder / "candidates_export_2026-12-18_10-00-00.json"
    export.write_text(json.dumps(snapshot, ensure_ascii=False, default=str), encoding="utf-8")
    env = {**os.environ, "RT_DB_ENGINE": "sqlite", "RT_DB_PATH": os.environ["RT_DB_PATH"],
           "RT_DATA_DIR": os.environ["RT_DATA_DIR"], "RT_AUTH": "0"}
    tool = str(PROJECT / "tools" / "restore_backup.py")

    result = subprocess.run([sys.executable, tool], input="1\nno\n", env=env, capture_output=True, text=True)
    check(result.returncode == 0 and "Type YES" in result.stdout and "Cancelled" in result.stdout
          and len(ds.get_candidates()) == 34, "restore tool: anything but YES cancels in SQL mode")

    result = subprocess.run([sys.executable, tool], input="1\nYES\n", env=env, capture_output=True, text=True)
    check(result.returncode == 0 and "Restored" in result.stdout and "34 candidates" in result.stdout
          and "Nagpur" in ds.option_lists()["office"] and len(ds.get_candidates()) == 34,
          "restore tool (SQL): YES restores candidates and dropdown values")
    check(documents.counts_by_candidate().get(1) == 1 and "1 document rows" in result.stdout,
          "restore tool (SQL): restores document rows whose file exists")


#-------------- End of the code ------------------------------


#-------------- Start Code for Login and roles -----------------
def make_user(username, role, password="CheckPass123", full_name=None):
    from django.contrib.auth import get_user_model
    from tracker.models import UserProfile
    user = get_user_model().objects.create_user(username=username, password=password)
    if full_name is None:
        full_name = username.replace("_", " ").title()
    UserProfile.objects.update_or_create(user=user, defaults={"role": role, "full_name": full_name})
    return user, password


def check_auth():
    from django.contrib.auth import get_user_model
    from django.test import Client
    from django.utils import timezone

    from datetime import timedelta

    from tracker.models import LoginAttempt, UserProfile
    User = get_user_model()
    ds.reset()
    ds.seed_demo()

    admin, password = make_user("check_admin", UserProfile.ROLE_ADMIN)
    hr, _ = make_user("check_hr", UserProfile.ROLE_HR)
    viewer, _ = make_user("check_viewer", UserProfile.ROLE_VIEWER)
    host = {"HTTP_HOST": "localhost"}

    anonymous = Client()
    response = anonymous.get("/", **host)
    check(response.status_code == 302 and "/login/" in response["Location"], "a person who is not signed in is sent to the login page")
    check(anonymous.get("/login/", **host).status_code == 200, "the login page opens")

    wrong = anonymous.post("/login/", {"username": "check_admin", "password": "wrong"}, **host)
    check(wrong.status_code == 200 and "Wrong username or password" in wrong.content.decode(), "a wrong password is refused")

    # ---- Wrong-password lockout and session length ----
    check(settings.SESSION_COOKIE_AGE == 8 * 60 * 60 and settings.SESSION_EXPIRE_AT_BROWSER_CLOSE is True,
          "a session ends after 8 hours or when the browser closes")

    victim = viewer.get_username()
    ip = "127.0.0.1"
    last = None
    for _ in range(settings.LOGIN_MAX_ATTEMPTS):
        last = anonymous.post("/login/", {"username": victim, "password": "wrong"}, **host)
    check(last.status_code == 200 and "Too many wrong attempts" in last.content.decode(),
          "after 5 wrong passwords the sign-in page asks to wait")
    check(login_guard.locked_seconds(victim, ip) > 0, "the username + IP pair is locked")

    blocked = anonymous.post("/login/", {"username": victim, "password": "CheckPass123"}, **host)
    check(blocked.status_code == 200 and "Too many wrong attempts" in blocked.content.decode(),
          "the correct password is refused while the pair is locked")

    other = Client()
    check(other.post("/login/", {"username": admin.get_username(), "password": password}, **host).status_code == 302,
          "another account can still sign in while one pair is locked")

    LoginAttempt.objects.filter(key=login_guard.key_for(victim, ip)).update(
        locked_until=timezone.now() - timedelta(seconds=1))
    after = Client()
    check(after.post("/login/", {"username": victim, "password": "CheckPass123"}, **host).status_code == 302,
          "after the lock ends the correct password works again")
    check(not LoginAttempt.objects.filter(key=login_guard.key_for(victim, ip)).exists(),
          "a successful sign-in clears the wrong-password counter")

    for _ in range(settings.LOGIN_MAX_ATTEMPTS):
        anonymous.post("/login/", {"username": victim, "password": "wrong"},
                       REMOTE_ADDR="10.0.0.9", **host)
    check(login_guard.locked_seconds(victim, "10.0.0.9") > 0, "a second PC locks the same username separately")
    login_guard.clear_username(victim)
    check(not LoginAttempt.objects.filter(key__startswith=f"{victim}|").exists(),
          "a password reset clears the wrong-password counters for the username on every PC")

    log_file = Path(os.environ["RT_DATA_DIR"]) / "logs" / "portal.log"
    check(log_file.exists() and "Wrong password" in log_file.read_text(encoding="utf-8"),
          "wrong passwords are written to the portal log")

    def sign_in(user, secret):
        client = Client()
        response = client.post("/login/", {"username": user.get_username(), "password": secret}, **host)
        return client, response

    admin_client, response = sign_in(admin, password)
    check(response.status_code == 302, "the Admin signs in")
    admin_home = admin_client.get("/", **host).content.decode()
    check("Check Admin" in admin_home and ">Admin<" in admin_home
          and "Change password" not in admin_home and "/profile/" in admin_home,
          "the top bar shows Full Name, the role, and a Profile link")

    hr_client, _ = sign_in(hr, "CheckPass123")
    viewer_client, _ = sign_in(viewer, "CheckPass123")

    check(viewer_client.get("/candidates/", **host).status_code == 200, "a Viewer can open the Candidates page")
    check(viewer_client.get("/settings/", **host).status_code == 403, "a Viewer cannot open Settings")
    check(viewer_client.post("/candidates/add/", raw_person(), **host).status_code == 403, "a Viewer cannot add a candidate")
    check("read only" in viewer_client.get("/candidates/", **host).content.decode(), "the Viewer sees the read-only note")

    check(hr_client.post("/candidates/add/", raw_person(name="From HR"), **host).status_code == 302,
          "HR can add a candidate")
    check(hr_client.get("/settings/", **host).status_code == 403, "HR cannot open Settings")
    check(hr_client.get("/candidates/35/delete/", **host).status_code == 403, "HR cannot delete a candidate")

    check(admin_client.get("/settings/", **host).status_code == 200, "the Admin can open Settings")
    check(admin_client.get("/candidates/35/delete/", **host).status_code == 200, "the Admin can open the delete page")

    # ---- SQL Server backup (Admin only; no SQL Server in this self-check) ----
    check(hr_client.post("/settings/sql-backup/", **host).status_code == 403,
          "Operator (HR) cannot create a SQL Server backup")
    check(viewer_client.post("/settings/sql-backup/", **host).status_code == 403,
          "Viewer cannot create a SQL Server backup")
    check(admin_client.get("/settings/sql-backup/", **host).status_code == 405,
          "the SQL Server backup button only accepts a form post")
    check("Not available: the portal is not using SQL Server." in admin_client.get("/settings/", **host).content.decode(),
          "the SQL backup option is hidden while the portal does not use SQL Server")
    not_sql = admin_client.post("/settings/sql-backup/", **host)
    not_sql_text = admin_client.get(not_sql["Location"], **host).content.decode()
    check(not_sql.status_code == 302 and "only available when the portal uses SQL Server" in not_sql_text,
          "an Admin gets a clear message when SQL Server is not in use")
    with patch("tracker.sql_backup.run_backup",
               return_value={"path": r"D:\X\RT-v1-SQL-DB-BACKUP\Recruitment-Tracker-V1-0-14122026-090507.bak",
                             "size": 2048, "compressed": True, "removed": [f"old{i}.bak" for i in range(2)],
                             "keep": 14}):
        made = admin_client.post("/settings/sql-backup/", **host)
    made_text = admin_client.get(made["Location"], **host).content.decode()
    check(made.status_code == 302 and "SQL Server backup saved (compressed, 2.0 KB)" in made_text
          and "Recruitment-Tracker-V1-0-14122026-090507.bak" in made_text
          and "Removed 2 old backup file(s); newest 14 kept." in made_text,
          "a successful backup reports the saved path, size and removed old files")
    with patch("tracker.sql_backup.run_backup", side_effect=sql_backup.BackupError("SQL Server could not create the backup. Check the folder.")):
        failed = admin_client.post("/settings/sql-backup/", **host)
    failed_text = admin_client.get(failed["Location"], **host).content.decode()
    check(failed.status_code == 302 and "SQL Server could not create the backup" in failed_text,
          "a failed backup shows the problem instead of a crash")

    # ---- Bulk actions (status: Admin + HR; delete: Admin only) ----
    bulk_form = {"action": "final_status", "final_status": "On Hold", "sel": ["1", "2"]}
    check(viewer_client.post("/candidates/bulk/", bulk_form, **host).status_code == 403,
          "a Viewer cannot use bulk actions")
    check(hr_client.post("/candidates/bulk/", bulk_form, **host).status_code == 302
          and ds.get_candidate(1)["final_status"] == "On Hold"
          and ds.get_candidate(2)["final_status"] == "On Hold",
          "Operator (HR) can change the status of ticked candidates")
    delete_form = {"action": "delete", "sel": ["1", "2"], "confirmed": "1"}
    check(hr_client.post("/candidates/bulk/", delete_form, **host).status_code == 403
          and ds.get_candidate(1) is not None,
          "Operator (HR) cannot bulk delete candidates")
    check(viewer_client.post("/candidates/bulk/", delete_form, **host).status_code == 403,
          "Viewer cannot bulk delete candidates")
    check(admin_client.post("/candidates/bulk/", delete_form, **host).status_code == 302
          and ds.get_candidate(1) is None and ds.get_candidate(2) is None,
          "Admin can bulk delete ticked candidates")
    check("Set interview status" in (hr_client.get("/candidates/", **host).content.decode())
          and "Delete selected" not in (hr_client.get("/candidates/", **host).content.decode())
          and "Delete selected" in (admin_client.get("/candidates/", **host).content.decode()),
          "bulk delete is shown to the Admin only")
    check("data-bulk-form" not in (viewer_client.get("/candidates/", **host).content.decode()),
          "a Viewer gets no bulk action form on the Candidates list")

    check("Operator (HR)" in hr_client.get("/", **host).content.decode(), "HR is shown as Operator (HR)")
    check("Viewer Only / Auditor" in viewer_client.get("/", **host).content.decode(), "Viewer is shown as Viewer Only / Auditor")

    # ---- Own Profile (every role) ----
    for person_client, label in ((admin_client, "Admin"), (hr_client, "Operator"), (viewer_client, "Viewer")):
        profile_html = person_client.get("/profile/", **host).content.decode()
        check(person_client.get("/profile/", **host).status_code == 200
              and 'name="role"' not in profile_html and "Current password" in profile_html,
              f"{label} can open Profile with no role control")
    check(admin_client.get("/password-change/", **host).status_code == 302
          and "/profile/" in admin_client.get("/password-change/", **host)["Location"],
          "the old change-password address sends a signed-in person to Profile")
    saved_name = admin_client.post("/profile/", {"full_name": "Priya Sharma"}, **host)
    admin.profile.refresh_from_db()
    check(saved_name.status_code == 302 and admin.profile.full_name == "Priya Sharma",
          "saving Full Name on Profile works")
    blank_name = admin_client.post("/profile/", {"full_name": "  "}, **host)
    admin.profile.refresh_from_db()
    check(blank_name.status_code == 200 and "Type the full name" in blank_name.content.decode()
          and admin.profile.full_name == "Priya Sharma", "a blank Full Name on Profile is refused")
    unnamed, unnamed_pw = make_user("no_name_yet", UserProfile.ROLE_HR, full_name="")
    unnamed_client, _ = sign_in(unnamed, unnamed_pw)
    check(unnamed_client.get("/", **host).status_code == 302
          and "/profile/" in unnamed_client.get("/", **host)["Location"],
          "a login with blank Full Name is sent to Profile")
    check(unnamed_client.get("/candidates/", **host).status_code == 302
          and "/profile/" in unnamed_client.get("/candidates/", **host)["Location"],
          "other pages stay closed until Full Name is saved")
    named = unnamed_client.post("/profile/", {"full_name": "Late Name"}, **host)
    unnamed.profile.refresh_from_db()
    check(named.status_code == 302 and unnamed.profile.full_name == "Late Name"
          and unnamed_client.get("/", **host).status_code == 200,
          "saving Full Name opens the portal when no password change is required")

    # ---- Users page (Admin only) ----
    check(anonymous.get("/users/", **host).status_code == 302 and "/login/" in anonymous.get("/users/", **host)["Location"],
          "a person who is not signed in is sent to login for Users")
    check(hr_client.get("/users/", **host).status_code == 403, "Operator (HR) cannot open Users")
    check(viewer_client.get("/users/", **host).status_code == 403, "Viewer cannot open Users")
    check(hr_client.post("/users/", {"username": "blocked", "password1": "CheckPass123",
                                     "password2": "CheckPass123", "role": "HR"}, **host).status_code == 403,
          "Operator cannot create a login")
    users_html = admin_client.get("/users/", **host).content.decode()
    check(admin_client.get("/users/", **host).status_code == 200
          and "Operator (HR)" in users_html and "Viewer Only / Auditor" in users_html,
          "the Admin can open Users and sees the role labels")
    check("/users/" in admin_client.get("/", **host).content.decode()
          and "/users/" not in hr_client.get("/", **host).content.decode()
          and "/users/" not in viewer_client.get("/", **host).content.decode(),
          "Users is in the Admin menu only")

    nameless = admin_client.post("/users/", {"username": "no_full_name", "password1": "TempPass123",
                                            "password2": "TempPass123", "role": "HR"}, **host)
    check(nameless.status_code == 200 and "Type the full name" in nameless.content.decode()
          and User.objects.filter(username="no_full_name").count() == 0,
          "Admin Users add without Full Name is refused")

    created = admin_client.post("/users/", {"username": "new_operator", "password1": "TempPass123",
                                            "password2": "TempPass123", "role": "HR",
                                            "full_name": "New Operator"}, **host)
    new_op = User.objects.filter(username="new_operator").first()
    check(created.status_code == 302 and new_op is not None
          and new_op.profile.role == UserProfile.ROLE_HR and new_op.profile.must_change_password
          and new_op.profile.full_name == "New Operator",
          "Admin can create Operator (HR) with Full Name and they must change password")
    created_viewer = admin_client.post("/users/", {"username": "new_auditor", "password1": "TempPass123",
                                                   "password2": "TempPass123", "role": "Viewer",
                                                   "full_name": "New Auditor"}, **host)
    new_viewer = User.objects.filter(username="new_auditor").first()
    check(created_viewer.status_code == 302 and new_viewer is not None
          and new_viewer.profile.role == UserProfile.ROLE_VIEWER,
          "Admin can create Viewer Only / Auditor")

    op_client, op_login = sign_in(new_op, "TempPass123")
    check(op_login.status_code == 302, "the new Operator signs in with the temporary password")
    check(op_client.get("/", **host).status_code == 302
          and "/profile/" in op_client.get("/", **host)["Location"],
          "the new Operator is sent to Profile at first sign-in")

    refused = admin_client.post("/users/", {"username": "bad name", "password1": "TempPass123",
                                            "password2": "TempPass123", "role": "HR"}, **host)
    check(refused.status_code == 200 and "already used" not in refused.content.decode()
          and User.objects.filter(username="bad name").count() == 0, "an invalid username is refused")

    self_off = admin_client.post(f"/users/{admin.get_username()}/edit/",
                                 {"role": "Admin", "is_active": "0", "full_name": "Check Admin"}, **host)
    admin.refresh_from_db()
    check(self_off.status_code == 200 and "cannot switch your own account off" in self_off.content.decode()
          and admin.is_active, "an Admin cannot switch themselves Off")
    demote = admin_client.post(f"/users/{admin.get_username()}/edit/",
                               {"role": "HR", "is_active": "1", "full_name": "Check Admin"}, **host)
    admin.profile.refresh_from_db()
    check(demote.status_code == 200 and "last active Admin" in demote.content.decode()
          and admin.profile.role == UserProfile.ROLE_ADMIN,
          "the last active Admin cannot be demoted")
    check(admin_client.get("/users/missing_user/edit/", **host).status_code == 404,
          "unknown username on Edit is 404")

    # ---- Activity trail (who changed what) ----
    from django.db import DatabaseError
    from tracker import app_settings, audit
    from tracker.models import AuditEntry
    check(audit.enabled() and AuditEntry.objects.filter(action="candidate_add", sr_no=35,
                                                        actor_name="check_hr").exists(),
          "adding a candidate writes an activity row with the signed-in username")
    target_person = ds.get_candidate(35)
    hr_client.post("/candidates/35/edit/", raw_person(name=target_person["name"], contact=target_person["contact"],
                                                     interview_date=target_person["interview_date"].isoformat(),
                                                     office="Pune", version=ds.record_version(35)), **host)
    office_row = AuditEntry.objects.filter(action="candidate_edit", sr_no=35).first()
    check(office_row is not None and "Office / Location" in office_row.summary and "Pune" in office_row.summary,
          "editing Office is recorded with its old and new value")
    hr_client.post("/candidates/35/status/", {"field": "interview_status", "value": "Completed",
                                             "next": "/candidates/"}, **host)
    status_row = AuditEntry.objects.filter(action="candidate_status", sr_no=35).first()
    check(status_row is not None and "Completed" in status_row.summary and status_row.changes,
          "a quick status change is recorded with the new value")
    hr_client.post("/departments/education/add/", {"name": "B.Sc Audit"}, **host)
    check(AuditEntry.objects.filter(action="master_add", target="B.Sc Audit").exists(),
          "adding a master list value is recorded")
    check(AuditEntry.objects.filter(action="user_add", target="new_operator").exists(),
          "creating a login is recorded")
    before_settings = app_settings.load()
    admin_client.post("/settings/save/", {"portal_name": "Audit Portal", "team_name": before_settings["team_name"],
                                          "default_theme": before_settings["default_theme"],
                                          "rows_per_page": before_settings["rows_per_page"]}, **host)
    settings_row = AuditEntry.objects.filter(action="settings_save").first()
    check(settings_row is not None and "Audit Portal" in settings_row.summary,
          "saving Settings records the old and the new portal name")
    saved = admin_client.post("/settings/save/", {"portal_name": before_settings["portal_name"],
                                                  "team_name": before_settings["team_name"],
                                                  "default_theme": before_settings["default_theme"],
                                                  "rows_per_page": before_settings["rows_per_page"]}, **host)
    check(saved.status_code == 302, "the original Settings values are restored after the check")

    check(anonymous.get("/activity/", **host).status_code == 302
          and "/login/" in anonymous.get("/activity/", **host)["Location"],
          "a person who is not signed in is sent to login for Activity")
    check(hr_client.get("/activity/", **host).status_code == 403, "Operator (HR) cannot open Activity")
    check(viewer_client.get("/activity/", **host).status_code == 403, "Viewer cannot open Activity")
    activity_html = admin_client.get("/activity/", **host).content.decode()
    check(admin_client.get("/activity/", **host).status_code == 200 and "Candidate added" in activity_html
          and "check_hr" in activity_html, "the Admin sees the recorded changes and who made them")
    filtered_html = admin_client.get("/activity/?q=From HR", **host).content.decode()
    check("From HR" in filtered_html and "Audit Portal" not in filtered_html,
          "searching Activity narrows the list")
    action_html = admin_client.get("/activity/?action=candidate_status", **host).content.decode()
    action_body = action_html.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    check("Status changed" in action_body and "Candidate added" not in action_body,
          "the change-type filter shows only that kind of change")
    detail_html = admin_client.get("/candidates/35/", **host).content.decode()
    check("Change history" in detail_html and "Status changed" in detail_html,
          "the candidate page shows its own change history")

    # ---- Virus scan refusals in SQL mode: activity row + portal log ----
    from django.test import override_settings
    script = str(Path(__file__).resolve().parent / "fake_av.sh")
    with override_settings(AV_SCAN_CMD=f"{script} --scan", AV_SCAN_TIMEOUT=5):
        refused = hr_client.post("/candidates/35/documents/upload/",
                                 {"doc_type_0": "CV / Resume", "doc_file_0": Upload("infected.pdf", PDF)}, **host)
        refused_text = refused.content.decode() if refused.status_code == 200 else ""
        if not refused_text:
            refused_text = hr_client.get(refused["Location"].split("#")[0], **host).content.decode()
        check(AuditEntry.objects.filter(action="document_infected", sr_no=35,
                                        actor_name="check_hr").exists()
              and "antivirus scanner found a threat" in refused_text
              and not documents.list_documents(35),
              "an infected upload is refused, not stored and recorded in Activity")
        hr_client.post("/candidates/35/documents/upload/",
                       {"doc_type_0": "CV / Resume", "doc_file_0": Upload("error.pdf", PDF)}, **host)
        check(AuditEntry.objects.filter(action="document_scan_error", sr_no=35).exists()
              and not documents.list_documents(35),
              "a scanner error is recorded in Activity as a refused upload")
        log_text = (settings.DATA_DIR / "logs" / "portal.log").read_text(encoding="utf-8")
        check("Virus scan refused an uploaded document for Sr. No. 35" in log_text,
              "the refusal is written to the portal log")

    with patch("tracker.audit.AuditEntry.objects.create", side_effect=DatabaseError("activity table down")):
        survived = hr_client.post("/candidates/add/", raw_person(name="Audit Failure", contact="9811100099",
                                                                 interview_date="2026-12-11"), **host)
    check(survived.status_code == 302 and any(c["name"] == "Audit Failure" for c in ds.get_candidates()),
          "a failing activity table never blocks saving a candidate")

    check(viewer_client.post("/logout/", **host).status_code == 302, "Sign out works")
    check(viewer_client.get("/candidates/", **host).status_code == 302, "after signing out the pages are closed again")
    probe, _ = sign_in(admin, password)
    check(probe.get("/logout/", **host).status_code == 405, "Sign out is only accepted as a form post")

    # ---- Admin recovery: no active Admin left -> one is recreated with a temporary password ----
    from io import StringIO
    from tracker.recovery import RECOVERY_FILENAME, ensure_admin_account
    UserProfile.objects.filter(role=UserProfile.ROLE_ADMIN).update(role=UserProfile.ROLE_VIEWER)
    User.objects.filter(is_superuser=True).update(is_superuser=False, is_staff=False)
    os.environ["RT_ADMIN_USER"] = "recovery_check"

    result = ensure_admin_account()
    recovered = User.objects.get(username="recovery_check")
    recovery_file = settings.DATA_DIR / RECOVERY_FILENAME
    check(result is not None and result["created"] and bool(result["password"]),
          "recovery helper creates one Admin with a random temporary password")
    check(recovered.profile.role == UserProfile.ROLE_ADMIN and recovered.profile.must_change_password,
          "the recovered account is Admin and must choose a new password")
    check(recovery_file.exists(), "the temporary password is written to admin_recovery.txt")
    check(ensure_admin_account() is None, "recovery does nothing while an active Admin exists")

    recovered.delete()
    check(not User.objects.filter(is_superuser=True, is_active=True).exists(),
          "no active Admin is left after the test deletes the row")

    anonymous = Client()
    response = anonymous.get("/login/", **host)
    check(response.status_code == 200 and "was recreated" in response.content.decode(),
          "opening the sign-in page recreates the missing Admin")
    recovered = User.objects.get(username="recovery_check")
    text = recovery_file.read_text(encoding="utf-8")
    temp = [line.split(":", 1)[1].strip() for line in text.splitlines()
            if line.startswith("Temporary password:")][0]
    check(recovered.profile.role == UserProfile.ROLE_ADMIN and bool(temp),
          "the recreated Admin and its temporary password are saved")

    client = Client()
    response = client.post("/login/", {"username": "recovery_check", "password": temp}, **host)
    check(response.status_code == 302, "the recreated Admin signs in with the temporary password")
    response = client.get("/", **host)
    check(response.status_code == 302 and "/profile/" in response["Location"],
          "the first sign-in is sent to Profile")
    response = client.get("/candidates/", **host)
    check(response.status_code == 302 and "/profile/" in response["Location"],
          "other pages stay closed until Profile is finished")
    response = client.get("/password-change/", **host)
    check(response.status_code == 302 and "/profile/" in response["Location"],
          "the old change-password address redirects to Profile")
    response = client.get("/profile/", **host)
    check(response.status_code == 200 and "Current password" in response.content.decode(),
          "the Profile page opens for the recovered Admin")
    name_only = client.post("/profile/", {"full_name": "Recovery Admin"}, **host)
    recovered.profile.refresh_from_db()
    check(name_only.status_code == 200 and recovered.profile.must_change_password,
          "Full Name alone does not clear a forced password change")
    response = client.post("/profile/", {"full_name": "Recovery Admin",
                                         "current_password": temp,
                                         "new_password1": "NewStrongPass123",
                                         "new_password2": "NewStrongPass123"}, **host)
    recovered.refresh_from_db()
    recovered.profile.refresh_from_db()
    check(response.status_code == 302, "a new password and Full Name are accepted")
    check(not recovery_file.exists() and not recovered.profile.must_change_password
          and recovered.profile.full_name == "Recovery Admin",
          "the temporary file is deleted and the forced change is cleared")
    check(client.get("/", **host).status_code == 200, "the portal opens after Profile is saved")

    output = StringIO()
    call_command("ensure_admin", "--username", "recovery_check", stdout=output)
    check("already exists" in output.getvalue(), "ensure_admin changes nothing while an Admin exists")
    call_command("ensure_admin", "--username", "recovery_check", "--force",
                 "--password", "AnotherStrong123", stdout=StringIO())
    recovered.refresh_from_db()
    check(recovered.check_password("AnotherStrong123") and recovered.profile.must_change_password,
          "ensure_admin --force resets the password and forces a change")

    # ---- Admin Report / Log Report (Admin only, permanent, download only) ----
    #-------------- Start Code for Admin Report checks -----------------
    import io

    from tracker import log_report
    from tracker.models import PortalLog
    # The recovery block above demoted every other Admin and reset recovery_check, so bring
    # the first Admin back (ordinary Admin account, no forced password change) for this section.
    UserProfile.objects.filter(user=admin).update(role=UserProfile.ROLE_ADMIN, must_change_password=False)
    admin.refresh_from_db()
    admin_client, admin_login = sign_in(admin, password)
    check(admin_login.status_code == 302, "the Admin signs in for the Admin Report checks")

    check(log_report.enabled() and PortalLog.objects.exists(),
          "the Admin Report table records activity when a database is used")
    login_row = PortalLog.objects.filter(action="login", actor_name="check_admin").first()
    check(login_row is not None and login_row.actor_role == UserProfile.ROLE_ADMIN
          and login_row.ip == ip and login_row.actor_id == admin.pk,
          "a successful sign-in is recorded with username, role and IP address")
    check(PortalLog.objects.filter(action="login_failed", target=victim).exists()
          and PortalLog.objects.filter(action="login_locked", target=victim).exists(),
          "wrong passwords and a locked sign-in are recorded")
    check(PortalLog.objects.filter(action="admin_recovery", category="sign_in",
                                   target="recovery_check").exists(),
          "creating or resetting an Admin by recovery is recorded")
    check(PortalLog.objects.filter(action="candidate_add", sr_no=35, actor_name="check_hr").exists(),
          "changes recorded in Activity are mirrored into the Admin Report")
    check(PortalLog.objects.filter(action="document_infected", sr_no=35).exists(),
          "a refused infected document is in the Admin Report")

    # Fresh clients for the two roles (viewer_client was signed out by the earlier check).
    fresh_hr, _ = sign_in(hr, "CheckPass123")
    fresh_viewer, _ = sign_in(viewer, "CheckPass123")
    check(anonymous.get("/admin-report/", **host).status_code == 302
          and "/login/" in anonymous.get("/admin-report/", **host)["Location"],
          "a person who is not signed in is sent to login for the Admin Report")
    check(fresh_hr.get("/admin-report/", **host).status_code == 403
          and fresh_viewer.get("/admin-report/", **host).status_code == 403,
          "Operator (HR) and Viewer cannot open the Admin Report")
    check(fresh_hr.get("/admin-report/download/?format=csv", **host).status_code == 403
          and fresh_viewer.get("/admin-report/download/?format=csv", **host).status_code == 403,
          "Operator (HR) and Viewer cannot download the Admin Report")
    check(PortalLog.objects.filter(action="access_denied", actor_name="check_hr").exists(),
          "a refused action is recorded in the Admin Report")

    page_html = admin_client.get("/admin-report/", **host).content.decode()
    page_body = page_html.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    check(admin_client.get("/admin-report/", **host).status_code == 200
          and "Admin Report / Log Report" in page_html and "Signed in" in page_body
          and "check_admin" in page_body and ip in page_body,
          "the Admin sees the recorded activity with user, action and IP address")
    check("Delete" not in page_html and "Clear report" not in page_html
          and "Purge" not in page_html,
          "the Admin Report page has no button to delete or clear records")
    check(page_html.count("Download report") == 1 and "CSV (.csv)" in page_html
          and "Excel (.xlsx)" in page_html and "Excel 97-2003 (.xls)" in page_html,
          "the Admin Report offers a download menu")
    for route in ("/admin-report/delete/", "/admin-report/clear/", "/admin-report/purge/"):
        check(admin_client.post(route, **host).status_code == 404,
              f"there is no delete or clear address ({route})")

    filtered_html = admin_client.get("/admin-report/?q=temporary+password", **host).content.decode()
    filtered_body = filtered_html.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    check("admin_recovery" not in filtered_body and "temporary password" in filtered_body
          and "Signed in" not in filtered_body,
          "searching the Admin Report narrows the rows to the matching summaries")
    category_html = admin_client.get("/admin-report/?category=sign_in", **host).content.decode()
    category_body = category_html.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    check("Signed in" in category_body and "Candidate added" not in category_body,
          "the category filter shows only that kind of activity")
    action_html = admin_client.get("/admin-report/?action=login_failed", **host).content.decode()
    action_body = action_html.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    check("Wrong password" in action_body and "Signed in" not in action_body,
          "the activity filter shows only that action")
    today = timezone.localdate().isoformat()
    date_html = admin_client.get(f"/admin-report/?date_from={today}&date_to={today}", **host).content.decode()
    check("Signed in" in date_html.split("<tbody>", 1)[1].split("</tbody>", 1)[0],
          "the date range includes today's rows")
    old_html = admin_client.get("/admin-report/?date_from=2020-01-01&date_to=2020-01-02", **host).content.decode()
    old_body = old_html.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    check("No activity matches" in old_body and "Signed in" not in old_body,
          "the date range leaves out rows outside it")
    check("Wrong password" in admin_client.get("/admin-report/?date_from=bad&date_to=also", **host).content.decode(),
          "a wrong date is ignored instead of failing")

    for kind in ("csv", "xlsx", "xls"):
        response = admin_client.get(f"/admin-report/download/?format={kind}", **host)
        check(response.status_code == 200 and "attachment" in response["Content-Disposition"]
              and "Log_Report" in response["Content-Disposition"],
              f"the Admin Report downloads as {kind.upper()}")
    csv_text = admin_client.get("/admin-report/download/?format=csv", **host).content.decode("utf-8-sig")
    import csv as _csv
    csv_rows = list(_csv.reader(io.StringIO(csv_text)))
    check(csv_rows[0] == log_report.EXPORT_HEADINGS, "the downloaded CSV has the report headings")
    check(len(csv_rows) > 2 and any(row[1] == "check_admin" and row[3] == ip for row in csv_rows[1:]),
          "the downloaded CSV has the recorded rows with username and IP address")
    from openpyxl import load_workbook
    workbook = load_workbook(io.BytesIO(admin_client.get("/admin-report/download/?format=xlsx", **host).content))
    sheet_rows = list(workbook.active.iter_rows(values_only=True))
    check(tuple(sheet_rows[0]) == tuple(log_report.EXPORT_HEADINGS) and len(sheet_rows) > 2,
          "the downloaded XLSX has the report headings and rows")
    check(PortalLog.objects.filter(action="log_report_download").exists(),
          "downloading the Admin Report is itself recorded")
    check(PortalLog.objects.filter(action="log_report_download").first().action_label == "Admin Report downloaded",
          "the download action has its own label")
    check(admin_client.get("/admin-report/download/?format=pdf", **host).status_code == 404,
          "an unknown download type is refused")
    filtered_csv = admin_client.get("/admin-report/download/?format=csv&q=temporary+password", **host)
    filtered_text = filtered_csv.content.decode("utf-8-sig")
    check(filtered_csv.status_code == 200 and "Signed in" not in filtered_text
          and "temporary password" in filtered_text,
          "the download uses the same search / filters as the page")

    saved_row = PortalLog.objects.first()
    saved_row.summary = "changed"
    changed_refused = False
    try:
        saved_row.save()
    except RuntimeError:
        changed_refused = True
    check(changed_refused, "an existing Admin Report row cannot be changed")
    deleted_refused = False
    try:
        saved_row.delete()
    except RuntimeError:
        deleted_refused = True
    check(deleted_refused and PortalLog.objects.filter(pk=saved_row.pk).exists(),
          "an Admin Report row cannot be deleted")

    saved_hr, _ = sign_in(hr, "CheckPass123")
    with patch("tracker.log_report.PortalLog.objects.create", side_effect=DatabaseError("report table down")):
        survived = saved_hr.post("/profile/", {"full_name": "Check HR"}, **host)
    hr.profile.refresh_from_db()
    check(survived.status_code == 302 and hr.profile.full_name == "Check HR",
          "a failing Admin Report table never blocks a save")
    after_save, _ = sign_in(hr, "CheckPass123")
    after_save.post("/profile/", {"full_name": "Check HR"}, **host)
    check(PortalLog.objects.filter(action="profile_save", actor_name="check_hr").exists(),
          "saving Profile is recorded in the Admin Report")

    # ---- A deleted candidate's Sr. No. is plain text in Activity / Admin Report (never a dead link) ----
    added_person = [p for p in ds.get_candidates() if p["name"] == "From HR"][0]
    gone_sr = added_person["sr_no"]
    search = "From+HR"
    before_delete = admin_client.get(f"/activity/?q={search}", **host).content.decode()
    check(f'href="/candidates/{gone_sr}/"' in before_delete,
          "Activity links an existing candidate's Sr. No. to its details page")
    report_before = admin_client.get(f"/admin-report/?q={search}", **host).content.decode()
    check(f'href="/candidates/{gone_sr}/"' in report_before,
          "Admin Report links an existing candidate's Sr. No. to its details page")
    gone = admin_client.post("/candidates/bulk/",
                             {"action": "delete", "sel": [str(gone_sr)], "confirmed": "1",
                              "next": "/candidates/"}, **host)
    check(gone.status_code == 302 and ds.get_candidate(gone_sr) is None,
          "the test candidate is deleted for the dead-link check")
    check(admin_client.get(f"/candidates/{gone_sr}/", **host).status_code == 404,
          "the deleted candidate's details address is 404")
    activity_after = admin_client.get(f"/activity/?q={search}", **host).content.decode()
    flat_activity = "".join(activity_after.split())
    check(f'href="/candidates/{gone_sr}/"' not in activity_after and f">{gone_sr}<" in flat_activity,
          "Activity shows a deleted candidate's Sr. No. as plain text (no dead link)")
    report_after = admin_client.get(f"/admin-report/?q={search}", **host).content.decode()
    flat_report = "".join(report_after.split())
    check(f'href="/candidates/{gone_sr}/"' not in report_after and f">{gone_sr}<" in flat_report,
          "Admin Report shows a deleted candidate's Sr. No. as plain text (no dead link)")
    #-------------- End of the code ------------------------------


#-------------- End of the code ------------------------------


#-------------- Start Code for Run the chosen checks -----------------
if Mode == "auth":
    check_auth()
else:
    check_storage()
    check_options()
    check_documents()
    check_snapshot()
    check_tool_restore()

print(f"\nSUMMARY {RESULTS['pass'] + RESULTS['fail']} checks, {RESULTS['pass']} passed, {RESULTS['fail']} FAILED")
sys.exit(1 if RESULTS["fail"] else 0)
#-------------- End of the code ------------------------------
