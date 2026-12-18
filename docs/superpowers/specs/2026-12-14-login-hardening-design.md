# Login hardening: wrong-password lock + session timeout

Date: 2026-12-15

## Problem

The portal has logins and roles, but nothing slows down password guessing and a
signed-in browser stays open indefinitely. Both matter on shared office PCs.

## Behaviour (agreed)

- Wrong passwords are counted for one **username + IP address** pair.
- After **5** wrong tries the pair waits **15 minutes**. A correct password is
  refused during the wait with: "Too many wrong attempts. Try again in N minutes."
- Other usernames are not affected (no global lock, no account takeover by
  deliberately locking a known account).
- A successful sign-in deletes the counter. Counters older than the 15 minute
  window start again from zero; rows whose lock ended more than a day ago are
  removed on the next new counter.
- The sign-in page never says whether the username exists (same generic message).
- A session ends after **8 hours** (`RT_SESSION_HOURS`, 1-168) or when the
  browser is closed, whichever comes first.

## Data

New table `LoginAttempt` (migration `0004_loginattempt`):

| Field | Meaning |
|---|---|
| `key` (unique, 255) | lower-case `username|ip`; one row per pair |
| `username`, `ip` | the values that were tried (for support / cleanup) |
| `failures` | wrong tries in the current window |
| `first_failure_at` | start of the window |
| `locked_until` | null until locked; indexed for cleanup |

The table lives in SQL Server with the other tables, so a portal restart does
not reset the counters. With the JSON fallback (`RT_DB_ENGINE=none`) login is
off, so the table is unused.

## Failure handling

All counters are best-effort: a `DatabaseError` returns "not locked" instead of
showing a 500. If the database is down nobody can sign in anyway, and the
friendly database page explains the outage.

## Settings

- `LOGIN_MAX_ATTEMPTS = 5`, `LOGIN_LOCK_MINUTES = 15`,
  `LOGIN_ATTEMPT_WINDOW_MINUTES = 15` in `config/settings.py`.
- `SESSION_COOKIE_AGE = RT_SESSION_HOURS * 3600` (default 8, invalid values use 8).
- `SESSION_EXPIRE_AT_BROWSER_CLOSE = True`.

## Tests

`tests/db_checks.py` (temporary SQLite, `auth` mode): the 5th wrong password
shows the wait message and locks the pair; the correct password is refused while
locked; another account still signs in; after the lock ends the correct password
works; success clears the row. Also checks the session settings. The normal
self-check stays independent of the database.

## Not included

- No permanent account lock, no e-mail unlock, no CAPTCHA.
- No password history or forced rotation.
- No audit trail of failed attempts (later feature).
