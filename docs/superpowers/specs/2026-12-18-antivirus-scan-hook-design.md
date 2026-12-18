# Design: Virus scan hook for uploaded candidate documents (2026-12-18)

## Goal

Let the office use an antivirus scanner (for example Windows Defender or
ClamAV) on every uploaded candidate document, without adding a required
dependency or slowing the portal when no scanner is installed.

## How it works

- `tracker/antivirus.py` (new module) with:
  - `scanner_command()`: reads `RT_AV_SCAN_CMD` (default empty = off) and
    `RT_AV_SCAN_TIMEOUT` (seconds, default 30, clamped 5-120).
  - `scan_file(path, display_name)`: runs the command with the file path
    added as the last argument. Exit code 0 = clean. Exit code 1 or output
    containing a detection word = infected. Other exit codes / missing tool /
    timeout = `error` (upload refused with a clear reason, never silently
    accepted unless the admin sets `RT_AV_FAIL_OPEN=1`).
  - Results: `("clean"|"infected"|"error"|"skipped", detail_text)`.
- Hook point: `tracker/documents.py` `save_upload()` checks content first
  (existing magic-byte rules), writes the temporary file, runs `scan_file`
  when a scanner is configured, and refuses the file before it is attached
  to a candidate. Refusal messages appear in the normal one-time notice.
  Infected files are deleted from the temporary location, never kept.
- Settings page: read-only line showing scanner state (Off / command name /
  timeout), so an Admin can see whether scanning is on.
- Audit: a refused infected upload is recorded in the activity trail and the
  portal log (`tracker` logger, WARNING), without the file content.
- Default off: no scanner configured = behaviour exactly as today; existing
  checks do not depend on a scanner. Windows setup note in README shows an
  example `RT_AV_SCAN_CMD` wrapping Windows Defender (`MpCmdRun.exe
  -Scan -ScanType 3 -File`) and ClamAV (`clamscan --no-summary`).
- Tests (`check_documents` / `check_security`): a fake scanner script proves
  clean (exit 0), infected (exit 1), error (exit 2) and timeout branches,
  including that infected files never reach `data/documents/`.
