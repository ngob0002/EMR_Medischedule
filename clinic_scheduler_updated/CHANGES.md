# Cross-clinic record sharing + boot fixes

## What changed

### The app couldn't actually start
- `.gitignore` had a bare `db/` pattern, which also matched `app/db/` — so
  `app/db/session.py` (the `Base`/`engine`/`SessionLocal`/`get_db` every
  module imports) was never committed. Re-added the module and narrowed the
  ignore rule so this can't happen again.
- `requirements.txt` was missing `jinja2`, needed by every templated route.
- `seed_users.py` didn't import `referral_models`, so `create_all` couldn't
  resolve the `patients.referring_provider_id` foreign key.

### Cross-clinic record sharing (patient-consented)
Ontario's provincial EMR push is about letting a patient's record follow
them between providers, with consent. This is the same idea scoped to what
this app can actually own: multiple clinics on one instance, sharing charts
by patient choice.

- `app/modules/clinic/models.py` — `Clinic`, a home clinic each user/patient
  belongs to (`User.clinic_id`, `Patient.home_clinic_id`, both nullable so
  existing single-clinic data keeps working unscoped).
- `app/modules/consent/` — `RecordAccessGrant` (pending/active/denied/revoked,
  with an expiry) and `resolve_chart_access()`, the single place that decides
  whether a chart is viewable: same clinic, or an active, unexpired grant.
- `chart/router.py` — `/chart/{id}` now gates on that decision. Outside your
  clinic with no grant, you get a "Request Access" screen instead of the
  chart; free-text `/chart/search` is scoped to your own clinic; a new
  `/chart/lookup-external?ohip=...` does an exact-match lookup across clinics
  (identity only, never chart contents) so staff can find a patient to
  request access to without browsing other clinics' rosters.
- `/consent/request/{patient_id}` creates the pending request; the patient
  decides from `/portal/sharing` (approve/deny pending requests, revoke
  access they already granted). Every step is audit-logged, including
  cross-clinic views (`VIEW_CHART_CROSS_CLINIC`) tagged with the grant that
  authorized them.
- `seed_users.py` now seeds two clinics and a cross-clinic demo patient so
  the whole flow — request → portal approval → cross-clinic chart view →
  revoke — is exercisable immediately after a fresh checkout.

### Auth + design (previous pass)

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
pip install -r requirements.txt
python seed_users.py                     # creates demo clinics/staff/patient (dev only)
uvicorn app.main:app --reload
```
Demo staff: admin@clinic.com / admin1234 · doctor@clinic.com / doctor1234 ·
nurse@clinic.com / nurse1234 (all at Riverside Family Health) ·
doctor2@clinic.com / doctor1234 (Lakeside Medical Centre, for testing
cross-clinic requests against the demo patient).
Demo patient portal login: OHIP 1234567897 / DOB 1988-04-12.

## Still worth doing (from the review)
- Alembic instead of `create_all` + the hand-rolled migrate scripts.
- Verify the OHIP checksum against the Ministry spec (don't assume plain Luhn).
- Second factor on patient login (OHIP + DOB alone is weak) — matters more
  now that a login also lets someone approve sharing their record.
- Notify the patient (email/SMS/portal badge) when a new access request
  lands, instead of relying on them to check `/portal/sharing`.
- Delete `app_legacy/`, the bundled `.venv/`, and the root debug scripts;
  add `.gitignore`.
- Pin `requirements.txt` versions.
