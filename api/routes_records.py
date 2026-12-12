import os
import uuid
from werkzeug.utils import secure_filename
from flask import Blueprint, g, jsonify, request, send_file

from auth import token_required
from config import Config
from db import get_db_connection, log_audit, serialize_row, serialize_rows


def can_read(record):
    user = g.current_user
    return (
        user["role"] == "admin"
        or (user["role"] == "patient" and record["patient_id"] == user["user_id"])
        or (user["role"] == "doctor" and record["doctor_id"] == user["user_id"])
    )


def can_write(record):
    user = g.current_user
    return user["role"] == "admin" or (
        user["role"] == "doctor" and record["doctor_id"] == user["user_id"]
    )


records_bp = Blueprint("records", __name__, url_prefix="/api")


@records_bp.route("/records", methods=["POST"])
@token_required
def create_record():
    """Create a medical record linked to an appointment."""
    data = request.get_json(force=True, silent=True) or {}
    appointment_id = data.get("appointment_id")
    if any(
        v is not None and (not isinstance(v, str) or len(v) > 12000)
        for v in (
            data.get("diagnosis"),
            data.get("prescription"),
            data.get("internal_notes"),
        )
    ):
        return jsonify({"error": "Invalid record text"}), 400
    diagnosis = (data.get("diagnosis") or "").strip()
    prescription = (data.get("prescription") or "").strip()
    internal_notes = data.get("internal_notes")

    if not appointment_id or not diagnosis or not prescription:
        return (
            jsonify(
                {"error": "appointment_id, diagnosis, and prescription are required"}
            ),
            400,
        )

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT * FROM appointments WHERE id = %s FOR UPDATE", (appointment_id,)
        )
        appt = cursor.fetchone()
        if not appt:
            return jsonify({"error": "Appointment not found"}), 404

        if not can_write(appt):
            return jsonify({"error": "Forbidden"}), 403
        if appt["status"] != "COMPLETED":
            return jsonify({"error": "Appointment must be completed"}), 409
        doctor_id = appt["doctor_id"]
        cursor.execute(
            """
            INSERT INTO medical_records (appointment_id, patient_id, doctor_id, diagnosis, prescription, internal_notes)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                appointment_id,
                appt["patient_id"],
                doctor_id,
                diagnosis,
                prescription,
                internal_notes,
            ),
        )
        record_id = cursor.lastrowid
        cursor.execute(
            "UPDATE appointments SET status = 'RECORD_ISSUED' WHERE id = %s",
            (appointment_id,),
        )
        conn.commit()
        cursor.execute("SELECT * FROM medical_records WHERE id = %s", (record_id,))
        record = serialize_row(cursor.fetchone())
    finally:
        cursor.close()
        conn.close()

    log_audit(
        g.current_user["user_id"],
        "RECORD_CREATED",
        "medical_record",
        record_id,
        request.remote_addr,
        f"Issued medical record #{record_id} for appointment #{appointment_id}",
    )
    return jsonify({"message": "Medical record created", "record": record}), 201


@records_bp.route("/records/<int:record_id>", methods=["GET"])
@token_required
def get_record(record_id):
    """Fetch a single medical record and its attached lab file metadata."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT r.*, p.full_name AS patient_name, d.full_name AS doctor_name
            FROM medical_records r
            JOIN users p ON r.patient_id = p.id
            JOIN users d ON r.doctor_id = d.id
            WHERE r.id = %s
            """,
            (record_id,),
        )
        record = cursor.fetchone()
        if not record:
            return jsonify({"error": "Medical record not found"}), 404

        if not can_read(record):
            return jsonify({"error": "Forbidden"}), 403
        cursor.execute(
            "SELECT id, record_id, uploaded_by, original_filename, mime_type, created_at FROM lab_files WHERE record_id = %s ORDER BY id DESC",
            (record_id,),
        )
        files = serialize_rows(cursor.fetchall())
    finally:
        cursor.close()
        conn.close()

    result = serialize_row(record)
    if g.current_user["role"] == "patient":
        result.pop("internal_notes", None)
    result["files"] = files
    return jsonify({"record": result}), 200


@records_bp.route("/records/<int:record_id>/files", methods=["POST"])
@token_required
def upload_lab_file(record_id):
    """Upload a lab file associated with a medical record."""
    if "file" not in request.files:
        return jsonify({"error": "Multipart form field 'file' is required"}), 400

    uploaded = request.files["file"]
    if not uploaded or not uploaded.filename:
        return jsonify({"error": "No file selected"}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM medical_records WHERE id = %s", (record_id,))
        record = cursor.fetchone()
        if not record:
            return jsonify({"error": "Medical record not found"}), 404
        if not can_write(record):
            return jsonify({"error": "Forbidden"}), 403

        os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
        if (
            "/" in uploaded.filename
            or chr(92) in uploaded.filename
            or len(uploaded.filename) > 180
        ):
            return jsonify({"error": "Invalid file name"}), 400
        original_filename = secure_filename(uploaded.filename)
        ext = os.path.splitext(original_filename)[1].lower()
        head = uploaded.stream.read(8)
        uploaded.stream.seek(0)
        if (
            ext != ".pdf"
            or uploaded.mimetype not in {"application/pdf", "application/octet-stream"}
            or not head.startswith(b"%PDF-")
        ):
            return jsonify({"error": "Only PDF files are accepted"}), 400
        mime_type = "application/pdf"
        stored_name = uuid.uuid4().hex + ".pdf"
        dest_path = os.path.join(Config.UPLOAD_FOLDER, stored_name)
        uploaded.save(dest_path)

        cursor.execute(
            """
            INSERT INTO lab_files (record_id, uploaded_by, original_filename, stored_path, mime_type)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                record_id,
                g.current_user["user_id"],
                original_filename,
                stored_name,
                mime_type,
            ),
        )
        conn.commit()
        file_id = cursor.lastrowid
        cursor.execute(
            "SELECT f.*, r.patient_id, r.doctor_id FROM lab_files f JOIN medical_records r ON r.id=f.record_id WHERE f.id = %s",
            (file_id,),
        )
        row = cursor.fetchone()
        lab_file = serialize_row(
            {
                k: row[k]
                for k in (
                    "id",
                    "record_id",
                    "original_filename",
                    "mime_type",
                    "created_at",
                )
            }
        )
    finally:
        cursor.close()
        conn.close()

    log_audit(
        g.current_user["user_id"],
        "FILE_UPLOADED",
        "lab_file",
        file_id,
        request.remote_addr,
        f"Uploaded {original_filename} to record #{record_id}",
    )
    return jsonify({"message": "Lab file uploaded", "file": lab_file}), 201


@records_bp.route("/files/<int:file_id>", methods=["GET"])
@token_required
def download_lab_file(file_id):
    """Download a lab file by ID."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT f.*, r.patient_id, r.doctor_id FROM lab_files f JOIN medical_records r ON r.id=f.record_id WHERE f.id = %s",
            (file_id,),
        )
        lab_file = cursor.fetchone()
    finally:
        cursor.close()
        conn.close()

    if not lab_file:
        return jsonify({"error": "File not found"}), 404

    if not can_read(lab_file):
        return jsonify({"error": "Forbidden"}), 403
    if "path" in request.args:
        return jsonify({"error": "Path override is not supported"}), 400
    root = os.path.realpath(Config.UPLOAD_FOLDER)
    target_path = os.path.realpath(os.path.join(root, lab_file["stored_path"]))
    if os.path.commonpath([root, target_path]) != root:
        return jsonify({"error": "Invalid stored path"}), 400
    if not os.path.isfile(target_path):
        return jsonify({"error": "File missing"}), 404

    return send_file(
        target_path,
        as_attachment=True,
        download_name=lab_file["original_filename"],
        mimetype="application/octet-stream",
    )
