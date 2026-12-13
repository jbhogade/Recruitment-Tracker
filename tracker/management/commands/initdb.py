# ==========================================================================
# File : tracker/management/commands/initdb.py
# What : Prepares a fresh database for the portal:
#        - applies the Django tables (migrate)
#        - creates the first Admin login (RT_ADMIN_USER / RT_ADMIN_PASSWORD)
#        - optionally fills the demo candidates (--demo or RT_SEED_DEMO=1)
# Use  : python manage.py initdb
# ==========================================================================

#-------------- Start Code for Command -----------------
import os
import secrets

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction

from tracker import data_store
from tracker.models import UserProfile


class Command(BaseCommand):
    help = "Create the tables and the first Admin login for the Recruitment Tracker."

    def add_arguments(self, parser):
        parser.add_argument("--demo", action="store_true", help="Also add the demo candidates.")
        parser.add_argument("--noinput", action="store_true", help="Do not ask anything; use environment values.")

    def handle(self, *args, **options):
        call_command("migrate", interactive=False, verbosity=1)

        username = os.environ.get("RT_ADMIN_USER", "admin").strip() or "admin"
        password = os.environ.get("RT_ADMIN_PASSWORD", "").strip()
        generated = False
        if not password:
            password = secrets.token_urlsafe(12)
            generated = True

        with transaction.atomic():
            user, created = get_user_model().objects.get_or_create(username=username)
            if created:
                user.set_password(password)
                user.is_staff = True
                user.is_superuser = True
                user.save()
            profile, _ = UserProfile.objects.get_or_create(user=user)
            profile.role = UserProfile.ROLE_ADMIN
            if created:
                profile.must_change_password = True
            profile.save()

        if created:
            self.stdout.write(self.style.SUCCESS(f"Admin login created: {username}"))
            if generated:
                self.stdout.write(self.style.WARNING(f"One-time password: {password}"))
                self.stdout.write("Write it down, then sign in; the portal will ask you to choose a new password.")
            else:
                self.stdout.write("Password taken from RT_ADMIN_PASSWORD; sign in and choose a new password.")
            from tracker.recovery import remove_recovery_file
            remove_recovery_file()                 # an old temporary password file is no longer needed
        else:
            self.stdout.write(f"Login already exists: {username} (role set to Admin).")

        if options["demo"] or os.environ.get("RT_SEED_DEMO", "").strip() == "1":
            added = data_store.seed_demo()
            self.stdout.write(f"Demo candidates added: {added}")

        self.stdout.write(self.style.SUCCESS("Database is ready."))
#-------------- End of the code ------------------------------
