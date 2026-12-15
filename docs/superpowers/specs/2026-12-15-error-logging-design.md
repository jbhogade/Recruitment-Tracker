# Error and security logging

Date: 2026-12-15

## Problem

With `RT_DEBUG=0` the portal shows friendly error pages, but nothing keeps the
technical detail. A failed sign-in or a 500 cannot be looked at afterwards.

## Behaviour

- One rotating log file: `<data folder>/logs/portal.log` (5 MB, 5 old files kept).
  With `RT_DATA_DIR` set, it lives in that folder; the self-check writes to its
  temporary folder, never to real data.
- Warnings and errors from every logger go to the file. `tracker` also logs at
  INFO (signed in, wrong password, locked). `django.request` logs errors.
- The console still shows warnings (useful for the developer with `runserver`).
- Sign-in lines contain the username and IP address, never the password.
- The log does not break the page: a write problem is handled by the logging
  module (no 500).

## Implementation

- `tracker/logging_utils.py` -> `DataFolderFileHandler`, a `RotatingFileHandler`
  whose file address follows `settings.DATA_DIR` at write time (important for
  tests and for `RT_DATA_DIR`).
- `LOGGING` in `config/settings.py`.
- `tracker/auth_views.py` logs signed-in, wrong password, locked and blocked.

## Tests

- `tests/run_checks.py` (security): a warning lands in `TEMP/logs/portal.log`.
- `tests/db_checks.py` (auth): a wrong password is written to the temporary log.

## Not included

- No log viewer page, no log export, no alert e-mails.
- No logging of candidate field values (only technical errors and sign-in events).
