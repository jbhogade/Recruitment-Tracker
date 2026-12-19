# ==========================================================================
# File : tracker/models.py
# What : SQL Server tables for the Recruitment Tracker (Django ORM).
#        Candidate        - one row per candidate (same keys the pages use)
#        Sequence         - next free Sr. No. (only ever grows, numbers are never reused)
#        OptionValue      - dropdown choices added with (+) / Master Lists
#        Document         - one row per candidate document (the file stays on disk)
#        UserProfile      - role of a login account (Admin / HR / Viewer)
#        LoginAttempt     - wrong passwords per username + IP (slows down guessing)
#        AuditEntry       - who changed what, when, with the old / new values
#        PortalLog        - permanent Admin report of every portal activity (download only)
# ==========================================================================

#-------------- Start Code for Imports -----------------
from django.conf import settings
from django.db import models
from django.utils import timezone
#-------------- End of the code ------------------------------


#-------------- Start Code for Sr. No. sequence -----------------
class Sequence(models.Model):
    """A named counter. "candidate" holds the highest Sr. No. given so far.
    Deleting a candidate does not lower it, so a number is never reused."""

    name = models.CharField(max_length=40, primary_key=True)
    value = models.IntegerField(default=0)

    class Meta:
        verbose_name = "Sequence"
        verbose_name_plural = "Sequences"

    def __str__(self):
        return f"{self.name}: {self.value}"
#-------------- End of the code ------------------------------


#-------------- Start Code for Candidate table -----------------
class Candidate(models.Model):
    """One candidate. Field lengths match tracker/candidate_rules.py."""

    sr_no = models.IntegerField(unique=True, db_index=True)
    name = models.CharField(max_length=100)
    education = models.CharField(max_length=60, blank=True, default="")
    department = models.CharField(max_length=50)
    office = models.CharField(max_length=50, blank=True, default="")
    position = models.CharField(max_length=80)
    experience = models.CharField(max_length=20)
    contact = models.CharField(max_length=20)
    interview_date = models.DateField()
    interview_status = models.CharField(max_length=20, default="Scheduled")
    interviewer = models.CharField(max_length=60, default="Not assigned")
    source = models.CharField(max_length=60, default="Not specified")
    referred_by = models.CharField(max_length=80, blank=True, default="")
    remark = models.CharField(max_length=300, blank=True, default="")
    final_status = models.CharField(max_length=20, default="Pending")
    expected_ctc = models.FloatField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sr_no"]
        indexes = [
            models.Index(fields=["contact", "interview_date"]),
            models.Index(fields=["education"], name="tracker_cand_education_idx"),
            models.Index(fields=["department"], name="tracker_cand_department_idx"),
            models.Index(fields=["office"], name="tracker_cand_office_idx"),
            models.Index(fields=["position"], name="tracker_cand_position_idx"),
            models.Index(fields=["source"], name="tracker_cand_source_idx"),
            models.Index(fields=["interviewer"], name="tracker_cand_interviewer_idx"),
            models.Index(fields=["referred_by"], name="tracker_cand_referred_idx"),
            models.Index(fields=["interview_date"], name="tracker_cand_date_idx"),
        ]

    def __str__(self):
        return f"#{self.sr_no} {self.name}"
#-------------- End of the code ------------------------------


#-------------- Start Code for Dropdown choices table -----------------
class OptionValue(models.Model):
    """One extra dropdown value (Education, Department, Position, Source, Interviewer, Referred by).
    The values used by saved candidates are read from the Candidate table itself."""

    field = models.CharField(max_length=20)
    value = models.CharField(max_length=80)

    class Meta:
        unique_together = [("field", "value")]
        ordering = ["field", "value"]

    def __str__(self):
        return f"{self.field}: {self.value}"
#-------------- End of the code ------------------------------


#-------------- Start Code for Candidate documents table -----------------
class Document(models.Model):
    """Metadata of one candidate document. The file itself stays in data/documents/<Sr. No.>/."""

    id = models.CharField(max_length=16, primary_key=True)
    candidate = models.ForeignKey(Candidate, to_field="sr_no", db_column="sr_no",
                                  on_delete=models.CASCADE, related_name="documents")
    doc_type = models.CharField(max_length=40)
    title = models.CharField(max_length=80)
    original_name = models.CharField(max_length=150)
    stored_name = models.CharField(max_length=150)
    ext = models.CharField(max_length=10)
    size = models.BigIntegerField()
    uploaded_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["uploaded_at"]

    def __str__(self):
        return f"{self.doc_type}: {self.title}"
#-------------- End of the code ------------------------------


#-------------- Start Code for Login roles -----------------
class UserProfile(models.Model):
    """Role of one login account. Admin = everything, HR = day-to-day work, Viewer = read only."""

    ROLE_ADMIN = "Admin"
    ROLE_HR = "HR"
    ROLE_VIEWER = "Viewer"
    ROLE_CHOICES = [
        (ROLE_ADMIN, "Admin - everything, including settings and delete"),
        (ROLE_HR, "HR - add, edit, import and update candidates"),
        (ROLE_VIEWER, "Viewer - read only"),
    ]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_VIEWER)
    full_name = models.CharField(max_length=80, blank=True, default="")
    must_change_password = models.BooleanField(default=False)

    class Meta:
        verbose_name = "User role"
        verbose_name_plural = "User roles"

    def __str__(self):
        return f"{self.user.get_username()}: {self.role}"
#-------------- End of the code ------------------------------


#-------------- Start Code for Failed sign-in table -----------------
class LoginAttempt(models.Model):
    """Wrong passwords for one username + IP address.
    After LOGIN_MAX_ATTEMPTS wrong tries the pair is locked for LOGIN_LOCK_MINUTES,
    so nobody can guess a password in a hurry. A successful sign-in removes the row."""

    key = models.CharField(max_length=255, unique=True)
    username = models.CharField(max_length=150)
    ip = models.CharField(max_length=45)
    failures = models.IntegerField(default=0)
    first_failure_at = models.DateTimeField(default=timezone.now)
    locked_until = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Login attempt"
        verbose_name_plural = "Login attempts"
        indexes = [models.Index(fields=["locked_until"], name="tracker_login_locked_idx")]

    def __str__(self):
        state = "locked" if self.locked_until else f"{self.failures} wrong"
        return f"{self.username} @ {self.ip or '-'}: {state}"
#-------------- End of the code ------------------------------


#-------------- Start Code for Activity / audit table -----------------
class AuditEntry(models.Model):
    """One change made through the portal: who, what, when and the old / new values.
    The login may later be removed, so the username and role are kept as text too."""

    created_at = models.DateTimeField(auto_now_add=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                              related_name="audit_entries")
    actor_name = models.CharField(max_length=150, blank=True, default="")
    actor_role = models.CharField(max_length=20, blank=True, default="")
    action = models.CharField(max_length=40)
    sr_no = models.IntegerField(null=True, blank=True)
    target = models.CharField(max_length=150, blank=True, default="")
    summary = models.CharField(max_length=300)
    changes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "Audit entry"
        verbose_name_plural = "Audit entries"
        indexes = [
            models.Index(fields=["created_at"], name="tracker_audit_created_idx"),
            models.Index(fields=["action", "created_at"], name="tracker_audit_action_idx"),
            models.Index(fields=["sr_no", "created_at"], name="tracker_audit_sr_idx"),
        ]

    def __str__(self):
        return f"{self.created_at:%d %b %Y %H:%M} {self.actor_name}: {self.summary}"

    @property
    def action_label(self):
        from .audit import label
        return label(self.action)

    @property
    def role_label(self):
        from .access import role_label
        return role_label(self.actor_role) if self.actor_role else ""
#-------------- End of the code ------------------------------


#-------------- Start Code for Admin Report / Log Report table -----------------
class PortalLog(models.Model):
    """One line of the permanent Admin report: who did what, when and from which IP address.
    Rows are only added. There is no page or tool to change or clear them (download only)."""

    created_at = models.DateTimeField(auto_now_add=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                              related_name="portal_logs")
    actor_name = models.CharField(max_length=150, blank=True, default="")
    actor_role = models.CharField(max_length=20, blank=True, default="")
    ip = models.CharField(max_length=45, blank=True, default="")
    action = models.CharField(max_length=40)
    category = models.CharField(max_length=20, default="other")
    sr_no = models.IntegerField(null=True, blank=True)
    target = models.CharField(max_length=150, blank=True, default="")
    summary = models.CharField(max_length=300)
    changes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "Portal log entry"
        verbose_name_plural = "Portal log entries"
        indexes = [
            models.Index(fields=["created_at"], name="tracker_portallog_created_idx"),
            models.Index(fields=["action", "created_at"], name="tracker_portallog_action_idx"),
            models.Index(fields=["actor_name", "created_at"], name="tracker_portallog_actor_idx"),
            models.Index(fields=["category", "created_at"], name="tracker_portallog_category_idx"),
        ]

    def __str__(self):
        return f"{self.created_at:%d %b %Y %H:%M} {self.actor_name or '-'} [{self.ip or '-'}] {self.summary}"

    def delete(self, *args, **kwargs):
        raise RuntimeError("Portal log entries cannot be deleted; the report is download only.")

    def file_row(self):
        """One row for the downloaded file (CSV / XLSX / XLS), same columns as the page."""
        from .log_report import export_row
        return export_row(self)

    def save(self, *args, **kwargs):
        if not self._state.adding or self.pk is not None:
            raise RuntimeError("Portal log entries are kept permanently and cannot be changed.")
        return super().save(*args, **kwargs)

    @property
    def action_label(self):
        from .log_report import label
        return label(self.action)

    @property
    def category_label(self):
        from .log_report import category_label
        return category_label(self.category)

    @property
    def role_label(self):
        from .access import role_label
        return role_label(self.actor_role) if self.actor_role else ""
#-------------- End of the code ------------------------------
