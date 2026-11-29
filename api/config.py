import os


class Config:
    DB_HOST = os.getenv("DB_HOST", "db")
    DB_PORT = int(os.getenv("DB_PORT", "3306"))
    DB_NAME = os.getenv("MYSQL_DATABASE", "clinic_portal")
    DB_USER = os.getenv("MYSQL_USER", "clinic_user")
    DB_PASSWORD = os.getenv("MYSQL_PASSWORD", "change_me_user")

    # [INTENTIONAL VULN #1]: Weak hardcoded HS256 JWT secret used across the vulnerable branch.
    JWT_SECRET = "clinic_dev_key"
    JWT_ALGORITHM = "HS256"
    JWT_EXP_HOURS = 24

    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", os.path.join(BASE_DIR, "uploads"))
    CORS_ALLOWED_ORIGIN = os.getenv("CORS_ALLOWED_ORIGIN", "http://localhost:3000")

