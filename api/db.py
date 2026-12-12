from datetime import date, datetime
import mysql.connector
from config import Config


def get_db_connection():
    """Create and return a MySQL connection using configured environment settings."""
    return mysql.connector.connect(
        host=Config.DB_HOST,
        port=Config.DB_PORT,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        database=Config.DB_NAME,
        collation="utf8mb4_unicode_ci",
    )


def serialize_row(row):
    """Convert datetime/date fields in a dict row into ISO-8601 strings for JSON serialization."""
    if row is None:
        return None
    out = {}
    for key, val in row.items():
        if isinstance(val, (datetime, date)):
            out[key] = val.isoformat(sep=" ")
        else:
            out[key] = val
    return out


def serialize_rows(rows):
    """Serialize a list of dictionary rows for JSON responses."""
    return [serialize_row(r) for r in rows]


def log_audit(
    user_id, action, target_type=None, target_id=None, ip_address=None, details=None
):
    """Insert an audit log record into audit_logs without disrupting caller transactions."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO audit_logs (user_id, action, target_type, target_id, ip_address, details)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                user_id,
                action,
                target_type,
                str(target_id) if target_id is not None else None,
                ip_address,
                details,
            ),
        )
        conn.commit()
    except Exception:
        if conn:
            conn.rollback()
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
