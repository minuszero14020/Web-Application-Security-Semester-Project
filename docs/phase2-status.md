# Phase 2 verification status

This page records completed checks against the team's local Docker Compose instance. All accounts and records are seeded synthetic data. The findings log links each finding to runnable API probes or local browser steps and captured evidence.

## Environment

- `docker compose up --build -d` completed successfully on 2026-12-05.
- `GET http://localhost:5000/api/health`: HTTP 200, `{"phase":"phase-1-vulnerable","status":"ok"}`.
- `GET http://localhost:3000/`: HTTP 200.
- Containers `clinic_db`, `clinic_api`, and `clinic_frontend` started; MySQL reported healthy.

## Smoke run performed

The reusable `scripts/smoke-test.ps1` run passed all 15 Phase 1 routes, covering registration, login/logout, profile GET/PUT, doctor search, appointment GET/POST/PATCH, record POST/GET, lab file POST/GET, and both admin GET routes. The original run is `docs/evidence/ENV-00/full-smoke.txt`; final rerun output is `docs/evidence/ENV-00/final-smoke.txt`.

## Vulnerability probes performed

- BOLA: patient_2 bearer token read record 1 belonging to patient_1; response included `internal_notes`.
- BFLA: patient token read `/api/admin/users`; response returned 5 users and `password_hash` fields.
- Mass assignment: patient profile update set `role=admin` successfully.
- CORS: API reflected `Origin: http://localhost:8000`; a separate-origin browser page read the authenticated profile and record `internal_notes` using credentials. Evidence is in `docs/evidence/F-10/`.
- Logout replay: previously issued patient token remained accepted after logout.
- Stored XSS: patient payload executed in doctor dashboard; local catcher received token and it was used in Stage 3 API calls. Screenshot and redacted capture are in `docs/evidence/CHAIN-00/`.
- Upload/path traversal: lab file upload and download succeeded; `?path=../config.py` returned the app config, including the development JWT secret.
- SQL injection: raw API UNION query returned six user rows with password hashes; request and response summary are in `docs/evidence/SQLI-07/api-union.json`.
- Rate limiting: 12 invalid login attempts all returned 401; none returned 429. Doctor B changed a doctor A appointment, and patient 2 moved an appointment directly to `RECORD_ISSUED`; see `docs/evidence/ENV-00/remaining-api-pocs.txt`.
- Chain: stored XSS executed in doctor dashboard, local catcher received the non-HttpOnly JWT, and the captured doctor token read cross-patient record data, traversed to config, and accessed admin endpoints. Evidence is in `docs/evidence/CHAIN-00/`.

## Specification note

Phase 1 suggests `?path=../../api/config.py` for traversal. In the running container, the upload directory is `/app/uploads` and the config file is `/app/config.py`, so the working relative path is `../config.py`; this was used in the captured proof.

## Publication status

A first Phase 2 commit is already on `vulnerable`; this final evidence/report update is being prepared for publication. The `v1.0-vulnerable` tag will be advanced to the final Phase 2 commit after this update is committed.

## Phase 3 handoff

Do not harden this branch. The hardened branch must address all 12 scoped issues: JWT strength and revocation/cookie flags; login throttling; BOLA ownership; doctor assignment; admin role gates; response-field minimization; parameterized doctor search; safe symptom rendering; CSRF defenses; CORS origin allowlist; safe file storage/type/path validation; and appointment state/role validation.
