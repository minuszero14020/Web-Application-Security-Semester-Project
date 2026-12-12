from flask import Blueprint, g, jsonify, request

from auth import token_required
from db import get_db_connection, log_audit, serialize_row, serialize_rows

appointments_bp = Blueprint("appointments", __name__, url_prefix="/api/appointments")

VALID_STATUSES = {"REQUESTED", "CONFIRMED", "COMPLETED", "RECORD_ISSUED"}


@appointments_bp.route("", methods=["GET"])
@token_required
def list_appointments():
    """List clinic appointments for the current user or query filter."""
    role = g.current_user.get("role")
    user_id = g.current_user.get("user_id")
    filter_patient_id = request.args.get("patient_id")
    filter_doctor_id = request.args.get("doctor_id")

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        base_query = """
            SELECT a.*,
                   p.full_name AS patient_name, p.username AS patient_username,
                   d.full_name AS doctor_name, d.specialization AS doctor_specialization
            FROM appointments a
            JOIN users p ON a.patient_id = p.id
            JOIN users d ON a.doctor_id = d.id
        """
        conditions, params = [], []
        if role == "patient":
            conditions.append("a.patient_id = %s")
            params.append(user_id)
        elif role == "doctor":
            conditions.append("a.doctor_id = %s")
            params.append(user_id)
        elif role != "admin":
            return jsonify({"error": "Forbidden"}), 403
        if filter_patient_id:
            conditions.append("a.patient_id = %s")
            params.append(filter_patient_id)
        if filter_doctor_id:
            conditions.append("a.doctor_id = %s")
            params.append(filter_doctor_id)
        cursor.execute(
            base_query
            + (" WHERE " + " AND ".join(conditions) if conditions else "")
            + " ORDER BY a.id DESC",
            tuple(params),
        )

        appointments = serialize_rows(cursor.fetchall())
    finally:
        cursor.close()
        conn.close()

    return jsonify({"appointments": appointments}), 200


@appointments_bp.route("", methods=["POST"])
@token_required
def create_appointment():
    """Create a new appointment request."""
    data = request.get_json(force=True, silent=True) or {}
    if g.current_user["role"] != "patient" or (
        data.get("patient_id")
        and str(data["patient_id"]) != str(g.current_user["user_id"])
    ):
        return jsonify({"error": "Forbidden"}), 403
    patient_id = g.current_user["user_id"]
    doctor_id = data.get("doctor_id")
    appointment_date = data.get("appointment_date") or "2026-12-05 10:00:00"
    symptoms = data.get("symptoms") or ""

    if (
        not doctor_id
        or not isinstance(symptoms, str)
        or not symptoms.strip()
        or len(symptoms) > 12000
    ):
        return jsonify({"error": "doctor_id and symptoms are required"}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT id FROM users WHERE id=%s AND role='doctor'", (doctor_id,)
        )
        if not cursor.fetchone():
            return jsonify({"error": "Doctor not found"}), 400
        cursor.execute(
            """
            INSERT INTO appointments (patient_id, doctor_id, appointment_date, symptoms, status)
            VALUES (%s, %s, %s, %s, 'REQUESTED')
            """,
            (patient_id, doctor_id, appointment_date, symptoms),
        )
        conn.commit()
        appt_id = cursor.lastrowid
        cursor.execute("SELECT * FROM appointments WHERE id = %s", (appt_id,))
        appointment = serialize_row(cursor.fetchone())
    finally:
        cursor.close()
        conn.close()

    log_audit(
        g.current_user["user_id"],
        "APPOINTMENT_CREATED",
        "appointment",
        appt_id,
        request.remote_addr,
        f"Created appointment #{appt_id} with doctor #{doctor_id}",
    )
    return (
        jsonify({"message": "Appointment requested", "appointment": appointment}),
        201,
    )


@appointments_bp.route("/<int:appt_id>/status", methods=["PATCH"])
@token_required
def update_appointment_status(appt_id):
    """Update an appointment's clinical workflow status."""
    data = request.get_json(force=True, silent=True) or {}
    new_status = str(data.get("status") or "").strip().upper()

    if new_status not in VALID_STATUSES:
        return (
            jsonify({"error": f"status must be one of {sorted(VALID_STATUSES)}"}),
            400,
        )

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM appointments WHERE id = %s", (appt_id,))
        appt = cursor.fetchone()
        if not appt:
            return jsonify({"error": "Appointment not found"}), 404

        user = g.current_user
        if user["role"] != "admin" and not (
            user["role"] == "doctor" and appt["doctor_id"] == user["user_id"]
        ):
            return jsonify({"error": "Forbidden"}), 403
        if (appt["status"], new_status) not in {
            ("REQUESTED", "CONFIRMED"),
            ("CONFIRMED", "COMPLETED"),
        }:
            return jsonify({"error": "Invalid workflow transition"}), 409
        cursor.execute(
            "UPDATE appointments SET status = %s WHERE id = %s AND status = %s",
            (new_status, appt_id, appt["status"]),
        )
        if cursor.rowcount != 1:
            return jsonify({"error": "Appointment changed concurrently"}), 409
        conn.commit()
        cursor.execute("SELECT * FROM appointments WHERE id = %s", (appt_id,))
        updated = serialize_row(cursor.fetchone())
    finally:
        cursor.close()
        conn.close()

    log_audit(
        g.current_user["user_id"],
        "APPOINTMENT_STATUS_UPDATED",
        "appointment",
        appt_id,
        request.remote_addr,
        f"Appointment #{appt_id} moved from {appt['status']} to {new_status}",
    )
    return jsonify({"message": "Status updated", "appointment": updated}), 200
