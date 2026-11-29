from flask import Blueprint, g, jsonify, request

from auth import hash_password, token_required
from db import get_db_connection, log_audit, serialize_row, serialize_rows

users_bp = Blueprint("users", __name__, url_prefix="/api")

EDITABLE_USER_FIELDS = {
    "username",
    "email",
    "full_name",
    "role",
    "specialization",
    "phone",
    "assigned_doctor_id",
}


@users_bp.route("/users/me", methods=["GET"])
@token_required
def get_my_profile():
    """Return the authenticated user's profile record."""
    user_id = g.current_user["user_id"]
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        # [INTENTIONAL VULN #6]: Returns all columns including password_hash.
        cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
        user = cursor.fetchone()
    finally:
        cursor.close()
        conn.close()

    if not user:
        return jsonify({"error": "User not found"}), 404
    return jsonify({"user": serialize_row(user)}), 200


@users_bp.route("/users/me", methods=["PUT"])
@token_required
def update_my_profile():
    """Update profile fields for the authenticated user."""
    # [INTENTIONAL VULN #9]: Cookie-authenticated PUT route lacks CSRF token verification.
    user_id = g.current_user["user_id"]
    data = request.get_json(force=True, silent=True) or {}

    updates = []
    values = []
    # [INTENTIONAL VULN #6]: Dynamic field binding permits updating privileged fields such as role.
    for key, val in data.items():
        if key == "password" and val:
            updates.append("password_hash = %s")
            values.append(hash_password(str(val)))
        elif key in EDITABLE_USER_FIELDS:
            updates.append(f"{key} = %s")
            values.append(val)

    if not updates:
        return jsonify({"error": "No updatable fields provided"}), 400

    values.append(user_id)
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        sql = f"UPDATE users SET {', '.join(updates)} WHERE id = %s"
        cursor.execute(sql, tuple(values))
        conn.commit()
        cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
        updated_user = serialize_row(cursor.fetchone())
    finally:
        cursor.close()
        conn.close()

    log_audit(
        user_id,
        "PROFILE_UPDATED",
        "user",
        user_id,
        request.remote_addr,
        f"Updated fields: {', '.join(data.keys())}",
    )
    return jsonify({"message": "Profile updated", "user": updated_user}), 200


@users_bp.route("/doctors", methods=["GET"])
def search_doctors():
    """Search clinic doctors by name or specialization."""
    q = request.args.get("q", "")
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        # [INTENTIONAL VULN #7]: Direct string interpolation in SQL LIKE query allows SQL injection.
        sql = (
            "SELECT id, username, full_name, email, specialization, phone "
            f"FROM users WHERE role = 'doctor' AND (full_name LIKE '%{q}%' OR specialization LIKE '%{q}%') "
            "ORDER BY id ASC"
        )
        cursor.execute(sql)
        doctors = serialize_rows(cursor.fetchall())
    except Exception as exc:
        return jsonify({"error": f"Database query failed: {exc}"}), 500
    finally:
        cursor.close()
        conn.close()

    return jsonify({"doctors": doctors}), 200

