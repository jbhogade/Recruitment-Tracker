# ==========================================================================
# File : tracker/system_info.py
# What : Read-only facts shown on the Settings page:
#        - what is saved (candidates, documents, choices, backups, disk space)
#        - the system (versions, time zone, debug mode, allowed hosts, limits)
# ==========================================================================

#-------------- Start Code for Imports -----------------
import platform
import shutil
from datetime import datetime
from importlib import metadata

import django
from django.conf import settings

from . import antivirus, backups, data_store, documents, sql_backup
from .candidate_rules import OPTION_FIELDS
#-------------- End of the code ------------------------------


#-------------- Start Code for What is saved -----------------
def _size(bytes_):
    """123456 -> '120.6 KB'"""
    return documents.human_size(int(bytes_))


def data_overview():
    """Numbers about the saved data (for the Settings page)."""
    candidates = len(data_store.get_candidates())
    folder = settings.DATA_DIR
    files = [p for p in folder.rglob("*") if p.is_file()] if folder.exists() else []
    document_items = documents._read_all()
    free = shutil.disk_usage(folder if folder.exists() else folder.parent).free
    copies = backups.list_backups("candidates")
    return {
        "folder": str(folder),
        "storage": "SQL Server" if getattr(settings, "USE_SQL_STORAGE", False) else "JSON files (offline fallback)",
        "database": getattr(settings, "DB_NAME", ""),
        "server": getattr(settings, "DB_SERVER", ""),
        "candidates": candidates,
        "documents": len(document_items),
        "documents_size": _size(sum(item["size"] for item in document_items)),
        "choices": sum(len(data_store.option_extras(field)) for field in OPTION_FIELDS),
        "total_size": _size(sum(p.stat().st_size for p in files)),
        "free_space": _size(free),
        "backup_names": copies[:7],
        "backup_count": len(copies),
        "sql": getattr(settings, "USE_SQL_STORAGE", False),
        "sql_backup_available": sql_backup.is_available(),
        "sql_backup_folder": str(sql_backup.backup_folder()),
        "sql_backup_keep": sql_backup.keep_count(),
        "av": antivirus.state(),
    }
#-------------- End of the code ------------------------------


#-------------- Start Code for System facts -----------------
def _version(package):
    try:
        return metadata.version(package)
    except metadata.PackageNotFoundError:
        return "not installed"


def system_overview():
    """Versions, mode and limits (read-only; changed in config/settings.py or with RT_ settings)."""
    return {
        "version": getattr(settings, "PORTAL_VERSION", "1.0"),
        "python": platform.python_version(),
        "django": django.get_version(),
        "packages": [(name, _version(name)) for name in ("openpyxl", "xlrd", "xlwt")],
        "time_zone": settings.TIME_ZONE,
        "now": datetime.now().strftime("%d %b %Y, %H:%M"),
        "debug": settings.DEBUG,
        "allowed_hosts": ", ".join(settings.ALLOWED_HOSTS),
        "database": (f"{settings.DB_ENGINE_NAME}: {settings.DB_SERVER} / {settings.DB_NAME}"
                     if getattr(settings, "USE_SQL_STORAGE", False) else "not connected (JSON fallback)"),
        "login": "on" if getattr(settings, "AUTH_ENABLED", False) else "off (self-check)",
        "limits": [
            ("Biggest document", f"{settings.MAX_DOCUMENT_MB} MB"),
            ("Documents in one upload", settings.MAX_FILES_PER_UPLOAD),
            ("Documents per candidate", settings.MAX_DOCUMENTS_PER_CANDIDATE),
            ("Biggest import file", f"{settings.MAX_UPLOAD_MB} MB"),
            ("Rows in one import file", settings.MAX_IMPORT_ROWS),
        ],
    }
#-------------- End of the code ------------------------------
