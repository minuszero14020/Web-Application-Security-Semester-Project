from datetime import datetime, timedelta, timezone
from functools import wraps
from flask import Blueprint, g, jsonify, make_response, request
import jwt
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
from db import get_db_connection, log_audit, serialize_row

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def hash_password(password):
    """Hash a plaintext password using PBKDF2-SHA256."""
    return generate_password_hash(password, method="pbkdf2:sha256")


def verify_password(password_hash, password):
    """Verify a plaintext password against a stored PBKDF2-SHA256 hash."""
    return check_password_hash(password_hash, password)


def issue_jwt(user):
    """Create a signed HS256 JWT token for an authenticated user."""
    payload = {
        "user_id": user["id"],
        "username": user["username"],
        "role": user["role"],
        "exp": datetime.now(timezone.utc) + timedelta(hours=Config.JWT_EXP_HOURS),
    }
    return jwt.encode(payload, Config.JWT_SECRET, algorithm=Config.JWT_ALGORITHM)


def token_required(fn):
    """Authenticate requests via JWT auth_token cookie or Bearer token."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        token = request.cookies.get("auth_token")
        if not token:
            auth_header = request.headers.get("Authorization", "")
            if auth_header.startswith("Bearer "):
                token = auth_header.split(" ", 1)[1].strip()

        if not token:
            return jsonify({"error": "Authentication required"}), 401

        try:
            # [INTENTIONAL VULN #1]: Weak HS256 secret and no token revocation list check.
            payload = jwt.decode(
                token, Config.JWT_SECRET, algorithms=[Config.JWT_ALGORITHM]
            )
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Token expired"}), 401
        except jwt.InvalidTokenError:
            return jsonify({"error": "Invalid token"}), 401

        g.current_user = payload
        return fn(*args, **kwargs)

    return wrapper


@auth_bp.route("/register", methods=["POST"])
def register():
    """Register a new clinic patient account."""
    data = request.get_json(force=True, silent=True) or {}
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip()
    password = data.get("password") or ""
    full_name = (data.get("full_name") or "").strip()
    phone = (data.get("phone") or "").strip() or None
    assigned_doctor_id = data.get("assigned_doctor_id") or 2

    if not username or not email or not password or not full_name:
        return jsonify({"error": "username, email, password, and full_name are required"}), 400

    pw_hash = hash_password(password)
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT id FROM users WHERE username = %s OR email = %s",
            (username, email),
        )
        if cursor.fetchone():
            return jsonify({"error": "Username or email already exists"}), 409

        cursor.execute(
            """
            INSERT INTO users (username, email, password_hash, full_name, role, phone, assigned_doctor_id)
            VALUES (%s, %s, %s, %s, 'patient', %s, %s)
            """,
            (username, email, pw_hash, full_name, phone, assigned_doctor_id),
        )
        conn.commit()
        user_id = cursor.lastrowid
        cursor.execute("SELECT id, username, email, full_name, role, phone, assigned_doctor_id FROM users WHERE id = %s", (user_id,))
        user = serialize_row(cursor.fetchone())
    finally:
        cursor.close()
        conn.close()

    log_audit(user_id, "USER_REGISTERED", "user", user_id, request.remote_addr, f"Registered patient {username}")
    return jsonify({"message": "Registration successful", "user": user}), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    """Authenticate a user and set a cookie-based JWT session."""
    # [INTENTIONAL VULN #2]: No rate limiting or account lockout against repeated login attempts.
    data = request.get_json(force=True, silent=True) or {}
    identifier = (data.get("username") or data.get("email") or "").strip()
    password = data.get("password") or ""

    if not identifier or not password:
        return jsonify({"error": "Username/email and password are required"}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT * FROM users WHERE username = %s OR email = %s",
            (identifier, identifier),
        )
        user = cursor.fetchone()
    finally:
        cursor.close()
        conn.close()

    if not user or not verify_password(user["password_hash"], password):
        log_audit(None, "LOGIN_FAILED", "user", identifier, request.remote_addr, f"Failed login for {identifier}")
        return jsonify({"error": "Invalid credentials"}), 401

    token = issue_jwt(user)
    log_audit(user["id"], "LOGIN_SUCCESS", "user", user["id"], request.remote_addr, f"Logged in as {user['username']}")

    # [INTENTIONAL VULN #6]: Returns complete user row including password_hash in login response.
    resp = make_response(
        jsonify(
            {
                "message": "Login successful",
                "token": token,
                "user": serialize_row(user),
            }
        ),
        200,
    )
    # [INTENTIONAL VULN #1 & #9]: auth_token cookie lacks HttpOnly and SameSite=Strict flags.
    resp.set_cookie("auth_token", token, httponly=False, path="/")
    return resp


@auth_bp.route("/logout", methods=["POST"])
def logout():
    """Clear the client session cookie without server-side token revocation."""
    # [INTENTIONAL VULN #1]: Client-only logout; issued JWT remains valid until expiration.
    resp = make_response(jsonify({"message": "Logged out (client cookie cleared)"}), 200)
    resp.delete_cookie("auth_token", path="/")
    return resp

