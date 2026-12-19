# ==========================================================================
# File : tracker/recovery.py
# What : Brings back ONE Admin login when every active Admin was deleted from
#        the database. Nothing is hidden and no fixed password is stored in the
#        code: a random temporary password is written to
#            <data folder>/admin_recovery.txt   (mode 600 where supported)
#        and the person must choose a new password after signing in.
#        The same helper is used by:
#          - the sign-in page (automatic recovery, see tracker/auth_views.py)
#          - python manage.py ensure_admin (manual recovery)
# ==========================================================================

#-------------- Start Code for Imports and names -----------------
import os
import secrets
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction

from .models import UserProfile
from . import login_guard, log_report

RECOVERY_FILENAME = "admin_recovery.txt"
#-------------- End of the code ------------------------------


#-------------- Start Code for Helpers -----------------
def _admin_username():
    """The account name used for recovery (RT_ADMIN_USER, else admin)."""
    return (os.environ.get("RT_ADMIN_USER") or "admin").strip() or "admin"


def _active_admin_exists():
    """True when at least one active Admin can still sign in."""
    User = get_user_model()
    return (UserProfile.objects.filter(role=UserProfile.ROLE_ADMIN, user__is_active=True).exists()
            or User.objects.filter(is_superuser=True, is_active=True).exists())


def _recovery_path():
    return Path(settings.DATA_DIR) / RECOVERY_FILENAME


def _label(path):
    """Show a short path in the browser, not the full disk path."""
    try:
        return str(path.relative_to(settings.BASE_DIR))
    except (ValueError, OSError):
        return str(path)


def _write_password_file(username, password):
    """Write the temporary password with owner-only permissions where supported."""
    folder = Path(settings.DATA_DIR)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / RECOVERY_FILENAME
    text = (
        "Recruitment Tracker - temporary Admin login\n"
        f"Created: {datetime.now():%d %b %Y, %H:%M}\n"
        f"Username: {username}\n"
        f"Temporary password: {password}\n\n"
        "Sign in at /login/ with these details. The portal will ask you to choose\n"
        "a new password. This file is deleted automatically after that.\n"
    )
    handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(handle, "w", encoding="utf-8") as stream:
        stream.write(text)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass                                       # Windows may ignore the mode
    return path


def remove_recovery_file():
    """Remove the temporary password file (after the password was changed)."""
    try:
        _recovery_path().unlink(missing_ok=True)
    except OSError:
        pass                                       # a read-only folder must not stop the page
#-------------- End of the code ------------------------------


#-------------- Start Code for Recreating one Admin -----------------
def ensure_admin_account(username=None, password=None, force=False):
    """Create (or reset) one Admin when no active Admin is left.

    Returns None when an active Admin already exists and force is False.
    Returns a dict with username, created, password (only when it was generated),
    password_file and password_file_label otherwise.
    The caller (the sign-in page) catches database errors.
    """
    if not getattr(settings, "AUTH_ENABLED", False):
        return None

    username = (username or _admin_username()).strip() or _admin_username()
    if not force and _active_admin_exists():
        return None

    generated = not password
    if generated:
        password = secrets.token_urlsafe(12)

    with transaction.atomic():
        User = get_user_model()
        user = User.objects.select_for_update().filter(username=username).first()
        created = user is None
        if created:
            user = User(username=username)
        user.set_password(password)
        user.is_staff = True
        user.is_superuser = True
        user.is_active = True
        user.save()
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.role = UserProfile.ROLE_ADMIN
        profile.must_change_password = True
        profile.save()
        login_guard.clear_username(user.get_username())

    result = {
        "username": username,
        "created": created,
        "password": password if generated else "",
        "password_file": "",
        "password_file_label": "",
        "password_file_error": "",
    }
    if generated:
        try:
            path = _write_password_file(username, password)
            result["password_file"] = str(path)
            result["password_file_label"] = _label(path)
        except OSError as problem:
            result["password_file_error"] = str(problem)
    else:
        remove_recovery_file()                     # a password was supplied: no temporary file needed
    log_report.record(None, "admin_recovery",
                      f"{'Recreated' if created else 'Reset'} Admin login {username} with a temporary password",
                      target=username, category="sign_in")
    return result
#-------------- End of the code ------------------------------
