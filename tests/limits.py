"""Isolated fixture check inside the demo API environment. No credential guessing."""

import hashlib, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))
if __file__ == "<stdin>":
    sys.path.insert(0, str(Path.cwd()))
from app import app
from db import get_db_connection
from config import Config
import secrets

# Keep the fixture away from ordinary IP and user buckets.
addr = "192.0.2.117"
key = hashlib.sha256(("ip:" + addr).encode()).hexdigest()
name = "fixture_" + secrets.token_hex(6)
identifier = hashlib.sha256(("account:unknown:" + name).encode()).hexdigest()
db = get_db_connection()
cur = db.cursor()
client = app.test_client()


def submit():
    return client.post(
        "/api/auth/login",
        environ_base={"REMOTE_ADDR": addr},
        json={"username": name, "password": "invalid-test-value"},
        headers={"Origin": Config.CORS_ALLOWED_ORIGIN},
    )


try:
    cur.execute(
        "INSERT INTO login_limits (bucket,failures,expires_at) VALUES (%s,9,UTC_TIMESTAMP()+INTERVAL 15 MINUTE)",
        (key,),
    )
    db.commit()
    assert submit().status_code == 401
    cur.execute("SELECT failures FROM login_limits WHERE bucket=%s", (key,))
    assert cur.fetchone()[0] == 10
    db.commit()
    blocked = submit()
    assert blocked.status_code == 429 and 0 < int(blocked.headers["Retry-After"]) <= 900
    print(
        "F-02 PASS   Synthetic counter 9 to 10 after one rejection. Next request 429 with Retry-After"
    )
    cur.execute(
        "UPDATE login_limits SET expires_at=UTC_TIMESTAMP()-INTERVAL 1 SECOND WHERE bucket=%s",
        (key,),
    )
    cur.execute("UPDATE login_limits SET failures=10 WHERE bucket=%s", (identifier,))
    db.commit()
    assert submit().status_code == 429
    print("F-02 PASS   Account threshold alone returns 429 after IP window expiry")
    cur.execute(
        "UPDATE login_limits SET expires_at=UTC_TIMESTAMP()-INTERVAL 1 SECOND WHERE bucket=%s",
        (identifier,),
    )
    db.commit()
    assert submit().status_code == 401
    print("F-02 PASS   Expired windows resume normal authentication checks")
finally:
    cur.execute("DELETE FROM login_limits WHERE bucket IN (%s,%s)", (key, identifier))
    db.commit()
    db.close()
