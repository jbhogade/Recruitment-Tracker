# ==========================================================================
# File : tracker/antivirus.py
# What : Optional antivirus scan of uploaded candidate documents.
#        Set RT_AV_SCAN_CMD to a command that accepts the file path as its
#        last argument (for example clamscan --no-summary). Exit code 0 =
#        clean, 1 (or a detection word in the output) = infected, anything
#        else / missing program / timeout = scanner error (refused unless
#        RT_AV_FAIL_OPEN=1). Empty RT_AV_SCAN_CMD = scanning is off.
# ==========================================================================

#-------------- Start Code for Imports and detection words -----------------
import logging
import os
import re
import shlex
import subprocess

from django.conf import settings

logger = logging.getLogger("tracker.antivirus")

DETECTION_WORDS = re.compile(
    r"\b(infected|virus(?:es)?|malware|trojan|worm|ransomware|eicar|threat\s+(?:found|detected))\b", re.I)
NEGATIVE_WORDS = re.compile(
    r"\b(?:no|0|zero|not)\s+(?:\w+\s+){0,2}(?:virus(?:es)?|malware|threats?|infected|infection)\b", re.I)
#-------------- End of the code ------------------------------


#-------------- Start Code for Scanner settings -----------------
def scanner_command():
    """The configured scanner command ('' when scanning is off)."""
    return str(getattr(settings, "AV_SCAN_CMD", "") or "").strip()


def timeout_seconds():
    """How long the scanner may run: 5 to 120 seconds (default 30)."""
    try:
        value = int(float(getattr(settings, "AV_SCAN_TIMEOUT", 30)))
    except (TypeError, ValueError):
        return 30
    return max(5, min(120, value))


def fail_open():
    """True when a scanner error lets the file through instead of refusing it."""
    return bool(getattr(settings, "AV_FAIL_OPEN", False))


def enabled():
    return bool(scanner_command())


def _parts(command=None):
    command = command if command is not None else scanner_command()
    if not command:
        return []
    try:
        parts = shlex.split(command, posix=(os.name != "nt"))
    except ValueError:
        parts = command.split()
    if os.name == "nt":                                  # shlex keeps quotes on Windows
        parts = [part[1:-1] if len(part) >= 2 and part[0] == part[-1] and part[0] in "\"'" else part for part in parts]
    return parts


def scanner_name():
    """Short name of the scanner program for the Settings page."""
    parts = _parts()
    if not parts:
        return ""
    first = parts[0]
    if "\\" in first:
        return first.replace("/", "\\").rsplit("\\", 1)[-1]
    return os.path.basename(first)


def state():
    """Read-only facts for the Settings page."""
    mine = scanner_command()
    limit = timeout_seconds()
    if not mine:
        text = "Off (set RT_AV_SCAN_CMD to turn it on)"
    else:
        tail = "scanner errors let the file through" if fail_open() else "scanner errors refuse the file"
        text = f"On - {scanner_name() or mine} (limit {limit} s; {tail})"
    return {"configured": bool(mine), "command": mine, "timeout": limit,
            "fail_open": fail_open(), "text": text}
#-------------- End of the code ------------------------------


#-------------- Start Code for Scanning one file -----------------
def _snippet(text, limit=160):
    """One short readable line from the scanner output (never the file content)."""
    line = re.sub(r"\s+", " ", str(text or "")).strip()
    return line[:limit]


def detects_threat(output):
    """True when the scanner output mentions a detection (ignores 'no threats found')."""
    cleaned = NEGATIVE_WORDS.sub(" ", str(output or ""))
    return bool(DETECTION_WORDS.search(cleaned))


def scan_file(path, display_name=""):
    """Scan one file on disk. Returns (status, detail):
    status = clean | infected | error | skipped (no scanner configured)."""
    parts = _parts()
    if not parts:
        return "skipped", "No antivirus scanner is set."
    limit = timeout_seconds()
    try:
        result = subprocess.run(parts + [str(path)], capture_output=True, text=True,
                                timeout=limit, check=False)
    except subprocess.TimeoutExpired:
        return "error", f"scanner took longer than {limit} seconds"
    except (OSError, ValueError):
        return "error", "scanner could not be started"
    output = _snippet((result.stdout or "") + " " + (result.stderr or ""))
    if result.returncode == 0:
        return "clean", ""
    if result.returncode == 1:
        return "infected", output or "infected"
    if detects_threat(output):
        return "infected", output or "infected"
    return "error", output or f"scanner exit code {result.returncode}"
#-------------- End of the code ------------------------------
