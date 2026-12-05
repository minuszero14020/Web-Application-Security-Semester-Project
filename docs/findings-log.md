# Phase 2 Findings Log (vulnerable branch)

Scope is the team's local Docker Compose clinic portal with seeded synthetic data. Start the stack with `docker compose up --build -d`, then run the API probes with `pwsh -File scripts/poc-api.ps1`; the captured output is `docs/evidence/ENV-00/poc-api.txt`. For the browser steps, start the local-only helper with `python docs/evidence/CHAIN-00/local_catcher.py`, sign in at `http://localhost:3000/` using the named seeded account, then open the specified helper page. No real patient data or third-party systems are involved.

## F-01 — Weak JWT secret, readable cookie, replay after logout

- **ID & Title:** F-01 — Weak JWT secret, readable cookie, replay after logout
- **STRIDE category / §6.3-§6.4 category:** Spoofing, Repudiation
- **Location:** `api/config.py:Config.JWT_SECRET`; `api/auth.py:issue_jwt`, `token_required`, `login`, `logout`; tables: `users`
- **Reproduction steps:** 1. Run `pwsh -File scripts/poc-api.ps1`. 2. Observe the two `[F-01]` lines confirming weak-key forgery and token acceptance after logout.
- **Evidence:** `docs/evidence/ENV-00/poc-api.txt`, `docs/evidence/F-01/forged-jwt-proof.txt`, and the redacted cookie handoff in `docs/evidence/CHAIN-00/`.
- **Impact:** Session replay and potential forgery expose/modify PHI and account privileges.
- **Design rationale:** Intentionally preserves Phase 1 gap #1 to demonstrate the §6.3 Authentication/Session/JWT category and STRIDE Spoofing/Repudiation in the build-exploit-harden assignment.
- **Planned Phase 3 remediation:** Use a strong environment-managed key, HttpOnly/Secure/SameSite cookies, and server-side token revocation.

## F-02 — Login has no rate limiting

- **ID & Title:** F-02 — Login has no rate limiting
- **STRIDE category / §6.3-§6.4 category:** Spoofing, Denial of Service
- **Location:** `api/auth.py:login`, `POST /api/auth/login`; routes: `POST /api/auth/login`; tables: `users`, `audit_logs`
- **Reproduction steps:** 1. Run `pwsh -File scripts/poc-api.ps1`. 2. Observe the `[F-02]` line: twelve HTTP 401 results and no 429.
- **Evidence:** `docs/evidence/ENV-00/poc-api.txt`.
- **Impact:** Enables password guessing and authentication load; failed attempts add audit events.
- **Design rationale:** Intentionally preserves Phase 1 gap #2 to demonstrate the §6.3 rate-limiting requirement and STRIDE Spoofing/Denial of Service.
- **Planned Phase 3 remediation:** Apply per-IP and per-account throttling with lockout/backoff.

## F-03 — Patient can read another patient's records/files (BOLA)

- **ID & Title:** F-03 — Patient can read another patient's records/files
- **STRIDE category / §6.3-§6.4 category:** Information Disclosure
- **Location:** `api/routes_records.py:get_record`, `download_lab_file`; `api/routes_appointments.py:list_appointments`; routes: `GET /api/records/<id>`, `GET /api/files/<id>`, `GET /api/appointments`; tables: `medical_records`, `lab_files`, `appointments`
- **Reproduction steps:** 1. Run `pwsh -File scripts/poc-api.ps1`. 2. Observe `[F-03]` confirms patient 2 receives record 1 for patient 1 and file 1 with HTTP 200.
- **Evidence:** `docs/evidence/ENV-00/poc-api.txt` and `docs/evidence/CHAIN-00/stage3-api.txt`.
- **Impact:** Cross-patient PHI and lab documents are disclosed.
- **Design rationale:** Intentionally preserves Phase 1 gap #3 to demonstrate the §6.3 horizontal BOLA/IDOR category and STRIDE Information Disclosure.
- **Planned Phase 3 remediation:** Enforce patient ownership and assigned-care relationships on every object read.

## F-04 — Missing doctor-patient assignment checks

- **ID & Title:** F-04 — Missing doctor-patient assignment checks
- **STRIDE category / §6.3-§6.4 category:** Information Disclosure, Tampering, Elevation of Privilege
- **Location:** `api/routes_appointments.py:list_appointments`, `update_appointment_status`; `api/routes_records.py:create_record`, `get_record`, `upload_lab_file`; routes: `GET /api/appointments`, `PATCH /api/appointments/<id>/status`, `POST /api/records`, `GET /api/records/<id>`, `POST /api/records/<id>/files`; tables: `users`, `appointments`, `medical_records`, `lab_files`
- **Reproduction steps:** 1. Run `pwsh -File scripts/poc-api.ps1`. 2. Observe `[F-04]` confirms doctor B changed an appointment created for doctor A.
- **Evidence:** `docs/evidence/ENV-00/poc-api.txt`.
- **Impact:** A doctor can access or alter records outside their assigned care relationship.
- **Design rationale:** Intentionally preserves Phase 1 gap #4, the Phase 0 care-role boundary, and CP5 Logic #1 to demonstrate missing doctor-patient contextual authorization (STRIDE Information Disclosure/Tampering/Elevation of Privilege).
- **Planned Phase 3 remediation:** Require appointment doctor ID to match the authenticated doctor for each operation.

## F-05 — Admin routes lack function-level authorization

- **ID & Title:** F-05 — Admin routes lack function-level authorization
- **STRIDE category / §6.3-§6.4 category:** Elevation of Privilege, Information Disclosure
- **Location:** `api/routes_admin.py:list_all_users`, `list_audit_logs`; routes: `GET /api/admin/users`, `GET /api/admin/audit-logs`; tables: `users`, `audit_logs`
- **Reproduction steps:** 1. Run `pwsh -File scripts/poc-api.ps1`. 2. Observe `[F-05]` confirms patient 2 read both admin endpoints.
- **Evidence:** `docs/evidence/ENV-00/poc-api.txt` and `docs/evidence/CHAIN-00/stage3-api.txt`.
- **Impact:** Any authenticated user can enumerate users and inspect forensic/audit history.
- **Design rationale:** Intentionally preserves Phase 1 gap #5 to demonstrate the §6.3 vertical BFLA category and STRIDE Elevation of Privilege/Information Disclosure.
- **Planned Phase 3 remediation:** Require the admin role and audit administrative reads.

## F-06 — Excessive data exposure and mass assignment

- **ID & Title:** F-06 — Excessive data exposure and mass assignment
- **STRIDE category / §6.3-§6.4 category:** Elevation of Privilege, Information Disclosure
- **Location:** `api/routes_users.py:get_my_profile`, `update_my_profile`; `api/auth.py:login`; `api/routes_records.py:get_record`; `api/routes_admin.py:list_all_users`; routes: `GET/PUT /api/users/me`, `POST /api/auth/login`, `GET /api/records/<id>`, `GET /api/admin/users`; tables: `users`, `medical_records`
- **Reproduction steps:** 1. Run `pwsh -File scripts/poc-api.ps1`. 2. Observe `[F-06]` confirms the role changes to admin and the profile includes `password_hash`; the script restores the seeded patient role afterward.
- **Evidence:** `docs/evidence/ENV-00/poc-api.txt` and `docs/evidence/CHAIN-00/stage3-api.txt`.
- **Impact:** Privilege escalation and disclosure of password hashes/private clinical notes.
- **Design rationale:** Intentionally preserves Phase 1 gap #6 to demonstrate the §6.3 mass-assignment/excessive-data-exposure category and STRIDE Elevation of Privilege/Information Disclosure.
- **Planned Phase 3 remediation:** Allowlist ordinary profile fields and return role-specific response DTOs without secrets/internal notes.

## F-07 — SQL injection in doctor search

- **ID & Title:** F-07 — SQL injection in doctor search
- **STRIDE category / §6.3-§6.4 category:** Information Disclosure
- **Location:** `api/routes_users.py:search_doctors`; route: `GET /api/doctors?q=`; table: `users`
- **Reproduction steps:** 1. Run `pwsh -File scripts/poc-api.ps1`. 2. Observe `[F-07]` confirms the raw API UNION returned user rows and password hashes.
- **Evidence:** `docs/evidence/ENV-00/poc-api.txt` and `docs/evidence/SQLI-07/api-union.json`.
- **Impact:** Attacker can extract account data and password hashes from the users table.
- **Design rationale:** Intentionally preserves Phase 1 gap #7 to demonstrate the §6.3 data-store injection category and STRIDE Information Disclosure.
- **Planned Phase 3 remediation:** Bind the search pattern as a parameterized SQL value.

## F-08 — Stored XSS through appointment symptoms

- **ID & Title:** F-08 — Stored XSS through appointment symptoms
- **STRIDE category / §6.3-§6.4 category:** Spoofing, Tampering, Information Disclosure
- **Location:** `api/routes_appointments.py:create_appointment`; `frontend/dashboard.html:loadAppointments`; route: `POST /api/appointments`; table: `appointments`
- **Reproduction steps:** 1. Start `python docs/evidence/CHAIN-00/local_catcher.py`. 2. Run `pwsh -File scripts/poc-api.ps1` to store the XSS payload. 3. Sign in at `http://localhost:3000/` as `doctor_a` and refresh appointments. 4. Confirm the redacted receipt in `docs/evidence/CHAIN-00/cookie-capture.txt`. 5. Run `pwsh -File scripts/poc-chain.ps1` to use the locally captured cookie for Stage 3.
- **Evidence:** `docs/evidence/ENV-00/poc-api.txt`, `docs/evidence/CHAIN-00/doctor-dashboard-xss.jpg`, and the redacted local handoff in `docs/evidence/CHAIN-00/cookie-capture.txt`.
- **Impact:** Script runs in the clinic dashboard origin and can read the non-HttpOnly session cookie.
- **Design rationale:** Intentionally preserves Phase 1 gap #8 to demonstrate the §6.3 stored-XSS category and the browser/API trust-boundary issue (STRIDE Spoofing/Tampering/Information Disclosure).
- **Planned Phase 3 remediation:** Render symptoms as text (`textContent`) and apply context-appropriate encoding.

## F-09 — CSRF on cookie-authenticated profile updates

- **ID & Title:** F-09 — CSRF on cookie-authenticated profile updates
- **STRIDE category / §6.3-§6.4 category:** Tampering, Elevation of Privilege
- **Location:** `api/routes_users.py:update_my_profile`; route: `PUT /api/users/me`; table: `users`
- **Reproduction steps:** 1. Start `python docs/evidence/CHAIN-00/local_catcher.py`. 2. Sign in at `http://localhost:3000/` as `doctor_a`. 3. Open `http://localhost:8000/csrf` from the separate local origin. 4. Observe HTTP 200 and the profile phone change to `csrf-proof`.
- **Evidence:** `docs/evidence/F-09/csrf-proof.txt` and `docs/evidence/F-09/csrf-cross-origin.jpg`.
- **Impact:** A victim browser can be induced to modify its authenticated profile or role.
- **Design rationale:** Intentionally preserves Phase 1 gap #9 to demonstrate the §6.3 CSRF category for cookie sessions and STRIDE Tampering/Elevation of Privilege.
- **Planned Phase 3 remediation:** Add CSRF tokens and strict SameSite cookie policy.

## F-10 — Credentialed CORS reflects arbitrary origins

- **ID & Title:** F-10 — Credentialed CORS reflects arbitrary origins
- **STRIDE category / §6.3-§6.4 category:** Information Disclosure, Tampering
- **Location:** `api/app.py:apply_cors_headers`; routes: `GET /api/users/me`, `GET /api/records/1`, all `/api/*` routes; tables: `users`, `medical_records`
- **Reproduction steps:** 1. Start `python docs/evidence/CHAIN-00/local_catcher.py`. 2. Sign in at `http://localhost:3000/` as `doctor_a`. 3. Open `http://localhost:8000/cors` from the separate local origin. 4. Observe HTTP 200 responses and the profile fields plus record `internal_notes` rendered on that page.
- **Evidence:** `docs/evidence/F-10/cors-proof.txt` and `docs/evidence/F-10/cors-cross-origin.png`.
- **Impact:** An untrusted origin can read authenticated account data and clinical PHI, including `medical_records.internal_notes`.
- **Design rationale:** Demonstrates CP7's interdependent cookie/CORS trust boundary and the §6.3 Information Disclosure gap.
- **Planned Phase 3 remediation:** Allow only the intended frontend origin and required methods/headers.

## F-11 — Unrestricted upload and path traversal

- **ID & Title:** F-11 — Unrestricted upload and path traversal
- **STRIDE category / §6.3-§6.4 category:** Tampering, Information Disclosure
- **Location:** `api/routes_records.py:upload_lab_file`, `download_lab_file`; routes: `POST /api/records/<record_id>/files`, `GET /api/files/<id>?path=`; tables: `lab_files`; storage: `api/uploads/`
- **Reproduction steps:** 1. Run `pwsh -File scripts/poc-api.ps1`. 2. Observe `[F-11]` confirms an HTML upload and successful read of `config.py` through traversal.
- **Evidence:** Upload/download/path traversal returned 201/200/200 in live API probes; traversal read is also confirmed in `docs/evidence/CHAIN-00/stage3-api.txt`.
- **Impact:** Arbitrary file placement can compromise the lab-file vault; traversal discloses server configuration, including the JWT signing secret.
- **Design rationale:** Intentionally preserves Phase 1 gap #11 to demonstrate the §6.3 file-upload/path-traversal category and STRIDE Tampering/Information Disclosure.
- **Planned Phase 3 remediation:** Store under generated names, validate type/size, and enforce real-path containment.

## F-12 — No workflow state-machine enforcement

- **ID & Title:** F-12 — No workflow state-machine enforcement
- **STRIDE category / §6.3-§6.4 category:** Tampering, Elevation of Privilege
- **Location:** `api/routes_appointments.py:update_appointment_status`; `api/routes_records.py:create_record`; routes: `PATCH /api/appointments/<id>/status`, `POST /api/records`; tables: `appointments`, `medical_records`
- **Reproduction steps:** 1. Run `pwsh -File scripts/poc-api.ps1`. 2. Observe `[F-12]` confirms patient 2 directly moved a fresh appointment to `RECORD_ISSUED`.
- **Evidence:** `docs/evidence/ENV-00/poc-api.txt`.
- **Impact:** Allows unauthorized clinical state changes and records without the intended visit workflow.
- **Design rationale:** Intentionally preserves Phase 1 gap #12 and CP5 Logic #2 to demonstrate the workflow-state bypass requirement and STRIDE Tampering/Elevation of Privilege.
- **Planned Phase 3 remediation:** Enforce role-authorized transitions and require a completed appointment before record issuance.
