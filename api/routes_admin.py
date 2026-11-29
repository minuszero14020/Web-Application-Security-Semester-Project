from flask import Blueprint, jsonify

from auth import token_required
from db import get_db_connection, serialize_rows

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


@admin_bp.route("/users", methods=["GET"])
@token_required
def list_all_users():
    """Return all registered clinic users."""
    # [INTENTIONAL VULN #5]: Missing admin role verification on /api/admin/users.
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        # [INTENTIONAL VULN #6]: Exposes password_hash alongside user directory fields.
        cursor.execute(
            """
            SELECT id, username, email, password_hash, full_name, role,
                   specialization, phone, assigned_doctor_id, created_at
            FROM users
            ORDER BY id ASC
            """
        )
        users = serialize_rows(cursor.fetchall())
    finally:
        cursor.close()
        conn.close()

    return jsonify({"users": users}), 200


@admin_bp.route("/audit-logs", methods=["GET"])
@token_required
def list_audit_logs():
    """Return recent security and operational audit logs."""
    # [INTENTIONAL VULN #5]: Missing admin role verification on /api/admin/audit-logs.
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT a.id, a.user_id, u.username, u.role, a.action,
                   a.target_type, a.target_id, a.ip_address, a.details, a.created_at
            FROM audit_logs a
            LEFT JOIN users u ON a.user_id = u.id
            ORDER BY a.id DESC
            LIMIT 200
            """
        )
        logs = serialize_rows(cursor.fetchall())
    finally:
        cursor.close()
        conn.close()

    return jsonify({"audit_logs": logs}), 200

