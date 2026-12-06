> Phase 2 demonstration commands assume you are in the repository root and target only the local Docker Compose stack.

# Clinic Appointment & Lab Records Portal

**Course:** CY-351 – Web Application Security (Fall 2026)  
**Institution:** National Cyber Security Academy (NCSA)  
**Deliverable:** Semester Project (Build → Exploit → Harden → Defend)

## Team Members
| Name | Registration ID | Role |
| :--- | :--- | :--- |
| **Muhammad Daud** | 231255 | Designated Team Lead |
| **Muhammad Bilal Mustafa** | 231251 | Team Member |
| **Muhammad Arham** | 231297 | Team Member |

---

## Project Overview
The **Clinic Appointment & Lab Records Portal** is an original, multi-module web and REST API application modeling an outpatient clinic with three roles (**Patient**, **Doctor**, and **Clinic Admin**), a four-stage clinical appointment workflow (`REQUESTED` → `CONFIRMED` → `COMPLETED` → `RECORD_ISSUED`), medical records management, lab report uploads/downloads, and security audit logging.

The application is built in two controlled states:
1. **`vulnerable` branch (`v1.0-vulnerable`):** Full working application with twelve deliberately engineered, documented web, API, and business-logic vulnerabilities.
2. **`hardened` branch (`v2.0-hardened`):** The same application with code-level mitigations applied and verified to defeat the previously demonstrated attacks without breaking legitimate clinical functionality.

---

## Technology Stack
* **Backend API:** Python 3, Flask, `mysql-connector-python` (`localhost:5000`)
* **Frontend UI:** HTML5, Bootstrap 5, Vanilla JavaScript (`fetch`) served via Nginx (`localhost:3000`)
* **Database:** MySQL 8 (initialized via `db/schema.sql` and `db/seed.sql`)
* **Containerization:** Docker Compose

---

## Branch Strategy
| Branch / Tag | Purpose |
| :--- | :--- |
| `main` | Project documentation (`README.md`, Scope Pack PDF, threat model, Findings Log, final report) and repository config. |
| `vulnerable` | Progressive implementation of the intentionally vulnerable application (Weeks 11–12). Tagged `v1.0-vulnerable` at Phase 2 completion. |
| `hardened` | Branched from `v1.0-vulnerable` in Week 13. Security fixes are applied in clean, reviewable commits (or `fix/<vuln>` branches merged in). Tagged `v2.0-hardened` at Phase 3/4 completion. |

To inspect all security patches between versions once completed:
    git diff v1.0-vulnerable..v2.0-hardened

---

## Planned Repository Structure
    Web-Application-Security-Semester-Project/
    ├── README.md
    ├── .gitignore
    ├── .env.example
    ├── docker-compose.yml       # Added in Phase 1
    ├── docs/                    # Phase 0 Scope Pack, threat model, PoCs, final report
    ├── db/                      # schema.sql and seed.sql (Phase 1+)
    ├── api/                     # Flask REST API (Phase 1+)
    └── frontend/                # HTML5/Bootstrap/JS frontend (Phase 1+)

---

## Local Setup Instructions
Docker Compose is used for both the vulnerable and hardened coursework versions.

    # 1. Clone the private repository
    git clone https://github.com/minuszero14020/Web-Application-Security-Semester-Project.git
    cd Web-Application-Security-Semester-Project

    # 2. Switch to the target version
    git checkout vulnerable   # or: git checkout hardened

    # 3. Copy environment template and start services (Phase 1+)
    cp .env.example .env
    docker compose up --build

---

## Academic Integrity & Ethics Notice
This application is strictly for educational security assessment inside an isolated local environment as part of CY-351. Do not deploy the `vulnerable` branch to any public network or test against systems without explicit written authorization.

## Phase 2 Verification & Findings

- Findings log: [`docs/findings-log.md`](docs/findings-log.md)
- Phase 2 report: [`docs/phase2-report.md`](docs/phase2-report.md)
- Phase 2 final report PDF: [`docs/phase2-report.pdf`](docs/phase2-report.pdf)
- Local demo walkthrough: [`docs/phase2-demo-runbook.md`](docs/phase2-demo-runbook.md)
- Verification status: [`docs/phase2-status.md`](docs/phase2-status.md)
- Happy-path smoke script: `pwsh -File scripts/smoke-test.ps1` (requires the local Compose stack)
- Vulnerability API probes: `pwsh -File scripts/poc-api.ps1` (uses seeded synthetic accounts)
- XSS chain Stage 3: `pwsh -File scripts/poc-chain.ps1` after the local catcher receives a token. The raw token is written only to the gitignored `cookie-capture.local.txt`; the tracked capture is redacted.
- Browser proofs: start `python docs/evidence/CHAIN-00/local_catcher.py`, sign in to the local frontend, then open `http://localhost:8000/csrf` or `/cors`; the XSS payload is created by the API PoC and fires when appointments are refreshed.
- Captured terminal and browser evidence: [`docs/evidence/`](docs/evidence/)
