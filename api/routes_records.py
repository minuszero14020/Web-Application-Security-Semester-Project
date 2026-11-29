import os
from flask import Blueprint, g, jsonify, request, send_file

from auth import token_required
from config import Config
from db import get_db_connection, log_audit, serialize_row, serialize_rows

records_bp = Blueprint("records", __name__, url_prefix="/api")


@records_bp.route("/records", methods=["POST"])
@token_required
def create_record():
    """Create a medical record linked to an appointment."""
    data = request.get_json(force=True, silent=True) or {}
    appointment_id = data.get("appointment_id")
    diagnosis = (data.get("diagnosis") or "").strip()
    prescription = (data.get("prescription") or "").strip()
    internal_notes = data.get("internal_notes")

    if not appointment_id or not diagnosis or not prescription:
        return jsonify({"error": "appointment_id, diagnosis, and prescription are required"}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM appointments WHERE id = %s", (appointment_id,))
        appt = cursor.fetchone()
        if not appt:
            return jsonify({"error": "Appointment not found"}), 404

        # [INTENTIONAL VULN #4 & #12]: Skips doctor assignment verification and appointment COMPLETED state check.
        doctor_id = g.current_user.get("user_id")
        cursor.execute(
            """
            INSERT INTO medical_records (appointment_id, patient_id, doctor_id, diagnosis, prescription, internal_notes)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (appointment_id, appt["patient_id"], doctor_id, diagnosis, prescription, internal_notes),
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
        # [INTENTIONAL VULN #3, #4, #6]: Missing patient ownership and doctor assignment checks; returns internal_notes.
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

        cursor.execute(
            "SELECT id, record_id, uploaded_by, original_filename, mime_type, created_at FROM lab_files WHERE record_id = %s ORDER BY id DESC",
            (record_id,),
        )
        files = serialize_rows(cursor.fetchall())
    finally:
        cursor.close()
        conn.close()

    result = serialize_row(record)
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
        cursor.execute("SELECT id FROM medical_records WHERE id = %s", (record_id,))
        if not cursor.fetchone():
            return jsonify({"error": "Medical record not found"}), 404

        os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
        # [INTENTIONAL VULN #11]: Trusts client-supplied filename and MIME type without sanitization or allowlist.
        original_filename = uploaded.filename
        mime_type = uploaded.content_type or "application/octet-stream"
        dest_path = os.path.join(Config.UPLOAD_FOLDER, original_filename)
        uploaded.save(dest_path)

        cursor.execute(
            """
            INSERT INTO lab_files (record_id, uploaded_by, original_filename, stored_path, mime_type)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (record_id, g.current_user["user_id"], original_filename, original_filename, mime_type),
        )
        conn.commit()
        file_id = cursor.lastrowid
        cursor.execute("SELECT * FROM lab_files WHERE id = %s", (file_id,))
        lab_file = serialize_row(cursor.fetchone())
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
        # [INTENTIONAL VULN #3 & #4]: No record ownership or doctor assignment check on file download.
        cursor.execute("SELECT * FROM lab_files WHERE id = %s", (file_id,))
        lab_file = cursor.fetchone()
    finally:
        cursor.close()
        conn.close()

    if not lab_file:
        return jsonify({"error": "File not found"}), 404

    # [INTENTIONAL VULN #11]: Allows overriding path via query string and joins without realpath containment check.
    requested_path = request.args.get("path") or lab_file["stored_path"]
    target_path = os.path.join(Config.UPLOAD_FOLDER, requested_path)
    if not os.path.exists(target_path):
        return jsonify({"error": f"File missing on disk: {target_path}"}), 404

    return send_file(target_path, as_attachment=False)

