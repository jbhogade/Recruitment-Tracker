# ==========================================================================
# File : tracker/login_guard.py
# What : Slows down password guessing. Wrong passwords are counted for one
#        username + IP address; after LOGIN_MAX_ATTEMPTS the pair is locked for
#        LOGIN_LOCK_MINUTES. A successful sign-in removes the counter.
#        Counters live in the LoginAttempt table, so a restart does not reset them.
# ==========================================================================

#-------------- Start Code for Imports and limits -----------------
from datetime import timedelta
from math import ceil

from django.conf import settings
from django.db import DatabaseError, transaction
from django.utils import timezone

from .models import LoginAttempt

DEFAULT_MAX_ATTEMPTS = 5          # wrong passwords before the lock
DEFAULT_LOCK_MINUTES = 15         # how long the lock lasts
DEFAULT_WINDOW_MINUTES = 15       # wrong tries older than this start a fresh count
#-------------- End of the code ------------------------------


#-------------- Start Code for Limits and key -----------------
def _positive_setting(name, default):
    """Read a positive whole number from settings; anything else uses the default."""
    try:
        value = int(getattr(settings, name, default))
    except (TypeError, ValueError):
        return default
    return value if value > 0 else default


def max_attempts():
    return _positive_setting("LOGIN_MAX_ATTEMPTS", DEFAULT_MAX_ATTEMPTS)


def lock_delta():
    return timedelta(minutes=_positive_setting("LOGIN_LOCK_MINUTES", DEFAULT_LOCK_MINUTES))


def window_delta():
    return timedelta(minutes=_positive_setting("LOGIN_ATTEMPT_WINDOW_MINUTES", DEFAULT_WINDOW_MINUTES))


def client_ip(request):
    """The address the request came from. The office portal has no proxy in front of it."""
    return (request.META.get("REMOTE_ADDR") or "")[:45]


def key_for(username, ip):
    """One counter per username + IP. Lower case, so changing the case does not bypass it."""
    return f"{(username or '').strip().lower()}|{ip or ''}"[:255]
#-------------- End of the code ------------------------------


#-------------- Start Code for Lock state -----------------
def locked_seconds(username, ip):
    """0 when the pair may try, else the seconds left on the lock."""
    key = key_for(username, ip)
    try:
        row = LoginAttempt.objects.filter(key=key).only("locked_until").first()
    except DatabaseError:
        return 0                                  # the database help page explains a real outage
    if row is None or row.locked_until is None:
        return 0
    left = (row.locked_until - timezone.now()).total_seconds()
    if left <= 0:
        try:
            LoginAttempt.objects.filter(key=key).delete()
        except DatabaseError:
            pass
        return 0
    return int(ceil(left))


def lock_message(seconds):
    minutes = max(1, int(ceil(seconds / 60)))
    return f"Too many wrong attempts. Try again in {minutes} minute{'s' if minutes != 1 else ''}."
#-------------- End of the code ------------------------------


#-------------- Start Code for Recording a wrong password -----------------
def _cleanup(now):
    """Remove counters that are no longer needed (a lock older than one day)."""
    try:
        LoginAttempt.objects.filter(locked_until__lt=now - timedelta(days=1)).delete()
    except DatabaseError:
        pass


def record_failure(username, ip):
    """Count one wrong password. Returns the seconds left when this attempt locks the pair, else 0."""
    key = key_for(username, ip)
    now = timezone.now()
    try:
        with transaction.atomic():
            row, created = LoginAttempt.objects.select_for_update().get_or_create(
                key=key,
                defaults={"username": username[:150], "ip": ip, "first_failure_at": now, "failures": 0},
            )
            if row.locked_until is not None and row.locked_until > now:
                return int(ceil((row.locked_until - now).total_seconds()))
            if not created and row.first_failure_at < now - window_delta():
                row.failures = 0                   # old tries do not count any more
                row.first_failure_at = now
                row.locked_until = None
            row.failures += 1
            if row.failures >= max_attempts():
                row.locked_until = now + lock_delta()
            row.username = username[:150]
            row.ip = ip
            row.save(update_fields=["username", "ip", "failures", "first_failure_at", "locked_until"])
            locked = int(ceil((row.locked_until - now).total_seconds())) if row.locked_until else 0
        if created:
            _cleanup(now)
        return max(0, locked)
    except DatabaseError:
        return 0                                   # never stop the sign-in page with a 500


def clear(username, ip):
    """A successful sign-in forgets the wrong tries for this pair."""
    try:
        LoginAttempt.objects.filter(key=key_for(username, ip)).delete()
    except DatabaseError:
        pass


def clear_username(username):
    """Forget every wrong try for this username, from any PC (after a password reset)."""
    try:
        LoginAttempt.objects.filter(username__iexact=(username or "").strip()).delete()
    except DatabaseError:
        pass
#-------------- End of the code ------------------------------
