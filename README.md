# Hardened clinic portal • Phase 3

Use [HARDENED_SETUP.md](HARDENED_SETUP.md) for the current startup commands and demonstration. The source baseline is c805dbc. The assessment is in [docs/phase3-professional-report.md](docs/phase3-professional-report.md). Verification logs are in docs/verification.

## Team Members
| Name | Registration ID | Role |
| :--- | :--- | :--- |
| **Muhammad Daud** | 231255 | Designated Team Lead |
| **Muhammad Bilal Mustafa** | 231251 | Team Member |
| **Muhammad Arham** | 231297 | Team Member |

---

## Submission index

- api/ contains the Flask routes, session controls and SQL connection helper.
- frontend/ contains the original page layouts, separate JavaScript modules, Bootstrap 5.3.3 with its license and Nginx configuration.
- db/ contains the fresh schema, synthetic demo users and an additive migration for retained data.
- docker-compose.yml keeps MySQL 8. The optional compose.mariadb.yml selects MariaDB 11.8.
- tests/ contains the unit, API, browser and counter checks, plus a synthetic PDF fixture.
- docs/verification/ contains the run transcripts and an index of results.

The historical Phase 2 assessment and vulnerable build remain in the baseline repository. Use an isolated fresh stack for this release.
