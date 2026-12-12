import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ["JWT_SECRET"] = "a-long-test-only-secret-that-is-not-used-in-production"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))
import jwt
from app import app
from config import Config


class Cursor:
    def __init__(self, user):
        self.user = user
        self.sql = ""
        self.params = ()

    def execute(self, sql, params=()):
        self.sql, self.params = sql, params

    def fetchone(self):
        if "auth_sessions" in self.sql:
            return self.user
        if "medical_records r" in self.sql:
            return {
                "id": 1,
                "patient_id": 10,
                "doctor_id": 20,
                "internal_notes": "private",
            }
        return None

    def fetchall(self):
        return []

    def close(self):
        pass


class Conn:
    def __init__(self, user):
        self.user = user

    def cursor(self, **kwargs):
        return Cursor(self.user)

    def close(self):
        pass


class SecurityTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def login_as(self, uid, role):
        token = jwt.encode(
            {"user_id": uid, "jti": "test", "exp": 4102444800},
            Config.JWT_SECRET,
            algorithm="HS256",
        )
        self.client.set_cookie("auth_token", token)
        return patch(
            "auth.get_db_connection",
            return_value=Conn({"id": uid, "role": role, "username": "test"}),
        )

    def test_registration_rejects_privileged_fields(self):
        body = dict(
            username="demo",
            email="demo@example.org",
            full_name="Demo",
            password="test-only",
        )
        for key, value in (("role", "admin"), ("assigned_doctor_id", 3)):
            with self.subTest(field=key):
                response = self.client.post(
                    "/api/auth/register", json={**body, key: value}
                )
                self.assertEqual(response.status_code, 400)

    def test_untrusted_origin_blocked(self):
        r = self.client.get("/api/health", headers={"Origin": "http://evil.example"})
        self.assertEqual(r.status_code, 403)
        self.assertNotIn("Access-Control-Allow-Origin", r.headers)

    def test_trusted_origin_allowed(self):
        r = self.client.get(
            "/api/health", headers={"Origin": Config.CORS_ALLOWED_ORIGIN}
        )
        self.assertEqual(
            r.headers.get("Access-Control-Allow-Origin"), Config.CORS_ALLOWED_ORIGIN
        )

    def test_cookie_state_change_requires_origin(self):
        self.client.set_cookie("auth_token", "anything")
        self.assertEqual(
            self.client.put("/api/users/me", json={"phone": "x"}).status_code, 403
        )

    def test_patient_cannot_access_admin(self):
        with self.login_as(11, "patient"):
            self.assertEqual(self.client.get("/api/admin/users").status_code, 403)

    def test_cross_patient_record_denied(self):
        with self.login_as(11, "patient"), patch(
            "routes_records.get_db_connection", return_value=Conn(None)
        ):
            self.assertEqual(self.client.get("/api/records/1").status_code, 403)

    def test_own_record_hides_internal_notes(self):
        with self.login_as(10, "patient"), patch(
            "routes_records.get_db_connection", return_value=Conn(None)
        ):
            r = self.client.get("/api/records/1")
            self.assertEqual(r.status_code, 200)
            self.assertNotIn("internal_notes", r.json["record"])

    def test_untrusted_origin_preflight(self):
        self.assertEqual(
            self.client.options(
                "/api/users/me", headers={"Origin": "http://evil.example"}
            ).status_code,
            403,
        )

    def test_parameter_binding(self):
        from unittest.mock import MagicMock

        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.fetchall.return_value = []
        marker = "O'Neil"
        with patch("routes_users.get_db_connection", return_value=connection):
            result = self.client.get("/api/doctors", query_string={"q": marker})
        self.assertEqual(result.status_code, 200)
        stmt, args = cursor.execute.call_args.args
        self.assertNotIn(marker, stmt)
        self.assertEqual(args, ("%O'Neil%", "%O'Neil%"))

    def test_reject_legacy_secret(self):
        import subprocess

        proc = subprocess.run(
            [sys.executable, "-c", "import config"],
            cwd=Path(__file__).resolve().parents[1] / "api",
            env=dict(os.environ, JWT_SECRET="clinic_dev_key"),
            capture_output=True,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn(b"JWT_SECRET must", proc.stderr)

    def test_injection_sink_removed(self):
        dashboard = (
            Path(__file__).resolve().parents[1] / "frontend/dashboard.js"
        ).read_text()
        self.assertIn("tdSymptoms.textContent = appt.symptoms", dashboard)


if __name__ == "__main__":
    unittest.main()
