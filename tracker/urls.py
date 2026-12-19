# ==========================================================================
# File : tracker/urls.py
# What : Page addresses of the Recruitment Tracker app.
# Add each new page here as we build it (Candidates, Interviews, ...).
# ==========================================================================

#-------------- Start Code for Page URL list -----------------
from django.urls import path

from . import auth_views, views

app_name = "tracker"

urlpatterns = [
    # Sign in / sign out (login is on when a database is configured)
    path("login/", auth_views.login_view, name="login"),
    path("logout/", auth_views.logout_view, name="logout"),
    path("password-change/", auth_views.password_change_view, name="password_change"),
    path("profile/", views.profile_page, name="profile"),
    # Home page = Dashboard
    path("", views.dashboard, name="dashboard"),
    # Candidates page (full list with search, filters, sorting)
    path("candidates/", views.candidates, name="candidates"),
    # Add candidate form
    path("candidates/add/", views.candidate_add, name="candidate_add"),
    # Bulk action on ticked rows of the Candidates list (status change or delete)
    path("candidates/bulk/", views.candidates_bulk, name="candidates_bulk"),
    # Candidate details + documents (CV, certificates ...)
    path("candidates/<int:sr_no>/", views.candidate_detail, name="candidate_detail"),
    path("candidates/<int:sr_no>/edit/", views.candidate_edit, name="candidate_edit"),
    path("candidates/<int:sr_no>/status/", views.candidate_status, name="candidate_status"),
    path("candidates/<int:sr_no>/delete/", views.candidate_delete, name="candidate_delete"),
    path("candidates/<int:sr_no>/documents/upload/", views.document_upload, name="document_upload"),
    path("candidates/<int:sr_no>/documents/<str:doc_id>/", views.document_file, name="document_file"),
    path("candidates/<int:sr_no>/documents/<str:doc_id>/delete/", views.document_delete, name="document_delete"),
    # (+) button on the Add form: save a new dropdown choice
    path("candidates/options/add/", views.option_add, name="option_add"),
    # Export / Template downloads (CSV, XLSX, XLS chosen with ?format=)
    path("candidates/export/", views.candidates_export, name="candidates_export"),
    path("candidates/template/", views.candidates_template, name="candidates_template"),
    # Import: step 1 upload + check, step 2 confirm
    path("candidates/import/", views.candidates_import, name="candidates_import"),
    path("candidates/import/confirm/", views.candidates_import_confirm, name="candidates_import_confirm"),
    # Interviews (schedule: agenda + calendar) and quick update of one interview
    path("interviews/", views.interviews, name="interviews"),
    path("interviews/<int:sr_no>/update/", views.interview_update, name="interview_update"),
    # Departments & Positions (master lists): page + add / rename / merge / delete
    path("departments/", views.departments, name="departments"),
    path("departments/<str:kind>/add/", views.master_add, name="master_add"),
    path("departments/<str:kind>/rename/", views.master_rename, name="master_rename"),
    path("departments/<str:kind>/merge/", views.master_merge, name="master_merge"),
    path("departments/<str:kind>/delete/", views.master_delete, name="master_delete"),
    # Reports (period, filters, grouped table) and its CSV / XLSX / XLS export
    path("reports/", views.reports, name="reports"),
    path("reports/export/", views.reports_export, name="reports_export"),

    path("activity/", views.activity, name="activity"),
    # Admin Report / Log Report (Admin only, read only): every portal activity + downloads
    path("admin-report/", views.log_report_page, name="log_report"),
    path("admin-report/download/", views.log_report_export, name="log_report_export"),
    # Settings (portal name, team name, default theme, rows per page), data overview and full backup
    path("settings/", views.settings_page, name="settings"),
    path("settings/save/", views.settings_save, name="settings_save"),
    path("settings/backup/", views.settings_backup, name="settings_backup"),
    path("settings/sql-backup/", views.settings_sql_backup, name="settings_sql_backup"),
    # Users (Admin only): list, add, edit
    path("users/", views.users_page, name="users"),
    path("users/<str:username>/edit/", views.user_edit, name="user_edit"),
    # (next pages will be added here, one by one)
]
#-------------- End of the code ------------------------------
