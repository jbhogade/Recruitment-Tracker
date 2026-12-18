# Design: Optional virus scan hook for uploaded documents (2026-12-18)

## Goal

Let the office scan every uploaded candidate document with an antivirus
program (ClamAV, Windows Defender or any command-line scanner) without a new
Python dependency and without changing anything when no scanner is set.

## Behaviour

- `config/settings.py`:
  - `AV_SCAN_CMD` from `RT_AV_SCAN_CMD` (empty = scanning off)
  - `AV_SCAN_TIMEOUT` from `RT_AV_SCAN_TIMEOUT` seconds, default 30, clamped 5 to 120
  - `AV_FAIL_OPEN` from `RT_AV_FAIL_OPEN=1`, default off
- `tracker/antivirus.py`:
  - `scanner_command`, `timeout_seconds`, `fail_open`, `enabled`, `scanner_name`, `state`
  - `scan_file(path, display_name)` runs the command with the file path as the
    last argument: exit 0 clean, exit 1 (or a detection word in the output,
    ignoring "no viruses found") infected, any other exit code / missing tool /
    timeout = error
  - `detects_threat(output)` checks the output for detection words
- `tracker/documents.py`:
  - upload is first checked by the existing magic-byte / size rules
  - when scanning is on, the upload is written to `data/tmp/scan_<random>_<original name>`
    (keeps the original file name / extension for the scanner), scanned, and
    only moved into `data/documents/<Sr. No.>/` when clean
  - infected files are refused and the temporary file is deleted; scanner
    errors are refused unless `RT_AV_FAIL_OPEN=1`
  - `DocumentRefused` carries `status`, `detail` and `filename`
- `tracker/views.py`: `_save_documents` catches `DocumentRefused`, shows the
  reason as a normal one-time notice, records `document_infected` or
  `document_scan_error` in the Activity trail (no file content) and writes
  infected refusals to the portal log; other rows in the same upload still
  continue
- `tracker/system_info.py` / Settings page: System facts show whether scanning
  is on, the command and the timeout
- Default off: with no `RT_AV_SCAN_CMD`, upload behaves exactly as before and
  the existing self-check is unchanged
- Tests: `tests/fake_av.sh` (fake scanner) in `check_documents` and
  `tests/db_checks.py` `check_auth` covers clean / infected / error / timeout /
  fail-open / missing scanner / Add form / audit / portal log
