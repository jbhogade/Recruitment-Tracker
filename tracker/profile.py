# ==========================================================================
# File : tracker/profile.py
# What : Own Profile page helpers: Full Name and optional password change.
#        Role is never edited here (that stays on the Admin Users page).
# ==========================================================================

#-------------- Start Code for Full Name -----------------
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ObjectDoesNotExist, ValidationError

from .models import UserProfile
from . import login_guard

FULL_NAME_MAX = 80


def clean_full_name(text, errors):
    """Strip and check Full Name. Adds to errors and returns the cleaned value."""
    value = (text or "").strip()
    if not value:
        errors["full_name"] = "Type the full name."
        return value
    if len(value) > FULL_NAME_MAX:
        errors["full_name"] = "Use a name of up to 80 characters."
    return value


def display_name(user):
    """Full Name if it is set, otherwise the login name."""
    if not user or not getattr(user, "is_authenticated", False):
        return ""
    try:
        name = (user.profile.full_name or "").strip()
    except Exception:
        name = ""
    return name or user.get_username()


def _profile_flags(user):
    """must_change_password and whether Full Name is missing."""
    try:
        profile = user.profile
        return bool(profile.must_change_password), not (profile.full_name or "").strip()
    except ObjectDoesNotExist:
        return False, True


def needs_profile_setup(user):
    """True when the person must finish Profile before using the portal."""
    must_change, missing_name = _profile_flags(user)
    return must_change or missing_name
#-------------- End of the code ------------------------------


#-------------- Start Code for Save own profile -----------------
def save_own_profile(user, full_name, current_password, new_password1, new_password2):
    """Save Full Name and optionally a new password. Returns (profile, errors)."""
    errors = {}
    name = clean_full_name(full_name, errors)
    must_change, _missing_name = _profile_flags(user)
    current_password = current_password or ""
    new_password1 = new_password1 or ""
    new_password2 = new_password2 or ""
    changing = must_change or bool(current_password or new_password1 or new_password2)

    if changing:
        if not user.check_password(current_password):
            errors["current_password"] = "The current password is not correct."
        elif not new_password1:
            errors["new_password1"] = "Type the new password."
        elif new_password1 != new_password2:
            errors["new_password2"] = "The two new passwords are different."
        elif new_password1 == current_password:
            errors["new_password1"] = "The new password must be different from the current one."
        else:
            try:
                validate_password(new_password1, user)
            except ValidationError as problem:
                errors["new_password1"] = problem.messages[0]

    if errors:
        return None, errors

    profile, _created = UserProfile.objects.get_or_create(user=user)
    profile.full_name = name
    if changing:
        user.set_password(new_password1)
        user.save(update_fields=["password"])
        profile.must_change_password = False
        login_guard.clear_username(user.get_username())
        from .recovery import remove_recovery_file
        remove_recovery_file()
    profile.save()
    return profile, {}
#-------------- End of the code ------------------------------
