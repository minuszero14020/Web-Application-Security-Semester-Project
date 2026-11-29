# Phase 1 Attack-Surface & Threat-Model Document

**Project:** Clinic Appointment & Lab Records Portal (`CY-351` Web Application Security – Fall 2026)  
**Branch:** `vulnerable` (Phase 1 Baseline Skeleton)  
**Author / Team Lead:** Muhammad Daud (231255) — Team: Muhammad Bilal Mustafa (231251), Muhammad Arham (231297)  
**Institution:** National Cyber Security Academy (NCSA)

---

## 1. System Architecture & Trust Boundaries

The Phase 1 skeleton runs as a three-tier containerized web application defined in `docker-compose.yml`:

```text
+-------------------------------------------------------------------------+
| TRUST BOUNDARY 1: Untrusted Client / Browser Origin                     |
|   - Separate-Origin Frontend: Nginx on http://localhost:3000            |
|   - Static assets: frontend/index.html, frontend/dashboard.html, app.js |
|   - Third-party attacker origin (e.g., http://localhost:8000)           |
+------------------------------------+------------------------------------+
                                     |
        HTTP/JSON + Cookies (auth_token) + CORS + Multipart Uploads
        [TRUST BOUNDARY 2: API Perimeter - http://localhost:5000]
                                     |
                                     v
+-------------------------------------------------------------------------+
| Application Tier: Flask REST API (api/app.py on :5000)                  |
|   - Auth & JWT: api/auth.py (Config.JWT_SECRET, token_required)         |
|   - CORS Policy: api/app.py -> apply_cors_headers()                     |
|   - Domain Blueprints: routes_users.py, routes_appointments.py,         |
|                        routes_records.py, routes_admin.py               |
+------------------+-----------------------------------+------------------+
                   |                                   |
   [TRUST BOUNDARY 3: Data Layer]      [TRUST BOUNDARY 4: Host/Container FS]
                   |                                   |
                   v                                   v
+----------------------------------+  +-----------------------------------+
| MySQL 8 Database (db:3306)       |  | Local File Vault (api/uploads/)   |
| - db/schema.sql & db/seed.sql    |  | - Bound via ./api/uploads:/app/   |
| - Tables: users, appointments,   |  |   uploads                         |
|   medical_records, lab_files,    |  | - Baseline samples + uploads      |
|   audit_logs                     |  |                                   |
+----------------------------------+  +-----------------------------------+
```

### Trust Boundaries Identified
1. **TB-1 (Browser ↔ External Origins vs. `:3000`):** The frontend (`frontend/app.js`) communicates cross-origin with `:5000` using `credentials: 'include'`. Because `auth_token` lacks `HttpOnly` and `SameSite=Strict`, JavaScript running in `:3000` or third-party origins interacting with `:5000` crosses client-side trust boundaries.
2. **TB-2 (External HTTP Clients ↔ Flask API `:5000`):** Every API route processes JSON payloads, query parameters, path IDs, cookies, `Authorization` headers, and multipart file streams.
3. **TB-3 (Flask API ↔ MySQL 8 `:3306`):** `api/db.py` (`get_db_connection`) connects over the internal Compose network using `clinic_user`. Any unparameterized SQL query crosses into full database read/extract territory.
4. **TB-4 (Flask API ↔ Local File Vault `api/uploads/`):** `api/routes_records.py` writes uploaded files directly to `Config.UPLOAD_FOLDER` and reads requested paths back via `send_file()`.

---

## 2. Complete Entry Points Inventory (15 Phase 1 Endpoints)

| # | Method & Route | Input Vectors | Intended Role | Exact File & Handler |
| :-: | :--- | :--- | :--- | :--- |
| 1 | `POST /api/auth/register` | JSON body (`username`, `email`, `password`, `full_name`, `phone`, `assigned_doctor_id`) | Public | `api/auth.py` → `register()` |
| 2 | `POST /api/auth/login` | JSON body (`username` / `email`, `password`), Client IP | Public | `api/auth.py` → `login()` |
| 3 | `POST /api/auth/logout` | Cookie (`auth_token`) | Authenticated | `api/auth.py` → `logout()` |
| 4 | `GET /api/users/me` | Cookie (`auth_token`) / `Bearer` header | Authenticated | `api/routes_users.py` → `get_my_profile()` |
| 5 | `PUT /api/users/me` | Cookie (`auth_token`) / `Bearer`, JSON body (dynamic keys) | Authenticated | `api/routes_users.py` → `update_my_profile()` |
| 6 | `GET /api/doctors?q=` | Query param `q` | Public / Auth | `api/routes_users.py` → `search_doctors()` |
| 7 | `GET /api/appointments` | Cookie/Header, Query params (`patient_id`, `doctor_id`) | Patient / Doctor / Admin | `api/routes_appointments.py` → `list_appointments()` |
| 8 | `POST /api/appointments` | Cookie/Header, JSON body (`doctor_id`, `appointment_date`, `symptoms`, `patient_id`) | Patient | `api/routes_appointments.py` → `create_appointment()` |
| 9 | `PATCH /api/appointments/{id}/status` | Path param `appt_id`, Cookie/Header, JSON body (`status`) | Doctor / Admin | `api/routes_appointments.py` → `update_appointment_status()` |
| 10 | `POST /api/records` | Cookie/Header, JSON body (`appointment_id`, `diagnosis`, `prescription`, `internal_notes`) | Assigned Doctor | `api/routes_records.py` → `create_record()` |
| 11 | `GET /api/records/{id}` | Path param `record_id`, Cookie/Header | Owning Patient / Assigned Doctor / Admin | `api/routes_records.py` → `get_record()` |
| 12 | `POST /api/records/{id}/files` | Path param `record_id`, Multipart `file` (`filename`, `content_type`), Cookie/Header | Assigned Doctor / Admin | `api/routes_records.py` → `upload_lab_file()` |
| 13 | `GET /api/files/{id}` | Path param `file_id`, Query param `path`, Cookie/Header | Owning Patient / Assigned Doctor / Admin | `api/routes_records.py` → `download_lab_file()` |
| 14 | `GET /api/admin/users` | Cookie/Header | Clinic Admin | `api/routes_admin.py` → `list_all_users()` |
| 15 | `GET /api/admin/audit-logs` | Cookie/Header | Clinic Admin | `api/routes_admin.py` → `list_audit_logs()` |

*(Auxiliary infrastructure endpoint: `GET /api/health` in `api/app.py` → `health()`, returning service readiness status.)*

---

## 3. Roles & Privilege Matrix (Intended vs. Phase 1 Enforcement)

| Capability | Public | Patient | Doctor | Clinic Admin | Phase 1 Actual Enforcement |
| :--- | :---: | :---: | :---: | :---: | :--- |
| Register / Login / Doctor Directory | Allow | Allow | Allow | Allow | Implemented; login has no rate limiting (`#2`), `/api/doctors` uses string interpolation (`#7`). |
| View / Update Own Profile | Deny | Allow | Allow | Allow | `@token_required` only; `PUT /api/users/me` permits `role` & `assigned_doctor_id` updates (`#6`) without CSRF protection (`#9`). |
| Request Appointment | Deny | Allow | N/A | N/A | `@token_required` only; raw `symptoms` persisted unsanitized (`#8`). |
| View Appointments | Deny | Own only | Assigned patients | All | Optional `?patient_id=`/`?doctor_id=` bypasses scoping; doctors see all clinic appointments (`#3`, `#4`). |
| Update Appointment Status | Deny | Deny | Assigned only (`CONFIRMED` → `COMPLETED`) | All | Any authenticated user can jump to any status (`#4`, `#12`). |
| Create Medical Record | Deny | Deny | Assigned & `COMPLETED` appt only | All | Any authenticated user can create records for any appointment regardless of state (`#4`, `#12`). |
| Read Medical Record / Lab File | Deny | Own only (no `internal_notes`) | Assigned patients | All | Any authenticated user can fetch any `record_id` or `file_id` (`#3`, `#4`); `internal_notes` exposed (`#6`); `?path=` allows traversal (`#11`). |
| Upload Lab Report | Deny | Deny | Assigned only (safe types) | All | Any authenticated user can upload arbitrary filenames/MIME types (`#4`, `#11`). |
| List All Users & Audit Logs | Deny | Deny | Deny | Allow | `@token_required` only — no `role == 'admin'` check (`#5`); returns `password_hash` (`#6`). |

---

## 4. High-Value Assets & Critical Functions

### High-Value Data Assets
* **Authentication Material:** `users.password_hash` (PBKDF2-SHA256 digests stored in `users`, exposed in login/profile/admin JSON) and `Config.JWT_SECRET` (`"clinic_dev_key"` in `api/config.py`).
* **Protected Health Information (PHI):** `appointments.symptoms`, `medical_records.diagnosis`, `medical_records.prescription`.
* **Confidential Clinical Metadata:** `medical_records.internal_notes` (private clinic/insurance/risk annotations).
* **Lab Report Artifacts:** Files on disk in `api/uploads/` and metadata in `lab_files` (`stored_path`, `original_filename`).
* **Forensic Trail:** `audit_logs` records (actor IDs, IP addresses, timestamps, clinical and authentication events).

### Critical Code Functions
* `api/auth.py` → `issue_jwt()`, `token_required()`, `login()`, `logout()` — Session issuance, validation, cookie flags, and revocation boundary.
* `api/routes_users.py` → `update_my_profile()`, `search_doctors()` — Dynamic SQL field binding and raw `LIKE` query construction.
* `api/routes_appointments.py` → `create_appointment()`, `update_appointment_status()` — Unsanitized `symptoms` ingestion and appointment workflow state updates.
* `api/routes_records.py` → `create_record()`, `get_record()`, `upload_lab_file()`, `download_lab_file()` — Object ownership checks, `internal_notes` filtering, and filesystem path resolution.
* `api/routes_admin.py` → `list_all_users()`, `list_audit_logs()` — Administrative privilege gate.
* `api/app.py` → `apply_cors_headers()` — Cross-origin credential sharing policy.
* `frontend/dashboard.html` → `loadAppointments()` — DOM injection point (`tdSymptoms.innerHTML = appt.symptoms`).

---

## 5. Updated Threat Model (STRIDE + 12-Vulnerability Mapping)

### STRIDE Summary Across Trust Boundaries
* **Spoofing (S):** Weak HS256 secret (`clinic_dev_key`), non-`HttpOnly` JWT cookie, client-only logout, and lack of login rate limiting enable offline JWT cracking/forging, XSS cookie theft, and credential brute-forcing.
* **Tampering (T):** Mass assignment (`PUT /api/users/me`), cross-origin CSRF without token/SameSite, unconstrained appointment state transitions, and unvalidated file upload filenames permit unauthorized state/role/file manipulation.
* **Repudiation (R):** Replayed stolen JWTs post-logout and unauthenticated/escalated actions attributed to hijacked user IDs weaken audit attribution in `audit_logs`, while any authenticated user can inspect `audit_logs` via BFLA.
* **Information Disclosure (I):** IDOR on records/files, missing doctor-patient assignment checks, SQLi on `/api/doctors?q=`, arbitrary path traversal via `?path=`, permissive credentialed CORS, and JSON exposure of `password_hash` and `internal_notes`.
* **Denial of Service (D):** Unrestricted file uploads (`api/uploads/`) and unthrottled login attempts (`POST /api/auth/login`) risk disk exhaustion and authentication load.
* **Elevation of Privilege (E):** Role mass assignment (`"role": "admin"`), BFLA on `/api/admin/*`, and forged `clinic_dev_key` JWTs allow immediate escalation from `patient` to `admin` or `doctor`.

### Mapping of All 12 Intentional Vulnerabilities (Phase 1 Live vs. Phase 2/3 Plan)

| ID | Vulnerability | STRIDE | Exact File, Symbol, Route & DB Table | Phase 1 Status | Phase 2 / Phase 3 Plan |
| :-: | :--- | :---: | :--- | :--- | :--- |
| **#1** | Weak JWT secret (`clinic_dev_key`), missing `HttpOnly`, client-only logout | S / R | `api/config.py` (`JWT_SECRET`), `api/auth.py` (`login`, `logout`, `token_required`), `/api/auth/login`, `/api/auth/logout` | **Live in Phase 1** | Phase 2: Forge admin JWT & replay post-logout. Phase 3: Strong secret, `HttpOnly`, `jti` revocation. |
| **#2** | No rate limiting on login | S / D | `api/auth.py` → `login()`, `POST /api/auth/login`, `users` | **Live in Phase 1** | Phase 2: Automated credential spray script. Phase 3: Per-IP/account rate limiter & lockout. |
| **#3** | Broken Object-Level Auth (Horizontal IDOR on records & files) | I | `api/routes_records.py` → `get_record()`, `download_lab_file()`, `api/routes_appointments.py` → `list_appointments()`, `medical_records`, `lab_files`, `appointments` | **Live in Phase 1** | Phase 2: `patient_2` reads `patient_1` record #1 & file #1. Phase 3: Enforce `patient_id == current_user` ownership. |
| **#4** | Missing Doctor-Patient assignment checks | I / T / E | `api/routes_appointments.py`, `api/routes_records.py`, `users.assigned_doctor_id`, `appointments`, `medical_records` | **Live in Phase 1** | Phase 2: `doctor_b` modifies/reads `patient_1` data. Phase 3: Enforce `appt.doctor_id == current_user`. |
| **#5** | Broken Function-Level Auth on `/api/admin/*` | E / I | `api/routes_admin.py` → `list_all_users()`, `list_audit_logs()`, `users`, `audit_logs` | **Live in Phase 1** | Phase 2: `patient_1` dumps `/api/admin/*`. Phase 3: Enforce `@role_required('admin')`. |
| **#6** | Mass assignment (`role` override) & excessive data exposure | E / I | `api/routes_users.py` → `update_my_profile()`, `get_my_profile()`; `api/auth.py` → `login()`; `api/routes_records.py` → `get_record()`; `api/routes_admin.py` → `list_all_users()` | **Live in Phase 1** | Phase 2: `PUT /api/users/me` with `{"role":"admin"}`. Phase 3: Strict field allowlist & DTO projection (strip `password_hash`, `internal_notes`). |
| **#7** | SQL Injection in doctor search `LIKE` clause | I | `api/routes_users.py` → `search_doctors()`, `GET /api/doctors?q=`, `users` | **Live in Phase 1** | Phase 2: `UNION SELECT` dump of `password_hash`. Phase 3: Parameterized `%s` query binding. |
| **#8** | Stored XSS via appointment `symptoms` rendered with `innerHTML` | S / T / I | `api/routes_appointments.py` → `create_appointment()`, `frontend/dashboard.html` → `loadAppointments()`, `appointments.symptoms` | **Live in Phase 1** | Phase 2: Inject `<img src=x onerror=...>` to exfiltrate non-`HttpOnly` `document.cookie`. Phase 3: `textContent` + sanitization. |
| **#9** | CSRF on cookie-authenticated `PUT /api/users/me` | T / E | `api/routes_users.py` → `update_my_profile()`, `api/auth.py` → `login()` (no `SameSite=Strict`), `users` | **Live in Phase 1** | Phase 2: Third-party page triggers `PUT /api/users/me`. Phase 3: CSRF double-submit/token + `SameSite=Strict`. |
| **#10** | Permissive CORS reflecting arbitrary `Origin` with credentials | I / T | `api/app.py` → `apply_cors_headers()` (`Access-Control-Allow-Origin` & `Allow-Credentials: true`) | **Live in Phase 1** | Phase 2: Cross-origin script steals `/api/users/me` & `/api/records/1`. Phase 3: Strict origin allowlist (`http://localhost:3000`). |
| **#11** | Unrestricted file upload & path traversal on file download | T / I | `api/routes_records.py` → `upload_lab_file()`, `download_lab_file()`, `lab_files`, `api/uploads/` | **Live in Phase 1** | Phase 2: Upload `.html`/`.py` & traverse `?path=../../api/config.py`. Phase 3: UUID storage, MIME/extension allowlist, `realpath` check. |
| **#12** | Missing workflow state-machine validation | T / E | `api/routes_appointments.py` → `update_appointment_status()`, `api/routes_records.py` → `create_record()`, `appointments.status` | **Live in Phase 1** | Phase 2: Skip `CONFIRMED`/`COMPLETED` directly to `RECORD_ISSUED`. Phase 3: Enforce valid state transition graph & doctor role. |

### 3-Stage Chained Exploit Path (Mapped to Phase 1 Baseline)
1. **Stage 1 — Stored XSS Execution (`#8`):** Authenticated `patient_1` submits `POST /api/appointments` with an HTML/JS payload in `symptoms` (`appointments` table). When `doctor_a` or `admin` opens `http://localhost:3000/dashboard.html`, `loadAppointments()` writes `appt.symptoms` via `tdSymptoms.innerHTML`.
2. **Stage 2 — Cookie Theft & Post-Logout Replay (`#1` + `#10`):** Because `login()` sets `auth_token` with `httponly=False`, the injected script reads `document.cookie` (or leverages permissive CORS `#10` from an attacker origin) and exfiltrates the Doctor/Admin JWT. Even if the victim clicks Logout (`POST /api/auth/logout`), the JWT remains valid (`#1`).
3. **Stage 3 — Cross-Patient Data Extraction & Privilege Escalation (`#3`, `#4`, `#5`, `#6`, `#11`):** Using the stolen or self-escalated (`PUT /api/users/me` `{"role":"admin"}`) session, the attacker bypasses ownership checks to read `medical_records` (including `internal_notes`), pull arbitrary server files via `GET /api/files/1?path=...`, and dump all clinic accounts and `audit_logs`.

*(All exploitation PoC scripts and verified evidence screenshots will be added in **Phase 2**, and complete code-level mitigations will be applied on the `hardened` branch in **Phase 3**.)*

