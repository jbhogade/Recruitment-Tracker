# ==========================================================================
# File : tracker/access.py
# What : Who may do what. Three roles are stored in tracker.models.UserProfile:
#          Admin  - everything, including Settings, backup, Users and delete
#          HR     - add / edit / import / status / documents / master lists
#                   (shown as Operator (HR) in the UI)
#          Viewer - read only (every page can be opened, nothing can be changed)
#                   (shown as Viewer Only / Auditor in the UI)
#        When login is disabled (offline JSON self-check) everything is allowed.
# ==========================================================================

#-------------- Start Code for Role helpers -----------------
from functools import wraps

from django.conf import settings
from django.core.exceptions import PermissionDenied


def _profile_role(user):
    """The saved role of a user, without failing for a user that has no profile yet."""
    from .models import UserProfile
    try:
        return user.profile.role
    except Exception:                                  # no profile row yet / deleted user
        return UserProfile.ROLE_VIEWER


ROLE_LABELS = {
    "Admin": "Admin",
    "HR": "Operator (HR)",
    "Viewer": "Viewer Only / Auditor",
}


def role_label(role):
    """The name shown in the UI for a stored role (Admin / HR / Viewer)."""
    return ROLE_LABELS.get(role or "", role or "")


def role_of(user):
    """'Admin' / 'HR' / 'Viewer', or '' when nobody is signed in."""
    if not user or not getattr(user, "is_authenticated", False):
        return ""
    from .models import UserProfile
    if getattr(user, "is_superuser", False):
        return UserProfile.ROLE_ADMIN
    return _profile_role(user)


def can_edit(user):
    """True when the person may change candidate / master data."""
    from .models import UserProfile
    return role_of(user) in (UserProfile.ROLE_ADMIN, UserProfile.ROLE_HR)


def is_admin(user):
    """True when the person may change Settings, Users, restore backups or delete records."""
    from .models import UserProfile
    return role_of(user) == UserProfile.ROLE_ADMIN
#-------------- End of the code ------------------------------


#-------------- Start Code for View decorator -----------------
def require_roles(*roles):
    """Allow a view only for the given roles. Does nothing when login is disabled."""

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if settings.AUTH_ENABLED and role_of(getattr(request, "user", None)) not in roles:
                from . import log_report
                user = getattr(request, "user", None)
                log_report.record(request, "access_denied",
                                  f"Refused {request.method} {request.path} for {getattr(user, 'get_username', lambda: '-')()}",
                                  target=request.path[:150], category="security")
                raise PermissionDenied("Your role does not allow this action.")
            return view(request, *args, **kwargs)

        return wrapper

    return decorator
#-------------- End of the code ------------------------------
