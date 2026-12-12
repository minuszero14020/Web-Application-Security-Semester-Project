"""Local integration checks. Use an isolated, freshly seeded demo with no patient data."""

import secrets
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import requests

API = "http://localhost:5000/api"
UI = "http://localhost:3000"
OTHER = "http://localhost:8000"
pdf = Path(__file__).with_name("fixtures").joinpath("sample.pdf").read_bytes()
logs = []


def check(code, desc, ok):
    if not ok:
        raise AssertionError(code + " " + desc)
    logs.append(f"{code}   PASS   {desc}")
    print(logs[-1], flush=True)


def client():
    s = requests.Session()
    s.trust_env = False
    s.headers.update(Origin=UI)
    return s


def call(s, m, path, expected, **kw):
    r = s.request(m, API + path, timeout=12, allow_redirects=False, **kw)
    if r.status_code != expected:
        raise AssertionError((m, path, expected, r.status_code))
    if "application/json" in r.headers.get("Content-Type", ""):
        assert "password_hash" not in r.text and "stored_path" not in r.text
    return r


def login(name, pw):
    s = client()
    r = call(s, "POST", "/auth/login", 200, json=dict(username=name, password=pw))
    assert (
        "token" not in r.json()
        and "HttpOnly" in r.headers["Set-Cookie"]
        and "SameSite=Strict" in r.headers["Set-Cookie"]
    )
    s.headers["X-CSRF-Token"] = r.json()["csrf_token"]
    return s


s = client()
check(
    "S-01",
    "Hardened health endpoint and UI available",
    call(s, "GET", "/health", 200).json()["phase"] == "phase-3-hardened"
    and s.get(UI, timeout=5).ok,
)
name = "demo_" + secrets.token_hex(4)
pw = secrets.token_urlsafe(16)
body = dict(
    username=name, password=pw, email=name + "@clinic.local", full_name="Demo Patient"
)
call(s, "POST", "/auth/register", 400, json=dict(body, role="admin"))
u = call(s, "POST", "/auth/register", 201, json=body).json()["user"]
check(
    "F-06",
    "Registration rejects role override and creates a patient",
    u["role"] == "patient",
)
pat = login(name, pw)
doc = login("doctor_a", "DoctorA@123")
other = login("doctor_b", "DoctorB@123")
adm = login("admin", "Admin@123")
p2 = login("patient_2", "Patient2@123")
check(
    "F-01",
    "Five logins with HttpOnly and SameSite=Strict. No token or hash in JSON",
    True,
)
call(client(), "GET", "/users/me", 401)
bad = client()
token = pat.cookies.get("auth_token")
bad.cookies.set("auth_token", token[:-8] + "!!!!!!!!")
call(bad, "GET", "/users/me", 401)
check("F-01", "Missing and invalid session both return 401", True)
call(pat, "PUT", "/users/me", 400, json={"role": "admin", "phone": "bad"})
call(pat, "PUT", "/users/me", 400, json={"assigned_doctor_id": 3})
profile = call(pat, "PUT", "/users/me", 200, json={"phone": "111"}).json()["user"]
check(
    "F-06",
    "Both privileged field updates fail with 400. Phone update works",
    profile["role"] == "patient" and profile["phone"] == "111",
)
for token_value in (None, doc.headers["X-CSRF-Token"]):
    call(
        pat,
        "PUT",
        "/users/me",
        403,
        headers={"X-CSRF-Token": token_value},
        json={"phone": "222"},
    )
check(
    "F-09",
    "Trusted origin with absent or another session's CSRF token rejected with 403",
    True,
)
call(pat, "PUT", "/users/me", 403, headers={"Origin": None}, json={"phone": "222"})
call(pat, "PUT", "/users/me", 403, headers={"Origin": OTHER}, json={"phone": "222"})
check(
    "F-09",
    "Missing and untrusted Origin return 403. Phone stays unchanged",
    call(pat, "GET", "/users/me", 200).json()["user"]["phone"] == "111",
)
for method in ("GET", "OPTIONS"):
    r = call(pat, method, "/users/me", 403, headers={"Origin": OTHER})
    assert (
        "Access-Control-Allow-Origin" not in r.headers
        and "Access-Control-Allow-Credentials" not in r.headers
    )
check(
    "F-10",
    "Denied GET and preflight have no CORS grant. Trusted preflight returns 204",
    call(pat, "OPTIONS", "/users/me", 204).headers["Access-Control-Allow-Origin"] == UI,
)
for person in (pat, doc, other):
    for route in ("/admin/users", "/admin/audit-logs"):
        call(person, "GET", route, 403)
    call(person, "PATCH", f"/admin/users/{u['id']}/role", 403, json={"role": "doctor"})
check(
    "F-05", "Patient and both doctors denied on all three admin routes with 403", True
)
for person in (p2, other):
    for route in ("/records/1", "/files/1"):
        call(person, "GET", route, 403)
    assert not call(
        person, "GET", "/appointments?patient_id=4&doctor_id=2", 200
    ).json()["appointments"]
check(
    "F-03",
    "Second patient denied record and lab file. Filters reveal zero foreign visits",
    True,
)
check(
    "F-04", "Doctor B denied Doctor A record and file. Foreign visit list empty", True
)
for term in ["O'Neil", "UNION search marker '", '"', "cardio"]:
    rows = call(s, "GET", "/doctors", 200, params={"q": term}).json()["doctors"]
    assert (len(rows) == 1 and rows[0]["id"] == 2) if term == "cardio" else not rows
check(
    "F-07",
    "Three quoted or keyword terms return zero matches. Cardio returns one doctor",
    True,
)
visit = dict(
    doctor_id=2, appointment_date="2027-01-10 09:00:00", symptoms="Synthetic check"
)
call(pat, "POST", "/appointments", 403, json=dict(visit, patient_id=4))
aid = call(pat, "POST", "/appointments", 201, json=visit).json()["appointment"]["id"]
path = f"/appointments/{aid}/status"
record = dict(
    appointment_id=aid,
    diagnosis="Synthetic",
    prescription="Synthetic",
    internal_notes="Staff only",
)
call(other, "PATCH", path, 403, json={"status": "CONFIRMED"})
call(other, "POST", "/records", 403, json=record)
call(pat, "POST", "/records", 403, json=record)
check(
    "F-04",
    "Doctor B cannot advance or issue Doctor A visit. Patient cannot issue",
    True,
)
call(pat, "PATCH", path, 403, json={"status": "RECORD_ISSUED"})
call(doc, "PATCH", path, 409, json={"status": "COMPLETED"})
call(doc, "POST", "/records", 409, json=record)
for state in ("CONFIRMED", "COMPLETED"):
    assert (
        call(doc, "PATCH", path, 200, json={"status": state}).json()["appointment"][
            "status"
        ]
        == state
    )
call(doc, "PATCH", path, 409, json={"status": "RECORD_ISSUED"})
check(
    "F-12",
    "Patient jump 403. Skipped state, early record and direct issue each 409. Both valid steps 200",
    True,
)


def issue(_):
    with client() as concurrent:
        concurrent.cookies.update(doc.cookies)
        concurrent.headers.update(doc.headers)
        return concurrent.post(API + "/records", json=record, timeout=10)


with ThreadPoolExecutor(2) as pool:
    results = list(pool.map(issue, range(2)))
check(
    "F-12",
    "Two simultaneous issuances yield one 201 and one 409",
    sorted(r.status_code for r in results) == [201, 409],
)
rid = next(r.json()["record"]["id"] for r in results if r.status_code == 201)
route = f"/records/{rid}"
check(
    "F-06",
    "Owner sees record without internal notes. Assigned doctor sees notes",
    "internal_notes" not in call(pat, "GET", route, 200).json()["record"]
    and call(doc, "GET", route, 200).json()["record"]["internal_notes"] == "Staff only",
)
check(
    "F-12",
    "Issuance persisted the final state",
    call(pat, "GET", "/appointments", 200).json()["appointments"][0]["status"]
    == "RECORD_ISSUED",
)


def upload(person, filename, data, expected):
    return call(
        person,
        "POST",
        route + "/files",
        expected,
        files={"file": (filename, data, "application/pdf")},
    )


for person in (other, pat):
    upload(person, "lab.pdf", pdf, 403)
check(
    "F-04",
    "Only authorized staff can upload. Other doctor and patient both receive 403",
    True,
)
call(
    doc, "POST", route + "/files", 400, files={"file": ("wrong.pdf", pdf, "text/html")}
)
upload(doc, "lab.html", b"plain test data", 400)
upload(doc, "fake.pdf", b"plain test data", 400)
upload(doc, "folder/lab.pdf", pdf, 400)
upload(doc, "large.pdf", pdf + b" " * (5 * 1024**2), 413)
check(
    "F-11",
    "HTML, wrong media type, false PDF and path-like names rejected with 400. Oversize request 413",
    True,
)
files = [upload(doc, "lab.pdf", pdf, 201).json()["file"]["id"] for _ in range(2)]
assert files[0] != files[1]
for fid in files:
    path = f"/files/{fid}"
    call(pat, "GET", path + "?path=ignored.txt", 400)
    call(p2, "GET", path, 403)
    r = call(pat, "GET", path, 200)
    assert (
        r.content == pdf
        and "attachment" in r.headers["Content-Disposition"]
        and r.headers["X-Content-Type-Options"] == "nosniff"
    )
check(
    "F-11",
    "Same-name PDFs stored separately. Path override 400. Owner downloads match original bytes",
    True,
)
check("F-03", "Foreign patient denied new file 403. Owner can read it", True)
call(adm, "GET", "/admin/users", 200)
call(adm, "GET", "/admin/audit-logs", 200)
actions = {
    row["action"]
    for row in call(adm, "GET", "/admin/audit-logs", 200).json()["audit_logs"]
}
check(
    "F-05",
    "Both authorized administrative read events recorded",
    {"ADMIN_USERS_READ", "ADMIN_LOGS_READ"} <= actions,
)
check(
    "F-05",
    "Admin directory and audit log readable without password hashes",
    len(call(adm, "GET", "/admin/users", 200).json()["users"]) >= 6
    and bool(call(adm, "GET", "/admin/audit-logs", 200).json()["audit_logs"]),
)
for role in ("doctor", "patient"):
    assert (
        call(
            adm, "PATCH", f"/admin/users/{u['id']}/role", 200, json={"role": role}
        ).json()["user"]["role"]
        == role
    )
call(pat, "GET", "/users/me", 401)
check(
    "F-05",
    "Admin changes and restores synthetic role. Old session rejected with 401",
    True,
)
prior = client()
prior.cookies.update(doc.cookies)
call(doc, "POST", "/auth/logout", 200)
call(prior, "GET", "/users/me", 401)
check("F-01", "Logged-out session no longer accepted. Replay returns 401", True)
print("PASS", len(logs), "integration groups")
