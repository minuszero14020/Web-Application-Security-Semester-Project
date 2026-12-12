"""Render the seeded local portal in real Chromium. Use synthetic accounts only."""

import os, secrets
from playwright.sync_api import sync_playwright, expect
from pathlib import Path

UI = "http://localhost:3000"
marker = "<strong>Clinic " + secrets.token_hex(4) + "</strong>"
issues = []


def login(user, password):
    ctx = browser.new_context(viewport={"width": 1360, "height": 960})
    page = ctx.new_page()
    page.set_default_timeout(6500)
    page.on("pageerror", lambda e: issues.append(str(e)))
    response = page.goto(UI)
    assert "script-src 'self'" in response.headers["content-security-policy"]
    page.fill("#loginUser", user)
    page.fill("#loginPass", password)
    page.click("#loginForm button")
    page.wait_for_url("**/dashboard.html")
    expect(page.locator("#userBanner")).not_to_have_text("Loading user...")
    return page


with sync_playwright() as tool:
    browser = tool.chromium.launch(
        headless=True, executable_path=os.getenv("CLINIC_CHROMIUM") or None
    )
    print("Chromium", browser.version, flush=True)
    patient = login("patient_1", "Patient1@123")
    expect(patient.locator("#uploadFileForm")).to_be_hidden()
    patient.wait_for_selector("#apptDoctorId option[value='2']", state="attached")
    patient.select_option("#apptDoctorId", "2")
    patient.fill("#apptSymptoms", marker)
    with patient.expect_response(
        lambda r: r.url.endswith("/appointments") and r.request.method == "POST"
    ) as creation:
        patient.click("#apptForm button")
    assert creation.value.status == 201
    aid = creation.value.json()["appointment"]["id"]
    doctor = login("doctor_a", "DoctorA@123")
    row = doctor.locator("#apptsTbody tr").filter(has_text=marker)
    expect(row).to_have_count(1)
    cell = row.locator("td").nth(3)
    assert cell.inner_text() == marker and cell.locator("*").count() == 0
    print(
        "F-08 PASS   Persisted markup displayed literally on doctor dashboard, no child elements",
        flush=True,
    )
    cookies = doctor.context.cookies("http://localhost:5000/api")
    assert any(
        c["name"] == "auth_token" and c["httpOnly"] and c["sameSite"] == "Strict"
        for c in cookies
    )
    assert "auth_token" not in doctor.evaluate("document.cookie")
    print(
        "F-01 PASS   Session cookie present, HttpOnly and invisible to dashboard JavaScript",
        flush=True,
    )
    expect(doctor.locator("#adminPanel")).to_be_hidden()
    print(
        "CHAIN PASS  No markup interpretation or readable session. Doctor admin panel hidden",
        flush=True,
    )
    phone = doctor.input_value("#profPhone")
    foreign = doctor.context.new_page()
    foreign.route(
        "http://localhost:8000/probe",
        lambda r: r.fulfill(
            status=200,
            body="<title>Origin policy check</title>",
            content_type="text/html",
        ),
    )
    foreign.goto("http://localhost:8000/probe")
    outcome = foreign.evaluate("""async () => {
        const target = 'http://localhost:5000/api/users/me';
        const check = async options => {
            try {return (await fetch(target,{credentials:'include', ...options})).status}
            catch(error){return error.name}
        };
        return [await check({}), await check({method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({phone:'demo-should-not-save'})})];
    }""")
    assert outcome == ["TypeError", "TypeError"], outcome
    doctor.reload()
    expect(doctor.locator("#userBanner")).to_contain_text("doctor")
    assert doctor.input_value("#profPhone") == phone
    print(
        "F-09 PASS   Cross-origin update blocked and original profile value persisted",
        flush=True,
    )
    print(
        "F-10 PASS   Chromium blocked a separate origin from reading the authenticated response",
        flush=True,
    )
    row.get_by_role("button", name="Confirm", exact=True).click()
    row.get_by_role("button", name="Complete", exact=True).click()
    expect(row).to_contain_text("COMPLETED")
    doctor.fill("#recApptId", str(aid))
    doctor.fill("#recDiag", "Synthetic test")
    doctor.fill("#recPresc", "Demo")
    doctor.fill("#recNotes", "Private staff notes")
    doctor.click("#createRecordForm button")
    expect(row).to_contain_text("RECORD_ISSUED")
    rid = doctor.input_value("#viewRecordId")
    doctor.fill("#uploadRecId", rid)
    sample = Path(__file__).parent / "fixtures/sample.pdf"
    doctor.set_input_files("#uploadFileInput", sample)
    doctor.click("#uploadFileForm button")
    expect(doctor.locator("#dashAlert")).to_contain_text("Uploaded file")
    patient.fill("#viewRecordId", rid)
    patient.click("#viewRecordBtn")
    expect(patient.locator("#recordOutput")).to_contain_text("Synthetic test")
    expect(patient.locator("#recordOutput")).not_to_contain_text("Private staff notes")
    with patient.expect_download() as download:
        patient.locator("#recordFilesLinks a").first.click()
    assert download.value.path().read_bytes() == sample.read_bytes()
    print(
        "UI    PASS   Patient booking, doctor confirmation, completion, record, PDF and owner download",
        flush=True,
    )
    doctor.click("#logoutBtn")
    doctor.wait_for_url("**/index.html")
    admin = login("admin", "Admin@123")
    admin.click("#loadAuditLogsBtn")
    expect(admin.locator("#adminOutput table")).to_be_visible()
    assert not issues, issues
    print(
        "UI    PASS   Doctor logout and authorized audit table. No uncaught page errors",
        flush=True,
    )
    browser.close()
