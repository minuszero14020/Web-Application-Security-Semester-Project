# Clinic Appointment & Lab Records Portal
CY-351 • Phase 3 • Hardened build for local demonstration

## Run on Windows

Open Docker Desktop with Linux containers. Extract the archive and open PowerShell in the folder with docker-compose.yml. Use Python 3.11 or later and Docker Compose v2. Stop any other local services using ports 3000 or 5000. Keep the Phase 2 database separate.

    python setup_env.py
    docker compose up --build -d
    docker compose ps

If Windows uses the launcher, replace python with py. Setup creates a private .env with independent database and signing secrets and refuses to overwrite an existing file. Run it only once. Keep the supplied database name clinic_portal because the SQL scripts use it. The first build requires internet access for package and image downloads.

Visit http://localhost:3000 when the services have started. Use localhost consistently. If needed, check http://localhost:5000/api/health and run `docker compose logs api db`. The health endpoint identifies the application. A successful doctor search also checks the database. Stop the stack with `docker compose down` and retain the data volume.

The default configuration preserves the MySQL 8.0 design. To use MariaDB 11.8, the database family exercised in verification, choose the following command instead of the default startup. Use a fresh extraction for a separate demo, including a different uploads directory.

    docker compose -f docker-compose.yml -f compose.mariadb.yml up --build -d

Use the same two -f options for ps, logs, exec and down on that variant. The alternate database uses its own volume. Both Compose configurations passed config validation. Only the directly launched services were exercised here. Docker Engine was unavailable.

## Five-minute demonstration

| Synthetic user | Demo password | What to show |
|---|---|---|
| patient_1 | Patient1@123 | Inspect record 1. Request an appointment with Doctor A. |
| doctor_a | DoctorA@123 | Confirm and complete the new visit, then issue a record and upload tests/fixtures/sample.pdf. |
| patient_2 | Patient2@123 | Inspect record 1. The server denies access. Record 2 belongs to this patient. |
| doctor_b | DoctorB@123 | Confirm that Doctor A’s visit is absent. |
| admin | Admin@123 | View the user directory and audit trail. |

Use separate browser profiles or log out between roles. Note the generated appointment, record and file IDs. As patient_1, inspect the new record and download its PDF. Patients cannot see staff notes. New uploads require PDF format and a total request under 5 MiB. The seeded text reports remain downloadable.

## Repeat the checks

Use an isolated synthetic database. Tests add demo accounts, visits, reports and audit events. Keep Python assertions enabled. Run from the extracted project root.

    python -m pip install -r api/requirements.txt -r requirements-test.txt
    python -m playwright install chromium
    python -m unittest discover -s tests -v
    python tests/live.py
    python tests/browser.py

For the counter boundary check, run the following in PowerShell with the demo stack active. This test creates isolated fixture counters and removes them on completion. Use the additional -f flags for the MariaDB configuration.

    Get-Content -Raw tests/limits.py | docker compose exec -T api python -

On Linux or macOS use `docker compose exec -T api python - < tests/limits.py`. The optional PowerShell smoke entry point `pwsh -File scripts/smoke-hardened.ps1` runs the same Python API checks. See docs/verification for the recorded results. No real credentials or security tokens appear in the transcripts.

## Existing database

Use a clean synthetic stack for this assessment. For a retained Phase 2 database, first back it up and preserve its volume, database credentials and uploads. Run only db/phase3-migration.sql in the existing clinic_portal database using a trusted SQL client. The migration creates the session and login counter tables. Do not run schema.sql on retained data. It drops tables. Rotate the JWT secret and review inherited uploads and accounts before any reuse. Legacy sessions lack registered session IDs and require a fresh login.

## Local scope

Use synthetic data on a trusted computer. The shared localhost cookie and published demo passwords are suitable only for this exercise. For another environment, review TLS, Secure cookies, demo credentials, the API address in frontend/app.js, the Nginx connect-src policy, the allowed origin and the file review process together. The professional draft describes the remaining risks.
