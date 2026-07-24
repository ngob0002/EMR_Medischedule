# Auth + design update

## What changed

### Authentication & authorization (the load-bearing fix)
- `app/core/security.py` — PBKDF2 password hashing and HMAC-signed, expiring
  session tokens. Stdlib only, so nothing new to install. (Upgrade path:
  argon2id for hashing; Starlette SessionMiddleware if you'd rather not own
  the token format.)
- `app/core/deps.py` — `get_current_user`, `require_roles(...)` and
  `get_current_patient` dependencies, plus cookie helpers and the
  `AuthRequired` / `AccessDenied` exceptions.
- `app/modules/auth/` — staff sign in / sign out.
- Every clinical route now requires a real session:
  - chart → any clinical staff; **audit logs the actual user**, not a
    hardcoded id. Signing a note is limited to providers.
  - schedule → doctor/nurse/admin · billing, referrals, audit → admin
  - secure messages → clinical staff
  - video → the appointment's own patient, or staff (checked per appointment)
- Portal sessions are now **signed**. The old cookie held the raw patient id,
  so editing it impersonated any patient — that hole is closed.
- `role` is no longer a query parameter anywhere; it comes from the session.

### Config / DB
- `config.py` now actually reads `DATABASE_URL` from the environment, and
  `session.py` only passes the SQLite-only `check_same_thread` arg for SQLite,
  so the Postgres switch works.

### Design
- `app/static/css/app.css` — a shared "clinical instrument" design system
  (deep navy + one clinical-blue accent, hairline rules, identifiers set in a
  mono face with tabular figures). Base shell, auth pages, landing, and the
  chart view are restyled; other screens inherit it.

## Run it
```
pip install -r requirements.txt          # add: python-multipart if missing
python seed_users.py                     # creates demo staff (dev only)
uvicorn app.main:app --reload
```
Demo staff: admin@clinic.com / admin1234 · doctor@clinic.com / doctor1234 ·
nurse@clinic.com / nurse1234

## Still worth doing (from the review)
- Alembic instead of `create_all` + the hand-rolled migrate scripts.
- Verify the OHIP checksum against the Ministry spec (don't assume plain Luhn).
- Second factor on patient login (OHIP + DOB alone is weak).
- Delete `app_legacy/`, the bundled `.venv/`, and the root debug scripts;
  add `.gitignore`.
- Pin `requirements.txt` versions.
