from flask import Blueprint, g, jsonify, request

from auth import token_required
from db import get_db_connection, log_audit, serialize_row, serialize_rows

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


@admin_bp.route("/users", methods=["GET"])
@token_required
def list_all_users():
    """Return all registered clinic users."""
    if g.current_user.get("role") != "admin":
        return jsonify({"error": "Forbidden"}), 403
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT id, username, email, full_name, role,
                   specialization, phone, assigned_doctor_id, created_at
            FROM users
            ORDER BY id ASC
            """)
        users = serialize_rows(cursor.fetchall())
    finally:
        cursor.close()
        conn.close()

    log_audit(
        g.current_user["user_id"],
        "ADMIN_USERS_READ",
        "users",
        None,
        request.remote_addr,
    )
    return jsonify({"users": users}), 200


@admin_bp.route("/users/<int:user_id>/role", methods=["PATCH"])
@token_required
def change_user_role(user_id):
    """Change a user's role from the admin dashboard workflow."""
    data = request.get_json(silent=True) or {}
    role = data.get("role")
    if user_id == g.current_user["user_id"] and g.current_user["role"] == "admin":
        return jsonify({"error": "Self role changes are disabled"}), 403
    if role not in {"patient", "doctor", "admin"}:
        return jsonify({"error": "role must be patient, doctor, or admin"}), 400

    if g.current_user.get("role") != "admin":
        return jsonify({"error": "Forbidden"}), 403
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id FROM users WHERE id = %s", (user_id,))
        if not cursor.fetchone():
            return jsonify({"error": "User not found"}), 404
        cursor.execute("UPDATE users SET role = %s WHERE id = %s", (role, user_id))
        cursor.execute("DELETE FROM auth_sessions WHERE user_id = %s", (user_id,))
        conn.commit()
        cursor.execute(
            "SELECT id, username, email, full_name, role FROM users WHERE id = %s",
            (user_id,),
        )
        user = serialize_row(cursor.fetchone())
    finally:
        cursor.close()
        conn.close()

    log_audit(
        g.current_user["user_id"],
        "USER_ROLE_CHANGED",
        "user",
        user_id,
        request.remote_addr,
        f"Changed role to {role}",
    )
    return jsonify({"message": "Role updated", "user": user}), 200


@admin_bp.route("/audit-logs", methods=["GET"])
@token_required
def list_audit_logs():
    """Return recent security and operational audit logs."""
    if g.current_user.get("role") != "admin":
        return jsonify({"error": "Forbidden"}), 403
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT a.id, a.user_id, u.username, u.role, a.action,
                   a.target_type, a.target_id, a.ip_address, a.details, a.created_at
            FROM audit_logs a
            LEFT JOIN users u ON a.user_id = u.id
            ORDER BY a.id DESC
            LIMIT 200
            """)
        logs = serialize_rows(cursor.fetchall())
    finally:
        cursor.close()
        conn.close()

    log_audit(
        g.current_user["user_id"],
        "ADMIN_LOGS_READ",
        "audit_logs",
        None,
        request.remote_addr,
    )
    return jsonify({"audit_logs": logs}), 200
