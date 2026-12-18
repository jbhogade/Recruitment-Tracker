# Database Indexes and Snapshot Restore Consistency

Date: 2026-12-18

## Problem

- Master Lists, option lookups and date-based queries filter on columns without
  indexes; the Activity page orders by `created_at` without an index.
- SQL Server restore (`tools/restore_backup.py` + `data_store.reset()` +
  `import_snapshot()`) loses dropdown extras and document rows, can lower the
  Sr. No. counter, does not ask for confirmation, and keeps document rows for
  candidates that no longer exist in the JSON fallback.

## Behaviour

- New indexes on `Candidate`: `education`, `department`, `office`, `position`,
  `source`, `interviewer`, `referred_by`, `interview_date`.
- New index on `AuditEntry.created_at`.
- Existing indexes stay unchanged.
- Snapshot format version 2 adds:
  - `next_sr_no`: next free Sr. No. from `Sequence` (never lowered).
  - `option_values`: every `OptionValue` row (`field`, `value`).
  - `documents`: every `Document` row (metadata only; files stay on disk).
  Version 1 snapshots remain readable.
- `data_store.restore_snapshot(doc)` (SQL mode): validates the snapshot first;
  then in one transaction replaces candidates, dropdown values, document rows
  and `Sequence`. A document row is restored only when its file exists under
  `data/documents/<6-digit Sr. No.>/`; missing files are counted and skipped,
  and no document file is ever deleted.
- `tools/restore_backup.py`:
  - SQL mode: shows what will be replaced and requires typing `YES`, then calls
    `restore_snapshot()` and reports restored candidates / options / documents
    and skipped documents.
  - JSON fallback: restores `candidates.json` from a daily copy as before,
    keeps `.damaged`, and removes `documents.json` rows whose candidate no
    longer exists.
- Not included: logins, settings, audit rows (use the SQL Server `.bak` for a
  full database restore). Document files are never moved or deleted.

## Implementation

- `tracker/models.py`, `tracker/migrations/0007_candidate_indexes.py`
- `tracker/data_store_sql.py` -> `export_snapshot`, `restore_snapshot`,
  `import_snapshot` sequence handling, option defaults for version 1
- `tracker/data_store.py` -> forward `restore_snapshot` to SQL store
- `tools/restore_backup.py` -> confirmation, v2 restore, JSON orphan cleanup
- `tests/db_checks.py`, `tests/run_checks.py`

## Tests

- Index names exist on the candidate/audit tables.
- Snapshot keeps the true next Sr. No. after deleting the highest record,
  dropdown extras and document rows.
- Restore is atomic: an invalid snapshot changes nothing.
- Missing document files are skipped and reported; present files restore.
- Version 1 snapshot still restores candidates.
- Tool: cancel without `YES`, restore with `YES`, JSON fallback cleans orphan
  document rows.
