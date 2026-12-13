# User Profile and Full Name

Date: 2026-12-13
Status: implemented 2026-12-13

## Goal

Show each person's Full Name in the top bar, and give every signed-in person one Profile page for their name and password. Role stays Admin-only on the Users page.

## Decisions already made

- Top bar shows **Full Name** (link) + role chip. **Change password** is removed from the top bar. Sign out stays.
- Clicking the name opens **own Profile** at `/profile/`. No extra sidebar item.
- Profile fields: Full Name, change own password. **No role control.**
- Existing logins with a blank Full Name (and recovered Admins) **must** fill it before using the portal, same idea as forced password change.
- Admin **Users** add and edit **require** Full Name.
- Store Full Name on `UserProfile.full_name` (new column + migration). Not Django `first_name`.

## Data

- New field: `UserProfile.full_name` (`CharField`, max 80, blank allowed in the database so recovery / `initdb` still work).
- Migration: `0003_userprofile_full_name.py`.
- Blank means "not set". Display fallback is not used in the top bar once the person is past the forced Profile visit; the middleware blocks until a name is saved.
- `initdb`, `ensure_admin` / recovery, and `add_user` do not invent a Full Name.

## Top bar and sidebar

- Top bar: `{{ display_name }}` is an `<a href="/profile/">` plus the existing role chip. No Change password button.
- `display_name` = Full Name after it is set; during the forced Profile visit the page itself is `/profile/`, so the top bar may still show username until save.
- Sidebar note uses the same display name: `Signed in as {display_name} ({role label})`.
- Offline self-check (`AUTH_ENABLED` off): top bar has no user block, unchanged.

## Profile page (`/profile/`)

- Every signed-in role (Admin, Operator, Viewer). Anonymous -> login.
- Username shown, not editable.
- Full Name: required, stripped, 1-80 characters (Marathi / Hindi names allowed; empty after trim is refused).
- Password: current + new + new again. All blank = keep current password. If any password field is filled, all three are required and the existing password rules apply (current must match, new != current, min 8, Django validators).
- No role field, even for Admin.
- POST + CSRF. One-time notice on the same page after save.
- Forced visit (must change password **or** Full Name blank): a note at the top; other portal URLs redirect here until both are done. Sign out still works.
- `/password-change/` redirects to `/profile/` (keeps the recovery / first-sign-in flow on one page).

## Forced visit

- Extend `PasswordChangeMiddleware` (or rename in comments only): if `must_change_password` **or** `full_name` is blank, redirect to `/profile/` except `/profile/`, `/logout/`, `/static/`, `/favicon.ico`.
- Saving Full Name when it was blank, without a new password, is enough to clear the name block. `must_change_password` still requires a successful password change on this page (current + new + new again).
- After a recovered Admin sets name + new password: `must_change_password=False`, recovery file deleted, session kept (`update_session_auth_hash`).

## Users page (Admin)

- Add form: Full Name required (same rules as Profile).
- Edit form: Full Name required; username still not changed; role / Active / optional password reset unchanged.
- List column: Full Name (between Username and Role).
- Last-Admin / self-Off rules unchanged.

## Errors

- Empty Full Name: "Type the full name."
- Too long: "Use a name of up to 80 characters."
- Password messages stay as on today's change-password page.
- Typed Full Name stays on the form when validation fails. Password fields stay empty.

## Testing (`tests/db_checks.py` auth)

- Top bar after a named Admin signs in: Full Name, role chip, no "Change password" text; name links to `/profile/`.
- `/profile/` opens for Admin, Operator and Viewer; HTML has no role `<select>`.
- Saving Full Name works; blank Full Name is refused.
- A login with blank Full Name is sent to `/profile/` and cannot open Dashboard until a name is saved.
- A login with `must_change_password` is sent to `/profile/` (not `/password-change/`).
- Admin Users add without Full Name is refused; add with Full Name saves it.
- `/password-change/` redirects to `/profile/` when signed in.

## Out of scope

- Changing someone else's password from Profile (Users edit still can reset).
- Role on Profile.
- Sidebar "My Profile" item.
- Email / phone / photo.

## Files expected

- `tracker/models.py` + `tracker/migrations/0003_userprofile_full_name.py`
- `tracker/profile.py` (validate / save own profile) and/or helpers in `tracker/users.py`
- `tracker/views.py` / `tracker/urls.py` — `/profile/`
- `tracker/middleware.py` — blank name + password force `/profile/`
- `tracker/auth_views.py` — `/password-change/` redirects to `/profile/`
- `templates/tracker/profile.html`, `static/css/users.css` or `profile.css`
- `templates/partials/_topbar.html`, `_sidebar.html`
- `tracker/context_processors.py` — `display_name`
- Users templates: Full Name on list / add / edit
- `tests/db_checks.py`, `README.md`, `CLAUDE.md`, `CHANGELOG.md`
