# ==========================================================================
# File : tracker/middleware.py
# What : Shows a clear help page (instead of a technical error) when the
#        candidates data file is damaged. The file is never overwritten,
#        so nothing is lost while it is repaired from a backup.
# ==========================================================================

#-------------- Start Code for Damaged data file page -----------------
from django.shortcuts import render

from . import backups
from .data_store import DataFileError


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
