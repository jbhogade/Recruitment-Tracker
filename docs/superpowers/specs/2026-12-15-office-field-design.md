# Office / Location field

Date: 2026-12-15

## Problem

Candidates belong to one of the company offices (Solapur, Pune, Mumbai HO,
Virar), but the portal has no office field. HR cannot filter or report by office.

## Behaviour

- New optional candidate field `office` (Office / Location), maximum 50
  characters, placed after Department everywhere. Blank is allowed.
- Dropdown with the (+) button like Department; the shared list starts with
  Solapur, Pune, Mumbai HO and Virar. Duplicates in another spelling reuse the
  existing value.
- Add / Edit form: Office after Department; Add and Edit use the same rules.
- Candidates list: Office column after Department, Office filter, Office in the
  search text, sorting through the column heading, included in Export.
- Import / Export / Template: Office column after Department. Headings
  `Office`, `Location` and `Branch` are accepted; the value is optional.
- Reports: Office filter (like Department) and one **By office** grouping tab
  with the same columns, Total row, links and export.
- Master Lists: a separate **Offices** tab with add, rename, merge, delete,
  unused-only view, search, sort and candidate links.
- Candidate details / delete pages and the Activity trail show Office.
- Old JSON records / snapshots without `office` read as blank; old SQL rows get
  the column default. Demo data carries the four offices.
- Not included: Dashboard office bar / count, Interviews office filter, and a
  required rule for Office.

## Implementation

- `tracker/candidate_rules.py` -> `FILE_COLUMNS`, `HEADING_ALIASES`,
  `OPTION_FIELDS`, `clean_candidate`.
- `tracker/models.py` -> `Candidate.office`; migration `0006_candidate_office`.
- `tracker/data_store_sql.py` -> `CANDIDATE_FIELDS`, `_to_dict`.
- `tracker/data_store.py` -> `_from_file_format` default for old records.
- `tracker/dummy_data.py` -> office in the demo rows.
- `tracker/services.py` -> list column, filter, search, details.
- `tracker/views.py` -> `_FORM_KEYS`, Edit prefill.
- `tracker/import_export.py` -> instruction text for the new heading.
- `tracker/reports.py` -> Office filter and `office` grouping.
- `tracker/masters.py` -> `MASTER_LISTS["office"]`, new `offices` tab.
- `tracker/audit.py` -> field label.
- Templates: `candidate_form.html`, `candidates.html`,
  `candidates_import.html`, `reports.html`; Master Lists tabs are generic.
- Tests: `tests/run_checks.py` and `tests/db_checks.py` (rules, pages, list,
  files, masters, reports, JSON default, SQL round trip, audit label).

## Tests

- Blank office accepted; Office after Department in Export/Template/Import.
- List filter and report grouping count independently.
- Master Lists add / rename / merge / delete on Office.
- JSON old record and SQL candidate without office read as blank.
- Activity records an office edit with the old and new value.
- Full `python tests/run_checks.py` and pyflakes must pass.
