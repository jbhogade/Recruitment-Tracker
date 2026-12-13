# ==========================================================================
# File : tracker/middleware.py
# What : Friendly help pages instead of technical errors:
#        - DataFileErrorMiddleware : the JSON fallback data file is damaged
#        - DBErrorMiddleware       : SQL Server is not running / not reachable
#        - LoginRequiredMiddleware : every page except the login page needs a signed-in user
#        - PasswordChangeMiddleware: finish Profile first (new password and / or Full Name)
# ==========================================================================

#-------------- Start Code for Imports -----------------
from urllib.parse import quote

from django.conf import settings
from django.db import InterfaceError, OperationalError
from django.http import HttpResponseRedirect
from django.shortcuts import render

from . import backups
from .data_store import DataFileError
#-------------- End of the code ------------------------------


#-------------- Start Code for Damaged data file page -----------------
class DataFileErrorMiddleware:
    """Turns DataFileError into the page templates/tracker/data_error.html (HTTP 503)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        if isinstance(exception, DataFileError):
            return render(request, "tracker/data_error.html", {
                "page_title": "Data file problem",
                "file_path": str(exception.path),
                "backup_names": backups.list_backups("candidates")[:7],
            }, status=503)
        return None                                   # any other error is handled as usual
#-------------- End of the code ------------------------------


#-------------- Start Code for SQL Server not reachable page -----------------
class DBErrorMiddleware:
    """When SQL Server is not reachable, show clear setup steps instead of a technical error."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        if not getattr(settings, "USE_SQL_STORAGE", False):
            return None
        if isinstance(exception, (OperationalError, InterfaceError)):
            return render(request, "tracker/db_error.html", {
                "page_title": "Database not reachable",
                "server": getattr(settings, "DB_SERVER", ""),
                "database": getattr(settings, "DB_NAME", ""),
                "engine": getattr(settings, "DB_ENGINE_NAME", ""),
            }, status=503)
        return None
#-------------- End of the code ------------------------------


#-------------- Start Code for Login required -----------------
_ALLOWED_WITHOUT_LOGIN = ("/login/", "/static/", "/favicon.ico", "/health/")


class LoginRequiredMiddleware:
    """Redirect every page to the login page until the person signs in."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not getattr(settings, "AUTH_ENABLED", False):
            return self.get_response(request)
        if any(request.path.startswith(prefix) for prefix in _ALLOWED_WITHOUT_LOGIN):
            return self.get_response(request)
        if request.user.is_authenticated:
            return self.get_response(request)
        target = settings.LOGIN_URL
        if request.method == "GET" and request.path not in ("/",):
            target += "?next=" + quote(request.get_full_path(), safe="")
        return HttpResponseRedirect(target)
#-------------- End of the code ------------------------------


#-------------- Start Code for Force Profile setup -----------------
_PROFILE_PATH = "/profile/"
_ALLOWED_WHILE_CHANGING = ("/profile/", "/password-change/", "/logout/", "/static/", "/favicon.ico", "/health/")


class PasswordChangeMiddleware:
    """Send the person to Profile until Full Name is set and any forced password change is done."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not getattr(settings, "AUTH_ENABLED", False) or not request.user.is_authenticated:
            return self.get_response(request)
        if any(request.path.startswith(prefix) for prefix in _ALLOWED_WHILE_CHANGING):
            return self.get_response(request)
        from .profile import needs_profile_setup
        if needs_profile_setup(request.user):
            return HttpResponseRedirect(_PROFILE_PATH)
        return self.get_response(request)
#-------------- End of the code ------------------------------
