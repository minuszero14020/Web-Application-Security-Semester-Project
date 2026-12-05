# Phase 2 Vulnerable Build and Findings Report

## Scope and methodology

The target is the team's custom clinic portal running locally through Docker Compose: Nginx on port 3000, Flask on 5000, and MySQL 8 on 3306. Only seeded synthetic accounts and records were used. Testing combined route/source inspection, raw HTTP requests, browser interaction with the local dashboard, and saved terminal output. The local cookie catcher bound to `127.0.0.1:8000`; no public webhook or third-party endpoint was used.

## Findings summary

| ID | Finding | Severity | Status |
|---|---|---|---|
| F-01 | Weak JWT secret, readable cookie, replay after logout | Critical | Verified: weak-key admin token forged; cookie replay confirmed |
| F-02 | Login has no rate limiting | High | Verified: 12 invalid attempts received no throttle response |
| F-03 | Patient can read another patient's records/files | High | Verified |
| F-04 | Missing doctor-patient assignment checks | High | Verified: doctor B changed doctor A appointment |
| F-05 | Admin routes lack function-level authorization | High | Verified |
| F-06 | Excessive data exposure and mass assignment | Critical | Verified |
| F-07 | SQL injection in doctor search | Critical | Verified; raw API UNION returned seeded password hashes |
| F-08 | Stored XSS through appointment symptoms | Critical | Browser execution and local token handoff verified |
| F-09 | CSRF on cookie-authenticated profile updates | High | Verified: separate-origin page changed profile using cookie |
| F-10 | Credentialed CORS reflects arbitrary origins | High | Verified: separate-origin page read profile and record `internal_notes` |
| F-11 | Unrestricted upload and path traversal | Critical | Upload/download/traversal verified |
| F-12 | No workflow state-machine enforcement | High | Verified: patient directly set RECORD_ISSUED |

## Chained exploit narrative

Patient 1 stored an image error-handler payload in appointment symptoms. Doctor A opened the local dashboard; its unsafe `innerHTML` rendering executed the handler and sent the readable JWT cookie to the local-only catcher. The captured doctor token then read patient 1's record and `internal_notes`, retrieved `api/config.py` using `?path=../config.py`, and read the admin users and audit-log endpoints. The cookie value has been removed from the evidence file. The dashboard screenshot is saved at `docs/evidence/CHAIN-00/doctor-dashboard-xss.jpg`; the terminal capture records the token handoff and Stage 3 API results.

## Conclusion and Phase 3 handoff

The vulnerable baseline builds and runs, the 15-route smoke script passes, and all 12 scoped behaviors have runnable API probes or browser reproduction steps with local evidence, including JWT forgery, the XSS-to-token chain, and separate-origin CSRF/CORS proofs. One Phase 1 path example needed adjustment: the working path from `/app/uploads` to `/app/config.py` is `../config.py` (rather than `../../api/config.py`). Phase 3 must fix all 12 findings on `hardened`: key strength/revocation/cookie flags; rate limits; BOLA and doctor assignment; admin role gates; field minimization; SQL parameter binding; safe symptom rendering; CSRF tokens; CORS allowlist; safe upload and path containment; valid workflow transitions.

AI assistance must be disclosed in the final coursework report as required by the Phase 0 originality and ethics declaration.
