# ==========================================================================
# File : tracker/management/commands/ensure_admin.py
# What : Manual recovery of the Admin login.
#        - no active Admin in the database -> creates one
#        - an Admin already exists           -> changes nothing (use --force to reset)
#        The password comes from --password or RT_ADMIN_PASSWORD. When neither
#        is given, a random password is printed once and written (mode 600) to
#            <data folder>/admin_recovery.txt
#        The account must choose a new password after signing in.
# Use  : python manage.py ensure_admin
#        python manage.py ensure_admin --force --password "new strong password"
#        python manage.py ensure_admin --username boss --force
# ==========================================================================

#-------------- Start Code for Command -----------------
import os

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from tracker.recovery import ensure_admin_account


class Command(BaseCommand):
    help = "Create or reset the Admin login when no active Admin is left."

    def add_arguments(self, parser):
        parser.add_argument("--username", default="", help="Account name (default: RT_ADMIN_USER or admin).")
        parser.add_argument("--password", default="", help="Password (default: RT_ADMIN_PASSWORD or a random one).")
        parser.add_argument("--force", action="store_true", help="Reset even when an active Admin already exists.")

    def handle(self, *args, **options):
        if not getattr(settings, "AUTH_ENABLED", False):
            raise CommandError("Login is off (RT_AUTH=0 or no database). Nothing to recover.")

        password = options["password"].strip() or os.environ.get("RT_ADMIN_PASSWORD", "").strip()
        try:
            result = ensure_admin_account(
                username=options["username"], password=password or None, force=options["force"])
        except DatabaseError as problem:
            raise CommandError(f"The database is not reachable: {problem}")

        if result is None:
            self.stdout.write("An active Admin login already exists. Nothing was changed.")
            self.stdout.write("Use --force to reset it, or --username to choose another account.")
            return

        action = "created" if result["created"] else "reset"
        self.stdout.write(self.style.SUCCESS(
            f"Admin {action}: {result['username']} (the person must choose a new password after signing in)."))
        if result["password"]:
            self.stdout.write(self.style.WARNING(f"Temporary password: {result['password']}"))
            if result["password_file"]:
                self.stdout.write(f"Also written to: {result['password_file']}")
            if result["password_file_error"]:
                self.stdout.write(self.style.ERROR(
                    f"Could not write the password file: {result['password_file_error']}"))
        else:
            self.stdout.write("Password taken from --password / RT_ADMIN_PASSWORD.")
#-------------- End of the code ------------------------------
