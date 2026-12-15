# ==========================================================================
# File : tracker/users.py
# What : List / add / edit portal logins for the Admin-only Users page.
#        Stored roles stay Admin / HR / Viewer; the page shows Admin,
#        Operator (HR) and Viewer Only / Auditor.
# ==========================================================================

#-------------- Start Code for Imports and role labels -----------------
import re

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .access import role_label, role_of
from . import login_guard
from .models import UserProfile
from .profile import clean_full_name

USERNAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,150}$")
USERNAME_MAX = 150

ROLE_OPTIONS = [
    (UserProfile.ROLE_ADMIN, role_label(UserProfile.ROLE_ADMIN)),
    (UserProfile.ROLE_HR, role_label(UserProfile.ROLE_HR)),
    (UserProfile.ROLE_VIEWER, role_label(UserProfile.ROLE_VIEWER)),
]
STORED_ROLES = {value for value, _label in ROLE_OPTIONS}
#-------------- End of the code ------------------------------


#-------------- Start Code for Reading accounts -----------------
def profile_of(user):
    """The role row for a login (a missing row is created as Viewer)."""
    profile, _created = UserProfile.objects.get_or_create(user=user)
    return profile


def _last_login_text(user):
    """Day-first India date and time, or a dash when the person has never signed in."""
    if not user.last_login:
        return "-"
    return timezone.localtime(user.last_login).strftime("%d %b %Y, %H:%M")


def list_accounts(current_username=""):
    """Every login, username A-Z, with the labels the Users page shows."""
    rows = []
    for user in get_user_model().objects.order_by("username"):
        profile = profile_of(user)
        rows.append({
            "username": user.get_username(),
            "full_name": profile.full_name,
            "role": profile.role,
            "role_label": role_label(profile.role),
            "is_active": user.is_active,
            "status_label": "Active" if user.is_active else "Off",
            "last_login": _last_login_text(user),
            "is_self": user.get_username() == current_username,
        })
    return rows


def get_account(username):
    """One login by username, or None."""
    return get_user_model().objects.filter(username=username).first()
#-------------- End of the code ------------------------------


#-------------- Start Code for Last-Admin safety -----------------
def _is_active_admin(user):
    """True when this login can still sign in as Admin (role or superuser)."""
    return bool(user and user.is_active and role_of(user) == UserProfile.ROLE_ADMIN)


def _active_admin_count():
    """How many logins can still sign in as Admin."""
    User = get_user_model()
    ids = set(UserProfile.objects.filter(
        role=UserProfile.ROLE_ADMIN, user__is_active=True
    ).values_list("user_id", flat=True))
    ids.update(User.objects.filter(is_superuser=True, is_active=True).values_list("id", flat=True))
    return len(ids)


def _apply_role(user, role):
    """Store the role and keep Django's staff / superuser flags in step with Admin."""
    profile = profile_of(user)
    profile.role = role
    profile.save(update_fields=["role"])
    user.is_staff = role == UserProfile.ROLE_ADMIN
    user.is_superuser = role == UserProfile.ROLE_ADMIN
    user.save(update_fields=["is_staff", "is_superuser"])
    return profile
#-------------- End of the code ------------------------------


#-------------- Start Code for Username and password checks -----------------
def _clean_username(username, errors):
    """Check a new username. Adds to errors and returns the cleaned value."""
    value = (username or "").strip()
    if not value:
        errors["username"] = "Type a username."
        return value
    if len(value) > USERNAME_MAX or not USERNAME_RE.fullmatch(value):
        errors["username"] = "Use letters, digits, full stop, underscore or hyphen only."
        return value
    if get_user_model().objects.filter(username=value).exists():
        errors["username"] = "That username is already used."
    return value


def _clean_role(role, errors):
    """Accept only the three stored roles."""
    value = (role or "").strip()
    if value not in STORED_ROLES:
        errors["role"] = "Choose Admin, Operator (HR) or Viewer Only / Auditor."
        return value
    return value


def _clean_passwords(password1, password2, errors, required=True, user=None):
    """Check a new password pair. Blank is allowed on edit when required is False."""
    password1 = password1 or ""
    password2 = password2 or ""
    if not required and not password1 and not password2:
        return ""
    if not password1:
        errors["password1"] = "Type the password."
        return ""
    if password1 != password2:
        errors["password2"] = "The two passwords are different."
        return password1
    if user is not None and user.check_password(password1):
        errors["password1"] = "The new password must be different from the current one."
        return password1
    try:
        validate_password(password1, user)
    except ValidationError as problem:
        errors["password1"] = problem.messages[0]
    return password1
#-------------- End of the code ------------------------------


#-------------- Start Code for Create and update -----------------
def create_account(username, password1, password2, role, full_name=""):
    """Make a login. Returns (user, errors). user is None when nothing was saved."""
    errors = {}
    username = _clean_username(username, errors)
    role = _clean_role(role, errors)
    full_name = clean_full_name(full_name, errors)
    probe = get_user_model()(username=username or "new")
    password = _clean_passwords(password1, password2, errors, required=True, user=probe)
    if errors:
        return None, errors

    with transaction.atomic():
        user = get_user_model().objects.create_user(username=username, password=password)
        profile = _apply_role(user, role)
        profile.must_change_password = True
        profile.full_name = full_name
        profile.save(update_fields=["must_change_password", "full_name"])
        user.profile = profile
    return user, {}


def update_account(account, role, is_active, password1, password2, actor, full_name=""):
    """Change role, Active / Off, Full Name and optionally the password. Returns (user, errors)."""
    errors = {}
    role = _clean_role(role, errors)
    full_name = clean_full_name(full_name, errors)
    password = _clean_passwords(password1, password2, errors, required=False, user=account)
    if errors:
        return None, errors

    if actor is not None and account.pk == actor.pk and not is_active:
        errors["form"] = "You cannot switch your own account off."
        return None, errors

    would_remain_admin = bool(is_active) and role == UserProfile.ROLE_ADMIN
    if _is_active_admin(account) and _active_admin_count() <= 1 and not would_remain_admin:
        errors["form"] = "This is the last active Admin, so the role / Active flag was not changed."
        return None, errors

    with transaction.atomic():
        account.is_active = bool(is_active)
        account.save(update_fields=["is_active"])
        profile = _apply_role(account, role)
        profile.full_name = full_name
        if password:
            account.set_password(password)
            account.save(update_fields=["password"])
            profile.must_change_password = True
            login_guard.clear_username(account.get_username())
        profile.save()
    return account, {}
#-------------- End of the code ------------------------------
