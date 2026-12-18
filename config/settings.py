# ==========================================================================
# File : config/settings.py
# What : Central configuration of the Recruitment Tracker project.
# Note : Phase 1 = web pages only, NO database. See the DATABASES block.
# ==========================================================================

#-------------- Start Code for Imports and base folder -----------------
from pathlib import Path

# BASE_DIR = the project root folder (the folder that contains manage.py).
# Because it is calculated automatically, you can move the project folder
# (e.g. from D:\ to another drive) without changing anything here.
BASE_DIR = Path(__file__).resolve().parent.parent
#-------------- End of the code ------------------------------


#-------------- Start Code for Security / run mode settings -----------------
import os
import secrets
import socket

# SECRET_KEY signs the portal's forms and messages. Set RT_SECRET_KEY to choose your own.
# When it is not set, one long random key is created and kept in <data folder>/secret_key.txt,
# so open forms keep working after a restart. It is different on every PC / install.
# These three settings can be changed WITHOUT editing this file, by setting an environment variable
# before starting the server (Command Prompt):
#     set RT_DEBUG=0                         (hide technical error pages: use this for the HR team)
#     set RT_SECRET_KEY=any-long-random-text
#     set RT_DATA_DIR=D:\\RecruitmentData       (keep candidates and documents outside the project folder)
def _secret_key():
    """Use RT_SECRET_KEY when set; otherwise create one long random key and remember it in the data folder."""
    chosen = os.environ.get("RT_SECRET_KEY", "").strip()
    if chosen:
        return chosen
    folder = Path(os.environ["RT_DATA_DIR"]) if os.environ.get("RT_DATA_DIR") else BASE_DIR / "data"
    key_file = folder / "secret_key.txt"
    try:
        saved = key_file.read_text(encoding="utf-8").strip()
        if len(saved) >= 50:
            return saved
    except OSError:
        pass
    key = secrets.token_urlsafe(64)
    try:
        folder.mkdir(parents=True, exist_ok=True)
        key_file.write_text(key, encoding="utf-8")
        os.chmod(key_file, 0o600)
    except OSError:
        pass                                   # read-only folder: a fresh key each start is still safe
    return key


SECRET_KEY = _secret_key()

# DEBUG = True shows detailed technical error pages (good for the developer, not for the HR team).
# RT_DEBUG=0 switches to friendly error pages (templates/404.html, 500.html).
DEBUG = os.environ.get("RT_DEBUG", "1").strip() != "0"


def _detect_allowed_hosts():
    """Build ALLOWED_HOSTS automatically for whichever PC runs the portal.

    Includes: localhost, this PC's name, and every IPv4 address of this PC,
    so the portal opens on any system without editing an IP address.
    """
    hosts = {"localhost", "127.0.0.1", "[::1]"}
    try:
        # PC name and all IPv4 addresses registered for it
        name = socket.gethostname()
        hosts.update({name, socket.getfqdn()})
        for info in socket.getaddrinfo(name, None, socket.AF_INET):
            hosts.add(info[4][0])
        # IP of the active network card (no data is actually sent)
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        probe.connect(("10.255.255.255", 1))
        hosts.add(probe.getsockname()[0])
        probe.close()
    except OSError:
        pass  # no network: localhost still works

    # Optional extra hosts, e.g. a DNS name HR uses:  set RT_ALLOWED_HOSTS=hr-portal,192.168.0.50
    extra = os.environ.get("RT_ALLOWED_HOSTS", "")
    hosts.update(h.strip() for h in extra.split(",") if h.strip())
    return sorted(hosts)


ALLOWED_HOSTS = _detect_allowed_hosts()

# Quick test option (any address accepted). Use only on a trusted office network
# with dummy data, never with real candidate data:
# ALLOWED_HOSTS = ["*"]
#-------------- End of the code ------------------------------


#-------------- Start Code for Safety headers sent with every page -----------------
# These protect the browser and the HR team even over plain office HTTP (no certificate needed):
#  - nosniff: the browser must not guess a file type, so an uploaded file can never pose as a web page;
#  - X-Frame-Options: the portal cannot be hidden inside another website (clickjacking);
#  - Referrer-Policy: the portal's address is not passed on to other websites.
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"
# The CSRF cookie is HttpOnly too: the page's JavaScript never reads it
# (every form carries the token in a hidden field instead).
CSRF_COOKIE_HTTPONLY = True
#-------------- End of the code ------------------------------


#-------------- Start Code for Database (SQL Server) -----------------
# Production database: SQL Server (mssql-django + pyodbc + ODBC Driver 18).
# The connection is built from environment variables so no password is stored in this file:
#     RT_DB_ENGINE      sqlserver (default) | sqlite (automated self-check) | none (JSON fallback)
#     RT_DB_SERVER      localhost            (or THIS-PC\SQLEXPRESS)
#     RT_DB_NAME        RecruitmentTracker-v1-0
#     RT_DB_USER        empty = Windows Trusted_Connection; otherwise a SQL login
#     RT_DB_PASSWORD    password for RT_DB_USER (never commit it)
#     RT_DB_DRIVER      ODBC Driver 18 for SQL Server
#     RT_DB_TRUST_CERT  yes
#     RT_DB_CONNECT_TIMEOUT  15
_DB_ENGINE = os.environ.get("RT_DB_ENGINE", "sqlserver").strip().lower()
DB_NAME = os.environ.get("RT_DB_NAME", "RecruitmentTracker-v1-0").strip()
_DATA_ROOT = Path(os.environ["RT_DATA_DIR"]) if os.environ.get("RT_DATA_DIR") else BASE_DIR / "data"


def _saved_server():
    """The server written by tools/create_database.py (RT_DB_SERVER still wins)."""
    try:
        return (_DATA_ROOT / "db_server.txt").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


DB_SERVER = os.environ.get("RT_DB_SERVER", "").strip() or _saved_server() or "localhost"
_DB_USER = os.environ.get("RT_DB_USER", "").strip()
_DB_PASSWORD = os.environ.get("RT_DB_PASSWORD", "")
_DB_DRIVER = os.environ.get("RT_DB_DRIVER", "ODBC Driver 18 for SQL Server").strip()
_DB_TRUST_CERT = os.environ.get("RT_DB_TRUST_CERT", "yes").strip()
_DB_TIMEOUT = os.environ.get("RT_DB_CONNECT_TIMEOUT", "15").strip()


def _sqlserver_connection_string():
    """The same ODBC connection string style used by the AMS portal."""
    parts = [
        f"DRIVER={{{_DB_DRIVER}}}",
        f"SERVER={DB_SERVER}",
        f"DATABASE={DB_NAME}",
        f"TrustServerCertificate={_DB_TRUST_CERT}",
        f"Connection Timeout={_DB_TIMEOUT}",
    ]
    if _DB_USER:
        parts.append(f"UID={_DB_USER}")
        parts.append(f"PWD={_DB_PASSWORD}")       # SQL login (env switch); never written to a file
    else:
        parts.append("Trusted_Connection=yes")     # Windows account (default, like AMS)
    return ";".join(parts)


if _DB_ENGINE == "sqlserver":
    DATABASES = {
        "default": {
            "ENGINE": "mssql",
            "NAME": DB_NAME,
            "OPTIONS": {
                "conn_string": _sqlserver_connection_string(),
                "extra_params": "TrustServerCertificate=yes",
            },
        }
    }
elif _DB_ENGINE == "sqlite":
    # Used only by the automated self-check (no SQL Server needed). Not a deploy option.
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": os.environ.get("RT_DB_PATH", str(BASE_DIR / "data" / "checks.sqlite3")),
        }
    }
else:
    DATABASES = {}                                  # offline JSON fallback (self-check)

USE_SQL_STORAGE = _DB_ENGINE in ("sqlserver", "sqlite")
DB_ENGINE_NAME = _DB_ENGINE
# Login is on whenever a database is configured. RT_AUTH=0 turns it off (used by the JSON self-check).
AUTH_ENABLED = os.environ.get("RT_AUTH", "1" if USE_SQL_STORAGE else "0").strip() == "1"
#-------------- End of the code ------------------------------


#-------------- Start Code for Installed apps -----------------
INSTALLED_APPS = [
    "django.contrib.staticfiles",  # serves our CSS / JS files
    "django.contrib.contenttypes", # needed by auth
    "django.contrib.auth",         # login, users and roles
    "django.contrib.sessions",     # keeps a person signed in
    "tracker",                     # our own app: all Recruitment Tracker pages
]
#-------------- End of the code ------------------------------


#-------------- Start Code for Middleware -----------------
# Session / login middleware is added only when a database (and therefore login) is enabled,
# so the offline JSON self-check keeps working without a database.
MIDDLEWARE = [
    "tracker.middleware.DataFileErrorMiddleware",        # friendly page when a JSON data file is damaged
    "tracker.middleware.DBErrorMiddleware",              # friendly page when SQL Server is unreachable
    "django.middleware.security.SecurityMiddleware",
]
if AUTH_ENABLED:
    MIDDLEWARE += [
        "django.contrib.sessions.middleware.SessionMiddleware",
        "django.contrib.auth.middleware.AuthenticationMiddleware",
    ]
MIDDLEWARE += [
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
]
if AUTH_ENABLED:
    MIDDLEWARE.append("tracker.middleware.LoginRequiredMiddleware")
    MIDDLEWARE.append("tracker.middleware.PasswordChangeMiddleware")
MIDDLEWARE.append("django.middleware.clickjacking.XFrameOptionsMiddleware")
#-------------- End of the code ------------------------------


#-------------- Start Code for URL / WSGI entry points -----------------
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"
#-------------- End of the code ------------------------------


#-------------- Start Code for Templates (HTML pages) -----------------
_TEMPLATE_CONTEXT_PROCESSORS = [
    "django.template.context_processors.request",
    # Our own helper: makes the theme list available on every page.
    "tracker.context_processors.themes",
    # Role and read-only flags for the signed-in person.
    "tracker.context_processors.access",
]
if AUTH_ENABLED:
    _TEMPLATE_CONTEXT_PROCESSORS.append("django.contrib.auth.context_processors.auth")

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # All HTML files live in the top-level "templates" folder.
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": _TEMPLATE_CONTEXT_PROCESSORS,
        },
    },
]
#-------------- End of the code ------------------------------


#-------------- Start Code for Language, time zone and number format -----------------
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = False
USE_TZ = True
USE_THOUSAND_SEPARATOR = False
#-------------- End of the code ------------------------------


#-------------- Start Code for Static files (CSS / JS) -----------------
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
#-------------- End of the code ------------------------------


#-------------- Start Code for Data folder and import limits -----------------
# Until SQL Server is connected, candidates added through the portal or the Import
# page are kept in a plain file: <project>/data/candidates.json
# (created automatically on first use, filled with demo data).
# Uploaded documents are kept next to it in data/documents/. BACK UP THE WHOLE data FOLDER
# (python tools/backup_data.py). Daily safety copies of the data files go to data/backups/ automatically.
# To start again with fresh demo data: run  python tools/reset_demo_data.py
DATA_DIR = _DATA_ROOT

MAX_UPLOAD_MB = 5          # biggest import file accepted
MAX_IMPORT_ROWS = 2000     # most candidate rows accepted in one import file

# Shown on the Settings page. Change it when you hand out a new version (and add a line to CHANGELOG.md).
PORTAL_VERSION = "1.0"

# SQL Server .bak files kept in RT-v1-SQL-DB-BACKUP/ (newest kept, older portal files removed).
SQL_BACKUP_KEEP = 14

# Candidate documents (CV, certificates...). Files are stored in data/documents/<Sr. No.>/
MAX_DOCUMENT_MB = 10                  # biggest single document accepted
MAX_FILES_PER_UPLOAD = 10             # documents that can be sent in one go
MAX_DOCUMENTS_PER_CANDIDATE = 30      # total documents kept for one candidate

# Optional antivirus scan of every uploaded document (off while RT_AV_SCAN_CMD is empty).
# RT_AV_SCAN_CMD      command that accepts the file path as its last argument (e.g. "clamscan --no-summary")
# RT_AV_SCAN_TIMEOUT  seconds the scanner may run (5 to 120, default 30)
# RT_AV_FAIL_OPEN=1   let the file through when the scanner itself fails (default: refuse the file)
AV_SCAN_CMD = os.environ.get("RT_AV_SCAN_CMD", "").strip()


def _av_timeout():
    raw = os.environ.get("RT_AV_SCAN_TIMEOUT", "30").strip()
    try:
        seconds = int(float(raw))
    except ValueError:
        return 30
    return max(5, min(120, seconds))


AV_SCAN_TIMEOUT = _av_timeout()
AV_FAIL_OPEN = os.environ.get("RT_AV_FAIL_OPEN", "0").strip() == "1"
#-------------- End of the code ------------------------------


#-------------- Start Code for Friendly "form expired" page -----------------
# Shown when a form is sent without a valid security token (for example a page that was open for a very long time).
CSRF_FAILURE_VIEW = "tracker.views.csrf_failure"
#-------------- End of the code ------------------------------


#-------------- Start Code for Login, sessions and roles -----------------
# Login is enabled automatically when a database is configured (see AUTH_ENABLED above).
LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/login/"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
# The office portal runs over plain HTTP, so the cookies are not marked "Secure".
# Set RT_DEBUG=0 and use HTTPS if the portal is ever exposed outside the office.
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
]
# Wrong passwords: 5 tries per username + IP, then a 15 minute wait.
LOGIN_MAX_ATTEMPTS = 5
LOGIN_LOCK_MINUTES = 15
LOGIN_ATTEMPT_WINDOW_MINUTES = 15
# A session ends after this many hours, or sooner when the browser is closed.
# Change it without editing code:  set RT_SESSION_HOURS=12   (1 to 168)
def _session_hours():
    raw = os.environ.get("RT_SESSION_HOURS", "8").strip()
    try:
        hours = int(raw)
    except ValueError:
        return 8
    return hours if 1 <= hours <= 168 else 8


SESSION_COOKIE_AGE = _session_hours() * 60 * 60
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
#-------------- End of the code ------------------------------


#-------------- Start Code for Logging -----------------
# Errors and security warnings go to <data folder>/logs/portal.log (5 MB, 5 old files kept).
# The friendly error pages stay friendly; the technical detail is kept here.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "plain": {"format": "{asctime} {levelname} {name}: {message}", "style": "{"},
    },
    "handlers": {
        "file": {
            "class": "tracker.logging_utils.DataFolderFileHandler",
            "formatter": "plain",
            "maxBytes": 5 * 1024 * 1024,
            "backupCount": 5,
        },
        "console": {"class": "logging.StreamHandler", "formatter": "plain", "level": "WARNING"},
    },
    "root": {"handlers": ["file", "console"], "level": "WARNING"},
    "loggers": {
        "tracker": {"handlers": ["file", "console"], "level": "INFO", "propagate": False},
        "django.request": {"handlers": ["file", "console"], "level": "ERROR", "propagate": False},
    },
}
#-------------- End of the code ------------------------------
