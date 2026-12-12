"""Create local demo secrets without replacing an existing configuration."""

from pathlib import Path
import secrets
import os

root = Path(__file__).resolve().parent
template = (root / ".env.example").read_text(encoding="utf-8")
for key in ("MYSQL_ROOT_PASSWORD", "MYSQL_PASSWORD", "JWT_SECRET"):
    template = template.replace(key + "=\n", key + "=" + secrets.token_hex(32) + "\n")
try:
    fd = os.open(root / ".env", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
except FileExistsError:
    raise SystemExit(
        "Existing .env preserved. Use its credentials for the existing database."
    )
with os.fdopen(fd, "w", encoding="utf-8") as output:
    output.write(template)
print("Created .env for a new local demo. Keep it private.")
