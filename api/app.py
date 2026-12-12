import os
from dotenv import load_dotenv
from mysql.connector import IntegrityError, DataError
from flask import Flask, jsonify, make_response, request

load_dotenv()

from auth import auth_bp  # noqa: E402
from config import Config  # noqa: E402
from routes_admin import admin_bp  # noqa: E402
from routes_appointments import appointments_bp  # noqa: E402
from routes_records import records_bp  # noqa: E402
from routes_users import users_bp  # noqa: E402


def ensure_sample_lab_files():
    """Create baseline sample lab report files referenced by db/seed.sql if missing."""
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
    samples = {
        "patient1_ecg_report.txt": (
            "CLINIC LAB REPORT #1\n"
            "Patient: Ali Raza (patient_1)\n"
            "Doctor: Dr. Ayesha Khan (doctor_a)\n"
            "Test: 12-Lead Resting ECG\n"
            "Result: Normal sinus rhythm, 76 bpm, borderline BP 138/88 mmHg.\n"
        ),
        "patient2_cbc_panel.txt": (
            "CLINIC LAB REPORT #2\n"
            "Patient: Sara Ahmed (patient_2)\n"
            "Doctor: Dr. Bilal Siddiqui (doctor_b)\n"
            "Test: Complete Blood Count & Ferritin\n"
            "Result: Hemoglobin 9.8 g/dL (Low), Serum Ferritin 8 ng/mL.\n"
        ),
    }
    for filename, content in samples.items():
        path = os.path.join(Config.UPLOAD_FOLDER, filename)
        if not os.path.exists(path):
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(content)


def create_app():
    """Application factory for the hardened Clinic Portal REST API."""
    app = Flask(__name__)

    app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
    ensure_sample_lab_files()

    app.register_blueprint(auth_bp)
    app.register_blueprint(users_bp)
    app.register_blueprint(appointments_bp)
    app.register_blueprint(records_bp)
    app.register_blueprint(admin_bp)

    @app.route("/api/health", methods=["GET"])
    def health():
        return jsonify({"status": "ok", "phase": "phase-3-hardened"}), 200

    @app.errorhandler(IntegrityError)
    def conflict(_):
        return jsonify({"error": "Conflicting data"}), 409

    @app.errorhandler(DataError)
    def invalid(_):
        return jsonify({"error": "Invalid data"}), 400

    @app.before_request
    def handle_preflight():
        origin = request.headers.get("Origin")
        if origin and origin != Config.CORS_ALLOWED_ORIGIN:
            return jsonify({"error": "Origin not allowed"}), 403
        if request.method == "OPTIONS":
            return make_response("", 204)
        if (
            request.method in {"POST", "PUT", "PATCH", "DELETE"}
            and request.cookies.get("auth_token")
            and origin != Config.CORS_ALLOWED_ORIGIN
        ):
            return jsonify({"error": "Trusted origin required"}), 403
        if (
            request.method in {"POST", "PUT", "PATCH"}
            and request.endpoint != "records.upload_lab_file"
        ):
            if request.endpoint != "auth.logout":
                body = request.get_json(silent=True)
                if not isinstance(body, dict) or any(
                    isinstance(x, (dict, list)) for x in body.values()
                ):
                    return (
                        jsonify({"error": "Expected a JSON object with scalar fields"}),
                        400,
                    )
        return None

    @app.after_request
    def apply_cors_headers(response):
        origin = request.headers.get("Origin")
        if origin == Config.CORS_ALLOWED_ORIGIN:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Vary"] = "Origin"
            response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers["Access-Control-Allow-Headers"] = (
            "Content-Type, Authorization, X-CSRF-Token"
        )
        response.headers["Access-Control-Allow-Methods"] = (
            "GET, POST, PUT, PATCH, OPTIONS"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        return response

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=(os.getenv("FLASK_ENV") == "development"))
