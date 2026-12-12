from datetime import datetime, timedelta, timezone
import secrets
import hashlib
import hmac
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
        "jti": secrets.token_urlsafe(32),
        "user_id": user["id"],
        "username": user["username"],
        "role": user["role"],
        "exp": datetime.now(timezone.utc) + timedelta(hours=Config.JWT_EXP_HOURS),
    }
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO auth_sessions (jti, user_id, expires_at) VALUES (%s, %s, %s)",
            (payload["jti"], user["id"], payload["exp"].replace(tzinfo=None)),
        )
        conn.commit()
    finally:
        cur.close()
        conn.close()
    return jwt.encode(
        payload, Config.JWT_SECRET, algorithm=Config.JWT_ALGORITHM
    ), csrf_token(payload["jti"])


def csrf_token(jti):
    """A session-bound value distinct from the HttpOnly authentication token."""
    return hmac.new(
        Config.JWT_SECRET.encode(), ("csrf:" + jti).encode(), hashlib.sha256
    ).hexdigest()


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
            payload = jwt.decode(
                token,
                Config.JWT_SECRET,
                algorithms=[Config.JWT_ALGORITHM],
                options={"require": ["exp", "jti", "user_id"]},
            )
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Token expired"}), 401
        except jwt.InvalidTokenError:
            return jsonify({"error": "Invalid token"}), 401

        conn = get_db_connection()
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute(
                "SELECT u.id, u.username, u.role FROM auth_sessions s JOIN users u ON u.id=s.user_id WHERE s.jti=%s AND s.user_id=%s AND s.expires_at > UTC_TIMESTAMP()",
                (payload.get("jti"), payload.get("user_id")),
            )
            user = cur.fetchone()
        finally:
            cur.close()
            conn.close()
        if not user:
            return jsonify({"error": "Session revoked"}), 401
        payload.update(user_id=user["id"], username=user["username"], role=user["role"])
        if request.cookies.get("auth_token") and request.method in {
            "POST",
            "PUT",
            "PATCH",
            "DELETE",
        }:
            supplied = request.headers.get("X-CSRF-Token", "")
            if not hmac.compare_digest(
                supplied.encode(), csrf_token(payload["jti"]).encode()
            ):
                return jsonify({"error": "Invalid CSRF token. Reload the page."}), 403
        g.current_user = payload
        return fn(*args, **kwargs)

    return wrapper


@auth_bp.route("/register", methods=["POST"])
def register():
    """Register a new clinic patient account."""
    data = request.get_json(force=True, silent=True) or {}
    if not isinstance(data, dict) or not all(isinstance(v, str) for v in data.values()):
        return jsonify({"error": "Expected text fields"}), 400
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip()
    password = data.get("password") or ""
    full_name = (data.get("full_name") or "").strip()
    phone = (data.get("phone") or "").strip() or None
    if set(data) - {"username", "email", "password", "full_name", "phone"}:
        return jsonify({"error": "Unsupported registration field"}), 400
    # The clinic selects the default care provider. Booking a visit is separate.

    if not username or not email or not password or not full_name:
        return (
            jsonify({"error": "username, email, password, and full_name are required"}),
            400,
        )

    if (
        "@" in username
        or "@" not in email
        or len(username) > 64
        or len(email) > 120
        or len(full_name) > 120
        or len(phone or "") > 30
    ):
        return jsonify({"error": "Invalid registration details"}), 400
    pw_hash = hash_password(password)
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id FROM users WHERE role='doctor' ORDER BY id LIMIT 1")
        provider = cursor.fetchone()
        assigned_doctor_id = provider["id"] if provider else None
        cursor.execute(
            "SELECT id FROM users WHERE username = %s OR email = %s LIMIT 1",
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
        cursor.execute(
            "SELECT id, username, email, full_name, role, phone, assigned_doctor_id FROM users WHERE id = %s",
            (user_id,),
        )
        user = serialize_row(cursor.fetchone())
    finally:
        cursor.close()
        conn.close()

    log_audit(
        user_id,
        "USER_REGISTERED",
        "user",
        user_id,
        request.remote_addr,
        f"Registered patient {username}",
    )
    return jsonify({"message": "Registration successful", "user": user}), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    """Authenticate a user and set a cookie-based JWT session."""
    data = request.get_json(force=True, silent=True) or {}
    if not isinstance(data, dict) or not all(isinstance(v, str) for v in data.values()):
        return jsonify({"error": "Expected text fields"}), 400
    identifier = (data.get("username") or data.get("email") or "").strip()
    password = data.get("password") or ""

    if not identifier or not password:
        return jsonify({"error": "Username/email and password are required"}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT * FROM users WHERE username = %s OR email = %s LIMIT 1",
            (identifier, identifier),
        )
        user = cursor.fetchone()
        # Serialize attempts by both network address and canonical account.
        # Closing a denied or failed transaction rolls back uncommitted writes.
        identity = str(user["id"]) if user else "unknown:" + identifier.casefold()
        buckets = sorted(
            hashlib.sha256(v.encode()).hexdigest()
            for v in ("ip:" + str(request.remote_addr), "account:" + identity)
        )
        for bucket in buckets:
            cursor.execute(
                "INSERT INTO login_limits (bucket, failures, expires_at) "
                "VALUES (%s, 0, UTC_TIMESTAMP() + INTERVAL 15 MINUTE) "
                "ON DUPLICATE KEY UPDATE failures=failures",
                (bucket,),
            )
            cursor.execute(
                "SELECT failures, TIMESTAMPDIFF(SECOND, UTC_TIMESTAMP(), expires_at) AS remaining "
                "FROM login_limits WHERE bucket=%s FOR UPDATE",
                (bucket,),
            )
            state = cursor.fetchone()
            if state["remaining"] <= 0:
                cursor.execute(
                    "UPDATE login_limits SET failures=0, expires_at=UTC_TIMESTAMP() "
                    "+ INTERVAL 15 MINUTE WHERE bucket=%s",
                    (bucket,),
                )
            elif state["failures"] >= 10:
                return (
                    jsonify({"error": "Too many attempts. Try again later."}),
                    429,
                    {"Retry-After": str(state["remaining"])},
                )
        valid = user and verify_password(user["password_hash"], password)
        if not valid:
            cursor.execute(
                "UPDATE login_limits SET failures=failures+1 WHERE bucket IN (%s,%s)",
                tuple(buckets),
            )
            conn.commit()
        else:
            conn.rollback()
    finally:
        cursor.close()
        conn.close()

    if not valid:
        log_audit(
            user["id"] if user else None,
            "LOGIN_FAILED",
            "user",
            user["id"] if user else None,
            request.remote_addr,
            "Invalid credentials",
        )
        return jsonify({"error": "Invalid credentials"}), 401

    token, csrf = issue_jwt(user)
    log_audit(
        user["id"],
        "LOGIN_SUCCESS",
        "user",
        user["id"],
        request.remote_addr,
        f"Logged in as {user['username']}",
    )

    resp = make_response(
        jsonify(
            {
                "message": "Login successful",
                "csrf_token": csrf,
                "user": serialize_row(
                    {k: v for k, v in user.items() if k != "password_hash"}
                ),
            }
        ),
        200,
    )
    resp.set_cookie(
        "auth_token",
        token,
        httponly=True,
        secure=Config.COOKIE_SECURE,
        samesite="Strict",
        path="/",
        max_age=Config.JWT_EXP_HOURS * 3600,
    )
    return resp


@auth_bp.route("/logout", methods=["POST"])
@token_required
def logout():
    """Revoke the current session and clear its cookie."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            "DELETE FROM auth_sessions WHERE jti = %s", (g.current_user["jti"],)
        )
        conn.commit()
    finally:
        cur.close()
        conn.close()
    resp = make_response(jsonify({"message": "Logged out"}), 200)
    resp.delete_cookie("auth_token", path="/")
    return resp
