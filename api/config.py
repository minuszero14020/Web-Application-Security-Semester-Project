import os


class Config:
    DB_HOST = os.getenv("DB_HOST", "db")
    DB_PORT = int(os.getenv("DB_PORT", "3306"))
    DB_NAME = os.getenv("MYSQL_DATABASE", "clinic_portal")
    DB_USER = os.getenv("MYSQL_USER", "clinic_user")
    DB_PASSWORD = os.getenv("MYSQL_PASSWORD", "")

    JWT_SECRET = os.getenv("JWT_SECRET", "")
    if len(JWT_SECRET) < 32 or JWT_SECRET.startswith("replace-with-"):
        raise RuntimeError(
            "JWT_SECRET must be a unique secret of at least 32 characters"
        )
    COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"
    JWT_ALGORITHM = "HS256"
    JWT_EXP_HOURS = 24

    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", os.path.join(BASE_DIR, "uploads"))
    CORS_ALLOWED_ORIGIN = os.getenv("CORS_ALLOWED_ORIGIN", "http://localhost:3000")
