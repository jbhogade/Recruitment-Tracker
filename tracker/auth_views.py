# ==========================================================================
# File : tracker/auth_views.py
# What : Login and logout pages. Roles live in tracker.models.UserProfile and
#        are checked by tracker/access.py.
# ==========================================================================

#-------------- Start Code for Imports and safe redirect -----------------
import logging

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.db import DatabaseError
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from . import login_guard, log_report

logger = logging.getLogger("tracker.auth")


def _next_url(request):
    """Where to go after login: only an address inside this portal."""
    target = request.POST.get("next") or request.GET.get("next") or ""
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts=None):
        return target
    return settings.LOGIN_REDIRECT_URL or "/"
#-------------- End of the code ------------------------------


#-------------- Start Code for Login page -----------------
def login_view(request):
    """Show the login form and sign the person in."""
    if not settings.AUTH_ENABLED:
        return redirect("tracker:dashboard")

    # No active Admin was left (for example somebody deleted the rows in SQL Server):
    # bring ONE Admin back with a random temporary password. The password is written
    # to <data folder>/admin_recovery.txt and must be changed after signing in.
    recovered = None
    try:
        from .recovery import ensure_admin_account
        recovered = ensure_admin_account()
    except DatabaseError:
        recovered = None                           # the database help page explains this

    if request.user.is_authenticated:
        return redirect(_next_url(request))

    error = ""
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        ip = login_guard.client_ip(request)

        wait = login_guard.locked_seconds(username, ip)
        if wait:
            logger.warning("Sign-in blocked: %s from %s is locked (%s s left)", username or "-", ip or "-", wait)
            log_report.record(request, "login_locked", f"Sign-in blocked while locked: {username or '-'} ({wait} s left)",
                              target=username[:150], actor_name=username or "-", ip=ip)
            error = login_guard.lock_message(wait)
        else:
            user = authenticate(request, username=username, password=password)
            if user is not None and user.is_active:
                login_guard.clear(username, ip)
                if username != user.get_username():
                    login_guard.clear(user.get_username(), ip)
                login(request, user)
                logger.info("Signed in: %s from %s", user.get_username(), ip or "-")
                log_report.record(request, "login", f"{user.get_username()} signed in", target=user.get_username())
                return redirect(_next_url(request))
            locked = login_guard.record_failure(username, ip)
            if locked:
                logger.warning("Sign-in locked after wrong passwords: %s from %s", username or "-", ip or "-")
                log_report.record(request, "login_locked", f"Sign-in locked after wrong passwords: {username or '-'}",
                                  target=username[:150], actor_name=username or "-", ip=ip)
                error = login_guard.lock_message(locked)
            else:
                logger.info("Wrong password: %s from %s", username or "-", ip or "-")
                log_report.record(request, "login_failed", f"Wrong password for {username or '-'}",
                                  target=username[:150], actor_name=username or "-", ip=ip)
                error = "Wrong username or password."
    return render(request, "tracker/login.html", {
        "page_title": "Sign in",
        "error": error,
        "next": request.POST.get("next") or request.GET.get("next", ""),
        "username": request.POST.get("username", "") or (recovered or {}).get("username", ""),
        "recovered": recovered,
    })
#-------------- End of the code ------------------------------


#-------------- Start Code for Change password page (now Profile) -----------------
def password_change_view(request):
    """Old address: send the person to Profile (name + password live there now)."""
    if not settings.AUTH_ENABLED:
        return redirect("tracker:dashboard")
    if not request.user.is_authenticated:
        return redirect(settings.LOGIN_URL)
    return redirect("tracker:profile")
#-------------- End of the code ------------------------------


#-------------- Start Code for Logout -----------------
@require_POST
def logout_view(request):
    """Sign out (POST only, so another website cannot log the person out)."""
    if request.user.is_authenticated:
        log_report.record(request, "logout", f"{request.user.get_username()} signed out",
                          target=request.user.get_username())
    logout(request)
    return redirect("tracker:login")
#-------------- End of the code ------------------------------
