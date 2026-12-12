**01 / PROFESSIONAL REPORT • FALL 2026**

# **Clinic Appointment & Lab Records Portal**

**Security hardening and verification**

The hardened portal completed a clinical visit in Chromium, from a patient’s booking to the download of the correct lab report. It also denied access to a different patient and an unassigned doctor. Two simultaneous attempts to issue the same record produced one success and one conflict.

| **Scope**            | **Verified result**                          | **What the result establishes**                                                     |
|----------------------|----------------------------------------------|-------------------------------------------------------------------------------------|
| **12 findings**      | 5 critical and 7 high in Phase 2             | Each has a code change, a regression check and a stated limit in this report.       |
| **11 unit tests**    | All passed                                   | Checks include rejection of the previous signing key, SQL binding and access rules. |
| **25 API groups**    | All passed                                   | Live HTTP requests exercised the identity, care, administration and file routes.    |
| **Browser & limits** | 7 browser checks and 3 counter checks passed | The workflow, browser isolation and temporary login limit were observed separately. |

## **Assessment boundary**

The verification run used Nginx, Flask, MariaDB 11.8 and Chromium with synthetic records. Both Compose configurations validated. Docker Engine and the default MySQL 8 container were unavailable. Controls were checked independently where replaying the original exploit was unnecessary.

## **Project team**

| **Name**                   | **Registration** | **Responsibility**   |
|----------------------------|------------------|----------------------|
| **Muhammad Daud**          | 231255           | Designated team lead |
| **Muhammad Bilal Mustafa** | 231251           | Team member          |
| **Muhammad Arham**         | 231297           | Team member          |

National Cyber Security Academy / CY-351 / Hardened source based on c805dbc

**02 / SCOPE AND METHOD**

# **What the portal must protect**

A patient can choose a doctor for a visit. That choice gives the selected doctor access to the visit and the record it produces. It does not entitle a second doctor to read the same chart. This distinction drives the authorization checks throughout the portal.

## **Trust boundaries**

| **Boundary**         | **Data at risk**                       | **Decision enforced**                                                                                                                                                            |
|----------------------|----------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **Browser → API**    | Session, profile, symptoms             | Nginx serves the UI on localhost port 3000. Flask accepts credentialed browser traffic from that origin on port 5000. A protected cookie write also needs a session-bound token. |
| **API → database**   | Accounts, appointments, clinical notes | Bound parameters keep search input separate from SQL. The API resolves live roles and checks the actor against each resource.                                                    |
| **API → file vault** | Lab documents and metadata             | A database lookup binds a file ID to its record. A generated name and a resolved path constrain disk access.                                                                     |
| **Staff → admin**    | Role changes, user directory and logs  | The API checks the administrator role on every admin route. Reads and role changes generate audit events.                                                                        |

## **Authorization policy**

| **Operation**        | **Patient**                     | **Doctor**                                       | **Clinic admin**                         |
|----------------------|---------------------------------|--------------------------------------------------|------------------------------------------|
| **Appointments**     | Request and list own            | List assigned visits and advance in order        | List all and advance in order            |
| **Clinical records** | Read own, excluding staff notes | Read assigned records and issue after completion | Read all and issue after completion      |
| **Lab reports**      | Download own                    | Read and upload for assigned visits              | Read and upload for all                  |
| **Administration**   | Denied                          | Denied                                           | Directory, audit, and other users’ roles |

## **Comparison method**

The Phase 1 threat model and Phase 2 findings establish the baseline. The tested revision includes a role-change endpoint added after the earlier 15-route inventory. Verification covers 16 application operations plus health. The test database was initialized from the supplied schema and seed files.

Evidence references on pages 3–5 use L for docs/verification/live.txt and U for docs/verification/unit.txt. Numbers identify lines in the packaged copies.

**03 / REMEDIATION REGISTER / 1 OF 3**

# **Identity and care boundaries**

## **F-01 / Session integrity and logout**

**CRITICAL IN PHASE 2 • api/config.py · api/auth.py · db/schema.sql**

**Before** The development key was predictable. JavaScript could read the cookie and logout left the session valid.

**Change** The setup script generates a 256-bit key. Authentication requires a signed, unexpired token and a live session ID. Each request refreshes the role from the database. Logout deletes the session. The browser receives an HttpOnly, SameSite=Strict cookie.

**Evidence** U8 and L7–8, 29, 36. Legacy key rejected at startup. Invalid and logged-out sessions returned 401. The cookie was invisible to page scripts.

**Remaining risk** An active stolen session could still work before revocation or expiry. Local HTTP requires trust in the demonstration host.

## **F-02 / Repeated login failures**

**HIGH IN PHASE 2 • api/auth.py · login() · login_limits**

**Before** Twelve failed attempts produced no throttle response.

**Change** Database locks serialize updates to the address and account counters. Ten failures within a 15-minute window trigger a temporary block. The response supplies Retry-After.

**Evidence** L31–33. Starting at nine failures, one rejection raised the count to ten. The next request returned 429. Each independent limit and expiry were checked.

**Remaining risk** A shared address can block unrelated patients. The temporary window bounds disruption in the classroom demo.

## **F-03 / Patient ownership**

**HIGH IN PHASE 2 • api/routes_appointments.py · api/routes_records.py**

**Before** A patient could request a different patient’s record or file and override list scope with filters.

**Change** Bookings use the authenticated patient. Filters narrow the existing scope. File reads join back to the clinical record before applying ownership checks.

**Evidence** L14, 20, 25. The second patient received 403 on the record and file, and saw zero foreign visits. The owner received the correct PDF.

**Remaining risk** A 403 for an existing object and 404 for an absent one can reveal existence. A uniform denial would reduce that information.

## **F-04 / Assigned doctor checks**

**HIGH IN PHASE 2 • can_read() · can_write() · update_appointment_status()**

**Before** Doctor B could change Doctor A’s appointment.

**Change** The appointment doctor controls visit access. Record creation copies that doctor ID. The API rechecks it for related records and uploads.

**Evidence** L15, 17, 22. The unassigned doctor could neither read nor modify the visit’s clinical data. The assigned doctor completed the visit.

**Remaining risk** An administrator can work across cases. The exercise assumes a trusted administrator and provides no emergency handover process.

**04 / REMEDIATION REGISTER / 2 OF 3**

# **Privileges, queries and rendering**

## **F-05 / Administrative functions**

**HIGH IN PHASE 2 • api/routes_admin.py · api/db.py**

**Before** The original API let a patient read the directory and audit history. The later role editor relied on the dashboard to hide privileged controls.

**Change** All three handlers require a current admin role. Role changes revoke existing target sessions. The directory and audit handlers record the actor and read action.

**Evidence** L13, 26–28. A patient and both doctors received 403. Admin reads were logged. A role change and reversal succeeded, and the old session returned 401.

**Remaining risk** Audit writes are best effort. A database failure could leave an event unrecorded. A real clinic needs durable event delivery and reconciliation.

## **F-06 / Profile fields and sensitive responses**

**CRITICAL IN PHASE 2 • api/routes_users.py · auth.py · routes_records.py**

**Before** Patient-supplied fields could change roles. The server disclosed hashes and internal notes.

**Change** Registration creates patients. Profile edits allow personal details and password updates. Role and doctor assignment are rejected. Patient records omit staff notes. User responses exclude hashes and the login response omits the JWT.

**Evidence** L6–9, 20, 27. Privileged changes returned 400. A phone update succeeded. The patient and assigned doctor received different clinical fields.

**Remaining risk** Staff can read their authorized notes. Access therefore still depends on appropriate role allocation and protection of staff sessions.

## **F-07 / Doctor search**

**CRITICAL IN PHASE 2 • api/routes_users.py · search_doctors()**

**Before** The vulnerable query inserted search text directly into SQL and exposed unrelated accounts.

**Change** The server binds each LIKE pattern as a separate parameter. The query fixes the doctor role and selects only the directory fields the interface uses.

**Evidence** U5 and L16. A unit check verified the SQL template and bound arguments separately. Three unusual terms returned no rows. The normal cardiology query returned one doctor.

**Remaining risk** Wildcard searches can still list the public directory. This is consistent with its discovery function. Bulk access would require separate limits.

## **F-08 / Stored dashboard markup**

**CRITICAL IN PHASE 2 • frontend/dashboard.js · app.js · nginx.conf**

**Before** The dashboard parsed stored symptoms as HTML in the doctor’s browser.

**Change** Text nodes preserve clinical text. Event listeners replace inline actions. Local script files allow Nginx to enforce a self-only script policy. Alerts also use plain text.

**Evidence** L35–37. Chromium showed the saved markup literally with zero child elements. It could not read the session cookie. The patient and doctor still completed a visit.

**Remaining risk** A compromised trusted script could act using a live session. HttpOnly limits cookie reading but cannot prevent every action on the user’s behalf.

**05 / REMEDIATION REGISTER / 3 OF 3**

# **Browser, file and workflow controls**

## **F-09 / Cross-site request forgery**

**HIGH IN PHASE 2 • api/app.py · api/auth.py · frontend/app.js**

**Before** A second origin could change the signed-in user’s phone number.

**Change** Protected cookie writes require the exact trusted Origin and a session-bound HMAC token. The dashboard obtains it at profile load and returns it in X-CSRF-Token. The server compares it in constant time.

**Evidence** L10–11, 38. Absent and foreign tokens or origins returned 403. Chromium confirmed that the saved profile value was unchanged.

**Remaining risk** A compromised trusted page could obtain this token. Safe rendering and script restrictions remain necessary.

## **F-10 / Credentialed cross-origin access**

**HIGH IN PHASE 2 • api/app.py · handle_preflight() · apply_cors_headers()**

**Before** The API reflected arbitrary origins and let an unrelated page read authenticated data.

**Change** Only the configured frontend receives the origin and credentials grant. Other origins receive 403 before the view runs. Authorization remains mandatory for direct API clients.

**Evidence** L12, 39. Trusted preflight returned 204. Untrusted GET and preflight returned 403 without a grant. Chromium could not read the profile.

**Remaining risk** Cookies can be shared by services on different localhost ports. Run the exercise only alongside trusted local services.

## **F-11 / Lab uploads and file paths**

**CRITICAL IN PHASE 2 • api/routes_records.py · upload_lab_file() · download_lab_file()**

**Before** Uploads accepted active content and a query parameter could select a server file.

**Change** The route checks authorization, PDF extension, media type and signature. It assigns a UUID name. Downloads reject path overrides and enforce a resolved vault boundary, attachment disposition and nosniff.

**Evidence** L22–25. Invalid content and path inputs returned 400, excessive size 413 and foreign access 403. Two uploads with the same name had distinct IDs and matching bytes.

**Remaining risk** A PDF header does not prove safety. This demo accepts synthetic reports only. A clinical deployment needs scanning, quarantine and storage quotas.

## **F-12 / Visit order and record issuance**

**HIGH IN PHASE 2 • routes_appointments.py · routes_records.py**

**Before** A patient could set the final status immediately.

**Change** Authorized status updates compare the prior state. Only issuance can set RECORD_ISSUED. It locks the appointment, checks COMPLETED and saves record and status together.

**Evidence** L18–21. A patient jump returned 403. Premature steps returned 409. Simultaneous issuances returned 201 and 409, leaving a single issued visit.

**Remaining risk** The four-state model omits corrections and cancellations. Any extension must define who may reverse a clinical action and retain its history.

**06 / VERIFICATION**

# **What stopped the Phase 2 chain**

Phase 2 connected stored browser content to a readable session and then to authenticated API calls. Verification followed the same boundaries using a harmless formatting marker and ordinary synthetic sessions. Each check had an observable outcome.

| **Stage**             | **Previous behavior**                                                          | **Hardened observation**                                                                                                                            |
|-----------------------|--------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------|
| **1 Render**          | The dashboard interpreted the patient’s symptoms as executable markup.         | The doctor saw literal markup. The symptom cell contained zero child elements. The server also restricted script sources. L35.                      |
| **2 Session**         | Page code could obtain the session and keep using it after logout.             | Chromium confirmed the HttpOnly cookie existed and was absent from document.cookie. Reusing a logged-out session returned 401. L29, L36.            |
| **3 Clinical API**    | Authenticated requests could cross care boundaries.                            | The unassigned doctor and second patient received 403. The assigned doctor retained legitimate read access. L14–15, L20.                            |
| **4 Admin and files** | A non-admin could read admin data. A path parameter could redirect a download. | All three admin functions rejected non-admins. An authorized file owner could download the report but could not change the selected path. L13, L24. |

## **Why the distinction matters**

The original chain included a doctor reading a record for a patient under that doctor’s care. That read can be legitimate. The stronger test pairs the same record with an unassigned doctor and verifies denial. The same principle applies to staff notes, which remain visible to the treating doctor and hidden from the patient.

## **Positive control**

A patient booked Doctor A in Chromium. The doctor confirmed the appointment, completed it, issued a record and uploaded a sample PDF. The patient retrieved the file and its bytes matched the original. The doctor logged out and the administrator loaded the audit history. No uncaught JavaScript errors were observed. L40–41.

## **Evidence limits**

The verification did not capture a token from another browser or run the Phase 2 exploit scripts. It used a rejected legacy key, independent SQL binding checks, an inert markup marker and a preloaded counter. The results support the specific controls tested. They do not establish universal resistance to every variant.

**07 / DESIGN DECISIONS**

# **Security trade-offs**

The local clinic workflow makes several otherwise reasonable controls conflict. Each decision below states what the portal protects, what it costs, and when that choice should change.

| **Conflict**                                   | **Decision and reason**                                                                                                                                        | **Cost and follow-up**                                                                                                                                                                  |
|------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **1 Login security vs availability**           | Count failed attempts per account and address for 15 minutes. A shared database coordinates counters across workers and closes gaps between parallel requests. | Users behind a shared address can be delayed together. A finite block and Retry-After limit confusion. Review false blocks before expanding beyond the demo.                            |
| **2 Confidentiality vs clinical cover**        | Tie access to the treating doctor recorded on the visit. A doctor’s general role does not grant access to every clinic patient.                                | A covering clinician may need urgent access. Use an approved, time-limited reassignment process with an audit trail before supporting shift handovers.                                  |
| **3 Document safety vs usability**             | Accept bounded PDF uploads and force download. This supports the sample lab workflow and avoids inline rendering of arbitrary browser content.                 | Scans in other formats and large reports are rejected. Add formats only alongside review, scanning and capacity controls. A valid header alone cannot certify a PDF.                    |
| **4 Immediate logout vs service availability** | Keep a session row and resolve roles on each protected request. Role changes and logout can invalidate a session before JWT expiry.                            | Each request needs the database. During an outage, access fails closed. A production design needs redundant storage, expiry cleanup and monitoring.                                     |
| **5 Browser isolation vs client flexibility**  | Require the configured origin and a per-session token on protected cookie writes. This distinguishes the clinic dashboard from a different local port.         | A new frontend and older scripts need explicit configuration and token handling. The supplied clients implement the contract. Broad origin reflection would reopen the earlier failure. |

## **Scope of acceptance**

These decisions are justified for synthetic data on a trusted local machine. Public deployment would change the balance. Known demo accounts, local HTTP and incomplete document inspection would then be release blockers.

**08 / COURSE ALIGNMENT**

# **CP mapping table**

The project findings log identifies CP5 Logic \#1 and \#2 and associates CP7 with cookie and origin interdependence. The full CY-351 rubric was unavailable. The draft uses a published seven-attribute framework \[4\] to organize the remaining interpretations. The table makes no claim about marks or official course wording.

<table>
<colgroup>
<col style="width: 19%" />
<col style="width: 45%" />
<col style="width: 35%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>CP attribute</strong></th>
<th><strong>Project-specific analysis</strong></th>
<th><strong>Implementation and evidence</strong></th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td><strong>CP1<br />
Knowledge depth</strong></td>
<td>The browser, signed session and database represent different sources of trust. A valid signature cannot establish an active session or a current care relationship.</td>
<td>F-01, F-03. auth.py resolves the live identity. Record access checks the owner. U8, L14, L29.</td>
</tr>
<tr class="even">
<td><strong>CP2<br />
Conflicting needs</strong></td>
<td>Throttling may block shared users. File restrictions can delay legitimate uploads. Immediate revocation adds a database dependency.</td>
<td>Five decisions on page 7. F-02 and F-11. L23–24, L31–33.</td>
</tr>
<tr class="odd">
<td><strong>CP3<br />
Analysis depth</strong></td>
<td>The chain was decomposed into rendering, session access and independent server decisions. Concurrent requests were checked separately from role checks.</td>
<td>F-08 and F-12. tests/browser.py and tests/live.py. L18–21, L35–37.</td>
</tr>
<tr class="even">
<td><strong>CP4<br />
Unfamiliar cases</strong></td>
<td>The clinic must distinguish same-site services on different ports and handle simultaneous attempts to issue the same record.</td>
<td>F-09, F-10, F-12. L10–12, L19, L38–39.</td>
</tr>
<tr class="odd">
<td><strong>CP5<br />
Logic #1</strong></td>
<td>A generic doctor role cannot determine which doctor is treating a specific patient. Clinic policy adds a relationship check.</td>
<td>F-04. can_read(), can_write() and visit scoping. L15, L17, L22.</td>
</tr>
<tr class="even">
<td><strong>CP5<br />
Logic #2</strong></td>
<td>Generic request validation cannot decide whether a clinical record is ready to issue. The application defines valid transitions and reserves issuance for a completed visit.</td>
<td>F-12. update_appointment_status() and create_record(). L18–21.</td>
</tr>
<tr class="odd">
<td><strong>CP6<br />
Stakeholders</strong></td>
<td>Patients need results, doctors need staff notes and administrators need oversight. The response fields and available actions reflect those distinct duties.</td>
<td>F-05, F-06. Policy table on page 2. L13, L20, L26–28.</td>
</tr>
<tr class="even">
<td><strong>CP7<br />
Interdependence</strong></td>
<td>Safe rendering, cookie flags, browser origin checks and API permissions must work together. The normal patient workflow must survive all of them.</td>
<td>F-01, F-08 through F-11. Chain on page 6. L35–41.</td>
</tr>
</tbody>
</table>

CP5 links the limits of general standards to the two clinic-specific rules documented in \[3\]. CP1–CP4 and CP6 are proposed mappings pending the instructor’s exact descriptors.

**09 / EVIDENCE AND REPRODUCTION**

# **How to verify this build**

The project archive includes source, configuration, tests and redacted results. The evidence directory contains no captured tokens. In L7, token refers to the session JWT. Login returns a separate CSRF value for protected writes. Run the checks against a fresh local demo because they add synthetic visits, users and files.

| **Artifact**               | **Purpose and observed result**                                                                                                                                                                             |
|----------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **tests/test_security.py** | 11 unit and Flask client checks passed. Some checks use simulated database results. See docs/verification/unit.txt.                                                                                         |
| **tests/live.py**          | 25 groups passed against the live API, including normal operations, denial cases and concurrent issuance. See live.txt, lines 5–30.                                                                         |
| **tests/limits.py**        | Three database fixture checks passed. They verified the failure threshold, the separate account limit and expiry. See live.txt, lines 31–33.                                                                |
| **tests/browser.py**       | Seven Chromium checks passed. These cover safe rendering, session visibility, origin separation and the complete visit. See live.txt, lines 34–41.                                                          |
| **Configuration**          | Both Compose variants passed config validation. The direct service run used Nginx 1.26.3, MariaDB 11.8.9, Flask 3.1.0 and Chromium 156. The default MySQL 8 container and Docker startup were not executed. |

## **Run a clean local demo**

From the extracted project folder, run python setup_env.py once. It creates independent random credentials. Start Docker Desktop and run docker compose up --build -d. Open http://localhost:3000 after initialization. The setup guide provides the MariaDB option and the exact commands for repeating each test.

The direct run used the project’s schema, seed data and migration. Nginx used a local document root and port 3000. Flask used port 5000. MariaDB listened on loopback port 33306. The browser tests used a simulated second page on port 8000 and real API responses.

## **Database and rollback**

Use a separate database for the vulnerable baseline. For retained data, preserve backups and credentials and apply only db/phase3-migration.sql. The initialization schema drops tables. Do not apply it to existing records. The new release requires fresh sessions. If rollback is needed, stop the demo and recover the separate backup in isolation.

Source baseline \[1–3\] / vulnerable branch c805dbcd6dbf918826ab8618e2ccaabe49b6b7d6

**10 / ASSESSMENT CONCLUSION**

# **Release decision and limitations**

The results support use of the hardened build for an isolated coursework demonstration. The verified workflow preserves patient booking, assigned care, administration and document retrieval. Each of the twelve Phase 2 issues has a corresponding control and a test result. The verification applies to the recorded service configuration.

## **Residual risks requiring follow-up**

| **Priority**                 | **Issue**                    | **Decision**                                                                                                                                                                    |
|------------------------------|------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **High for real data**       | Demo accounts and local HTTP | Keep synthetic records on a trusted host. Before any real use, remove fixture credentials, deploy HTTPS with Secure cookies, use a production server and review host isolation. |
| **High for untrusted files** | PDF contents and storage     | An attachment can still be harmful after download. Require quarantine, scanning, retention limits and storage monitoring before accepting external reports.                     |
| **Operational**              | Audit delivery and retention | Read events were observed. Logging remains best effort. Alert on failed writes, protect log integrity and periodically remove expired sessions and counters.                    |
| **Verification**             | Deployment parity            | Validate container startup and run the included suite against MySQL 8 on the target host before claiming that environment passed. The direct SQL run used MariaDB.              |

## **AI assistance disclosure**

OpenAI ChatGPT assisted with reviewing the supplied project, implementing security changes, writing and running regression checks, interpreting the recorded results and drafting this report. The Phase 1 threat model and Phase 2 evidence were supplied as project material. This draft does not claim an independent student rerun.

## **References**

\[1\] Project team. Clinic Appointment & Lab Records Portal. Phase 1 Attack-Surface & Threat-Model Document, sections 1–5.

\[2\] Project team. Phase 2 Vulnerable Build and Security Findings Report. Findings F-01–F-12 and the documented chain.

\[3\] Project repository. docs/findings-log.md and docs/phase2-report.md at c805dbc. The former records CP5 and CP7. The latter records the disclosure requirement.

\[4\] Uttara University, Department of EEE. Range of Complex Engineering Problems, CP1–CP7. Used only as a reference for the provisional mapping. https://uttarauniversity.edu.bd/department-of-eee/
