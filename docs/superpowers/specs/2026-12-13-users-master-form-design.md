# Users master form

Date: 2026-12-13
Status: implemented 2026-12-13

## Goal

Give an Admin a web page to create and manage portal logins, so the HR team no longer needs `python manage.py add_user`.

## Decisions already made

- Own sidebar page named **Users** (not a Master Lists tab, not inside Settings).
- **Admin only** may open the page and create / change / deactivate accounts.
- Three roles, shown with both names:
  - **Admin** — main / higher user (everything, including Settings, delete, Users).
  - **Operator (HR)** — one level below Admin (day-to-day work; no delete, Settings, or Users).
  - **Viewer Only / Auditor** — every page read-only, including report download.
- Viewer access stays as today: all pages can be opened; nothing can be changed; Reports export / print stay allowed.
- No hidden or fixed-password default accounts. Admin recovery stays as already built.

## Stored values (compatibility)

Keep the database values `Admin`, `HR`, `Viewer`.

| Shown in the UI | Stored role | Same permissions as today |
|---|---|---|
| Admin | `Admin` | Admin |
| Operator (HR) | `HR` | HR |
| Viewer Only / Auditor | `Viewer` | Viewer |

Existing accounts keep working. `can_edit` stays Admin + HR. `is_admin` stays Admin only. Decorators keep using `"Admin"` / `"HR"`.

## Page

- Address: `/users/`
- Menu: sidebar item **Users**, Admin only, placed with Settings (after Reports).
- Operator and Viewer do not see the menu item. Direct URL returns 403.
- Layout: same full-width portal layout, dark / grey themes, no extra libraries.
- Comment-block convention on new Python / HTML / CSS / JS.

## What the page shows

**List** of every login (newest or username A-Z; username A-Z is enough):

- Username
- Role (display name)
- Active or Off
- Last sign-in (dash if never)
- Actions: Edit (Admin)

The signed-in Admin is marked so they can see which row is themselves.

**Add form** (same page, above or beside the list):

- Username (required, unique, letters / digits / `.` `_` `-`, max 150 as Django allows)
- Password and Password again (required on add; min 8, Django validators)
- Role (required): Admin / Operator (HR) / Viewer Only / Auditor
- Save creates the account, sets `must_change_password=True`, returns to `/users/` with a one-time notice.

**Edit** (`/users/<username>/edit/`):

- Username is shown and never changed.
- Role can be changed.
- Active / Off can be changed (uses Django `is_active`).
- Password and Password again: blank = keep current; both filled = reset and force a new password at next sign-in.
- Save returns to `/users/` with a notice.

No bulk actions. No email field (not used today). No self-registration.

## Safety rules

- The last **active** Admin cannot be switched Off, demoted, or left with no Admin.
- An Admin cannot switch **themselves** Off.
- An Admin may change their own role only if another active Admin remains.
- Delete of a login is not in v1 (Off is enough). Avoids fighting Admin recovery.
- New and reset passwords force `/password-change/` on next sign-in (`must_change_password`).
- Temporary recovery file `data/admin_recovery.txt` is unchanged and still excluded from backups.
- CSRF on every POST. `require_roles("Admin")` on every Users view.
- Username in the edit URL must be a real user or 404. No open redirects.

## Data flow

1. Admin opens `/users/`. View lists `User` + `UserProfile` (create a Viewer profile if a user is missing one).
2. Add POST: validate username / passwords / role -> `User.objects.create_user` + profile role + `must_change_password=True` -> notice redirect.
3. Edit POST: load user -> apply role / active / optional password -> same last-Admin checks -> notice redirect.
4. Sign-in, roles, and recovery keep using `tracker.access`, `UserProfile.role`, and `tracker.recovery`.

## Errors shown on the form

- Username empty, already taken, or invalid characters.
- Passwords blank on add, do not match, too short, or same as current on reset.
- Role not one of the three.
- “This is the last active Admin, so the role / Active flag was not changed.”
- “You cannot switch your own account off.”

Typed values stay on the form when validation fails.

## Testing (`tests/db_checks.py` auth)

- Admin can open `/users/`; Operator and Viewer get 403; anonymous goes to login.
- Admin can create Operator (HR) and Viewer Only / Auditor; new user must change password.
- Operator cannot open Users or POST create.
- Last active Admin cannot be switched Off or demoted.
- Admin cannot switch themselves Off.
- Role labels appear as Admin, Operator (HR), Viewer Only / Auditor.
- Existing HR / Viewer permissions still hold after the label change.

## Out of scope

- User-management on Master Lists or Settings.
- Deleting accounts from the page.
- Email, phone, department on the login.
- Operator creating other users.
- Changing stored role values from `HR` / `Viewer`.
- Audit trail of who changed which login.

## Files expected

- `tracker/users.py` — list / add / edit helpers
- `tracker/views.py` + `tracker/urls.py` — `/users/` and `/users/<username>/edit/`
- `templates/tracker/users.html`, `templates/tracker/user_form.html` (edit)
- `static/css/users.css` (and a little JS only if the page needs it)
- `templates/partials/_sidebar.html` — Users link, Admin only
- `tracker/access.py` / templates — display labels only
- `tests/db_checks.py` — auth checks above
- `README.md`, `CLAUDE.md`, `CHANGELOG.md`
