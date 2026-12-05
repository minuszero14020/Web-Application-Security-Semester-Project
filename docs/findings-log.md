# Phase 2 Findings Log (vulnerable branch)

Scope is the team's local Docker Compose clinic portal with seeded synthetic data. Evidence records are in `docs/evidence/`. Findings with reproduced behavior are marked **Verified**; others remain **Code-reviewed / PoC pending**. No real patient data or third-party systems are involved.

## F-01 — Weak JWT secret, readable cookie, replay after logout

- **ID & Title:** F-01 — Weak JWT secret, readable cookie, replay after logout
- **STRIDE category / §6.3-§6.4 category:** Spoofing, Repudiation
- **Location:** `api/config.py:Config.JWT_SECRET`; `api/auth.py:issue_jwt`, `token_required`, `login`, `logout`; tables: `users`
- **Reproduction steps:** 1. Run `docker exec clinic_api python -c 'import jwt,time; print(jwt.encode({"user_id":1,"username":"admin","role":"admin","exp":int(time.time())+3600},"clinic_dev_key",algorithm="HS256"))'` and store the printed token. 2. GET `/api/users/me` with `Authorization: Bearer <token>`. 3. Observe identity `admin`. Replay after logout is also shown in `docs/evidence/ENV-00/authz-session-cors.txt`.
- **Evidence:** Forged-token verification in `docs/evidence/F-01/forged-jwt-proof.txt`; replay and cookie handoff in `docs/evidence/CHAIN-00/` (token redacted).
- **Impact:** Session replay and potential forgery expose/modify PHI and account privileges.
- **Design rationale:** Demonstrates session lifecycle and signing-key weaknesses in the Phase 1 STRIDE model.
- **Planned Phase 3 remediation:** Use a strong environment-managed key, HttpOnly/Secure/SameSite cookies, and server-side token revocation.

## F-02 — Login has no rate limiting

- **ID & Title:** F-02 — Login has no rate limiting
- **STRIDE category / §6.3-§6.4 category:** Spoofing, Denial of Service
- **Location:** `api/auth.py:login`, `POST /api/auth/login`; tables: `users`, `audit_logs`
- **Reproduction steps:** 1. Send 12 invalid POST requests to `/api/auth/login`. 2. Observe all 12 return HTTP 401 and none return HTTP 429 or lockout.
- **Evidence:** `docs/evidence/ENV-00/remaining-api-pocs.txt`.
- **Impact:** Enables password guessing and authentication load; failed attempts add audit events.
- **Design rationale:** Models the Phase 1 missing rate-limit control.
- **Planned Phase 3 remediation:** Apply per-IP and per-account throttling with lockout/backoff.

## F-03 — Patient can read another patient's records/files (BOLA)

- **ID & Title:** F-03 — Patient can read another patient's records/files
- **STRIDE category / §6.3-§6.4 category:** Information Disclosure
- **Location:** `api/routes_records.py:get_record`, `download_lab_file`; `api/routes_appointments.py:list_appointments`; tables: `medical_records`, `lab_files`, `appointments`
- **Reproduction steps:** 1. Login as `patient_2`. 2. GET `/api/records/1` with its bearer token. 3. GET `/api/files/1` with the same token. 4. Observe record 1 belongs to patient 1 and is returned.
- **Evidence:** Raw API check recorded in `docs/phase2-status.md`; expanded chain in `docs/evidence/CHAIN-00/stage3-api.txt`.
- **Impact:** Cross-patient PHI and lab documents are disclosed.
- **Design rationale:** Demonstrates horizontal authorization failure from §6.3.
- **Planned Phase 3 remediation:** Enforce patient ownership and assigned-care relationships on every object read.

## F-04 — Missing doctor-patient assignment checks

- **ID & Title:** F-04 — Missing doctor-patient assignment checks
- **STRIDE category / §6.3-§6.4 category:** Information Disclosure, Tampering, Elevation of Privilege
- **Location:** `api/routes_appointments.py:list_appointments`, `update_appointment_status`; `api/routes_records.py:create_record`, `get_record`, `upload_lab_file`; tables: `users`, `appointments`, `medical_records`, `lab_files`
- **Reproduction steps:** 1. Login as `doctor_b`. 2. PATCH `/api/appointments/10/status` with `{"status":"CONFIRMED"}`. 3. Observe appointment 10 assigned to doctor A is changed.
- **Evidence:** `docs/evidence/ENV-00/remaining-api-pocs.txt`.
- **Impact:** A doctor can access or alter records outside their assigned care relationship.
- **Design rationale:** Models the Phase 0 role boundary and Phase 1 assignment gap.
- **Planned Phase 3 remediation:** Require appointment doctor ID to match the authenticated doctor for each operation.

## F-05 — Admin routes lack function-level authorization

- **ID & Title:** F-05 — Admin routes lack function-level authorization
- **STRIDE category / §6.3-§6.4 category:** Elevation of Privilege, Information Disclosure
- **Location:** `api/routes_admin.py:list_all_users`, `list_audit_logs`; `GET /api/admin/users`, `/api/admin/audit-logs`; tables: `users`, `audit_logs`
- **Reproduction steps:** 1. Login as `patient_2`. 2. GET both admin routes using the patient bearer token. 3. Both return HTTP 200.
- **Evidence:** Result summarized in `docs/phase2-status.md`; chain confirms admin routes accepted the captured doctor token in `docs/evidence/CHAIN-00/stage3-api.txt`.
- **Impact:** Any authenticated user can enumerate users and inspect forensic/audit history.
- **Design rationale:** Demonstrates vertical access-control failure.
- **Planned Phase 3 remediation:** Require the admin role and audit administrative reads.

## F-06 — Excessive data exposure and mass assignment

- **ID & Title:** F-06 — Excessive data exposure and mass assignment
- **STRIDE category / §6.3-§6.4 category:** Elevation of Privilege, Information Disclosure
- **Location:** `api/routes_users.py:get_my_profile`, `update_my_profile`; `api/auth.py:login`; `api/routes_records.py:get_record`; `api/routes_admin.py:list_all_users`; tables: `users`, `medical_records`
- **Reproduction steps:** 1. Login as a patient. 2. PUT `/api/users/me` with `{"role":"admin"}`. 3. Observe role changes. 4. GET profile/login response and observe `password_hash`; GET `/api/records/1` and observe `internal_notes`.
- **Evidence:** Role change and sensitive-field exposure confirmed; see `docs/phase2-status.md` and `docs/evidence/CHAIN-00/stage3-api.txt`.
- **Impact:** Privilege escalation and disclosure of password hashes/private clinical notes.
- **Design rationale:** Demonstrates unsafe binding and response projection gaps.
- **Planned Phase 3 remediation:** Allowlist ordinary profile fields and return role-specific response DTOs without secrets/internal notes.

## F-07 — SQL injection in doctor search

- **ID & Title:** F-07 — SQL injection in doctor search
- **STRIDE category / §6.3-§6.4 category:** Information Disclosure
- **Location:** `api/routes_users.py:search_doctors`, `GET /api/doctors?q=`; table: `users`
- **Reproduction steps:** 1. Send a raw GET with `q=x%25%27%29%20UNION%20SELECT%20id%2Cusername%2Cpassword_hash%2Cemail%2Crole%2Cphone%20FROM%20users%20--%20`. 2. Observe HTTP 200 and six rows, including seeded password hashes in `full_name`.
- **Evidence:** `docs/evidence/SQLI-07/api-union.json`.
- **Impact:** Attacker can extract account data and password hashes from the users table.
- **Design rationale:** Demonstrates injection through raw string interpolation.
- **Planned Phase 3 remediation:** Bind the search pattern as a parameterized SQL value.

## F-08 — Stored XSS through appointment symptoms

- **ID & Title:** F-08 — Stored XSS through appointment symptoms
- **STRIDE category / §6.3-§6.4 category:** Spoofing, Tampering, Information Disclosure
- **Location:** `api/routes_appointments.py:create_appointment`; `frontend/dashboard.html:loadAppointments`; table: `appointments`
- **Reproduction steps:** 1. As patient 1, POST `/api/appointments` with an `<img src=x onerror=...>` symptom payload. 2. Sign in to the dashboard as doctor A. 3. Refresh appointments. 4. Observe the JavaScript alert and network handoff to the local catcher.
- **Evidence:** Browser screenshot was captured in this task; local handoff and redacted cookie receipt are in `docs/evidence/CHAIN-00/cookie-capture.txt`.
- **Impact:** Script runs in the clinic dashboard origin and can read the non-HttpOnly session cookie.
- **Design rationale:** Demonstrates stored XSS crossing the patient-to-clinician trust boundary.
- **Planned Phase 3 remediation:** Render symptoms as text (`textContent`) and apply context-appropriate encoding.

## F-09 — CSRF on cookie-authenticated profile updates

- **ID & Title:** F-09 — CSRF on cookie-authenticated profile updates
- **STRIDE category / §6.3-§6.4 category:** Tampering, Elevation of Privilege
- **Location:** `api/routes_users.py:update_my_profile`; `PUT /api/users/me`; table: `users`
- **Reproduction steps:** 1. Login in a browser to set `auth_token`. 2. From a different origin, submit a credentialed PUT changing the victim profile. 3. Observe profile mutation. Cross-origin browser PoC pending.
- **Evidence:** `docs/evidence/F-09/csrf-proof.txt` and `docs/evidence/F-09/csrf-cross-origin.jpg`.
- **Impact:** A victim browser can be induced to modify its authenticated profile or role.
- **Design rationale:** Models missing CSRF protection for cookie sessions.
- **Planned Phase 3 remediation:** Add CSRF tokens and strict SameSite cookie policy.

## F-10 — Credentialed CORS reflects arbitrary origins

- **ID & Title:** F-10 — Credentialed CORS reflects arbitrary origins
- **STRIDE category / §6.3-§6.4 category:** Information Disclosure, Tampering
- **Location:** `api/app.py:apply_cors_headers`; all API routes
- **Reproduction steps:** 1. Sign in to the portal in a browser as a seeded user. 2. Visit `http://localhost:8000/cors`. 3. Observe the separate-origin page reads the authenticated `/api/users/me` response through `fetch(..., {credentials: "include"})`.
- **Evidence:** `docs/evidence/F-10/cors-proof.txt` and `docs/evidence/F-10/cors-cross-origin.jpg`.
- **Impact:** A hostile origin can read credentialed API responses when a victim visits it.
- **Design rationale:** Demonstrates trust-boundary failure between frontend and API origins.
- **Planned Phase 3 remediation:** Allow only the intended frontend origin and required methods/headers.

## F-11 — Unrestricted upload and path traversal

- **ID & Title:** F-11 — Unrestricted upload and path traversal
- **STRIDE category / §6.3-§6.4 category:** Tampering, Information Disclosure
- **Location:** `api/routes_records.py:upload_lab_file`, `download_lab_file`; tables: `lab_files`; storage: `api/uploads/`
- **Reproduction steps:** 1. Upload an arbitrary named file to `/api/records/1/files`. 2. GET `/api/files/1?path=../config.py`. 3. Observe HTTP 200 and the application configuration content.
- **Evidence:** Upload/download/path traversal returned 201/200/200 in live API probes; traversal read is also confirmed in `docs/evidence/CHAIN-00/stage3-api.txt`.
- **Impact:** Arbitrary file placement and server-file disclosure, including the JWT signing secret.
- **Design rationale:** Demonstrates unsafe file metadata and path resolution.
- **Planned Phase 3 remediation:** Store under generated names, validate type/size, and enforce real-path containment.

## F-12 — No workflow state-machine enforcement

- **ID & Title:** F-12 — No workflow state-machine enforcement
- **STRIDE category / §6.3-§6.4 category:** Tampering, Elevation of Privilege
- **Location:** `api/routes_appointments.py:update_appointment_status`; `api/routes_records.py:create_record`; tables: `appointments`, `medical_records`
- **Reproduction steps:** 1. Login as patient 2. 2. PATCH `/api/appointments/3/status` with `{"status":"RECORD_ISSUED"}`. 3. Observe the direct transition succeeds.
- **Evidence:** `docs/evidence/ENV-00/remaining-api-pocs.txt`.
- **Impact:** Allows unauthorized clinical state changes and records without the intended visit workflow.
- **Design rationale:** Demonstrates business-logic state-machine failure.
- **Planned Phase 3 remediation:** Enforce role-authorized transitions and require a completed appointment before record issuance.
