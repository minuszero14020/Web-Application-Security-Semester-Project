# Phase 2 Local Demo Runbook

Use this runbook for a local coursework demonstration of the intentionally vulnerable build. Run every command against the team's Docker Compose instance on `localhost`; the seeded accounts and records are synthetic. Do not expose the vulnerable services to a public network.

## 1. Start and check the environment

Open PowerShell in the repository root and start Docker Desktop first.

```powershell
git checkout vulnerable
docker compose up --build -d
docker compose ps
Invoke-RestMethod http://localhost:5000/api/health
Invoke-WebRequest http://localhost:3000/ -UseBasicParsing | Select-Object StatusCode
```

Continue when the `clinic_db`, `clinic_api`, and `clinic_frontend` containers are running, MySQL is healthy, and both HTTP checks return 200.

## 2. Verify the happy path and API findings

Run the full functional smoke workflow before the vulnerability probes:

```powershell
pwsh -File scripts/smoke-test.ps1
```

Expected ending: `SMOKE PASS` with synthetic user, appointment, record, and file IDs. The run covers registration, login/logout, profile reads and updates, doctor search, appointment creation and transitions, record creation and retrieval, lab upload and download, and both admin GET routes. Captured output is in `docs/evidence/ENV-00/final-smoke.txt`.

Start the local-only catcher in a second PowerShell window before running the API probes:

```powershell
python docs/evidence/CHAIN-00/local_catcher.py
```

In the first window, run:

```powershell
pwsh -File scripts/poc-api.ps1
```

The script exercises the API-layer findings, including JWT forgery/replay, missing login throttling, BOLA, doctor assignment bypass, BFLA, mass assignment/data exposure, SQL injection, stored XSS payload storage, upload, and path traversal. It does not automate the browser-only CSRF and CORS proofs. Captured output is in `docs/evidence/ENV-00/poc-api.txt`.

## 3. Reproduce the XSS-to-session chain

1. Sign in to `http://localhost:3000/` in the browser as the seeded `doctor_a` account. Seeded credentials are listed in `scripts/poc-api.ps1` and `db/seed.sql`.
2. Open the dashboard and select **Refresh** under Clinic Appointments. The stored symptom payload executes in the vulnerable dashboard.
3. Confirm the redacted receipt in `docs/evidence/CHAIN-00/cookie-capture.txt`. The raw local token is held only in the gitignored `cookie-capture.local.txt`; do not add that file to Git or paste its contents into a report.
4. In PowerShell, use the captured session for Stage 3:

   ```powershell
   pwsh -File scripts/poc-chain.ps1
   ```

   Expected output confirms the cross-patient record and `internal_notes`, config traversal, and access to the admin users and audit-log endpoints. The transcript is `docs/evidence/CHAIN-00/stage3-api.txt`.

The three-stage evidence trail is stored in `docs/evidence/CHAIN-00/`: `stage1-payload.txt`, `browser-xss-execution.txt`, the redacted cookie receipt, the dashboard screenshot, and the Stage 3 transcript.

## 4. Reproduce the browser-only CSRF and CORS proofs

Keep the browser signed in as `doctor_a` and keep the local catcher running.

- Open `http://localhost:8000/csrf`. Expected result: HTTP 200 and the profile phone changes to `csrf-proof`.
- Open `http://localhost:8000/cors`. Expected result: the separate origin reads `/api/users/me` and `/api/records/1`, including the synthetic `internal_notes`, with HTTP 200 responses.

Proof notes and screenshots are saved under `docs/evidence/F-09/` and `docs/evidence/F-10/`.

## 5. Find the complete record and stop the stack

- The numbered findings, STRIDE categories, exact code locations, reproduction steps, impacts, and Phase 3 fixes are in `docs/findings-log.md`.
- The short report is `docs/phase2-report.md`; the formatted report with screenshot appendix is `docs/phase2-report.pdf`.
- To stop the services after the demonstration, run `docker compose down`. Do not use `docker compose down -v` unless you intend to delete the local database volume.
