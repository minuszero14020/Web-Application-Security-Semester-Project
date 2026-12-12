from flask import Blueprint, g, jsonify, request

from auth import hash_password, token_required, csrf_token
from db import get_db_connection, log_audit, serialize_row, serialize_rows

users_bp = Blueprint("users", __name__, url_prefix="/api")

EDITABLE_USER_FIELDS = {
    "username",
    "email",
    "full_name",
    "phone",
}


@users_bp.route("/users/me", methods=["GET"])
@token_required
def get_my_profile():
    """Return the authenticated user's profile record."""
    user_id = g.current_user["user_id"]
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT id, username, email, full_name, role, specialization, phone, assigned_doctor_id, created_at FROM users WHERE id = %s",
            (user_id,),
        )
        user = cursor.fetchone()
    finally:
        cursor.close()
        conn.close()

    if not user:
        return jsonify({"error": "User not found"}), 404
    return (
        jsonify(
            {
                "user": serialize_row(user),
                "csrf_token": csrf_token(g.current_user["jti"]),
            }
        ),
        200,
    )


@users_bp.route("/users/me", methods=["PUT"])
@token_required
def update_my_profile():
    """Update profile fields for the authenticated user."""
    user_id = g.current_user["user_id"]
    data = request.get_json(force=True, silent=True) or {}

    if set(data) - (EDITABLE_USER_FIELDS | {"password"}):
        return jsonify({"error": "Field not editable"}), 400

    limits = {
        "username": 64,
        "email": 120,
        "full_name": 120,
        "phone": 30,
        "password": 256,
    }
    if any(
        not isinstance(v, str) or len(v) > limits[k] or (k != "phone" and not v.strip())
        for k, v in data.items()
    ):
        return jsonify({"error": "Invalid profile field"}), 400
    if "@" in data.get("username", "") or (
        "email" in data and "@" not in data["email"]
    ):
        return jsonify({"error": "Invalid username or email"}), 400
    updates = []
    values = []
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
        if "password" in data:
            cursor.execute(
                "DELETE FROM auth_sessions WHERE user_id=%s AND jti<>%s",
                (user_id, g.current_user["jti"]),
            )
        conn.commit()
        cursor.execute(
            "SELECT id, username, email, full_name, role, specialization, phone, assigned_doctor_id, created_at FROM users WHERE id = %s",
            (user_id,),
        )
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
        sql = (
            "SELECT id, full_name, email, specialization "
            "FROM users WHERE role = 'doctor' AND (full_name LIKE %s OR specialization LIKE %s) "
            "ORDER BY id ASC"
        )
        cursor.execute(sql, (f"%{q}%", f"%{q}%"))
        doctors = serialize_rows(cursor.fetchall())
    except Exception as exc:
        return jsonify({"error": "Database query failed"}), 500
    finally:
        cursor.close()
        conn.close()

    return jsonify({"doctors": doctors}), 200
