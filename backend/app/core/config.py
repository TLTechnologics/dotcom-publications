import os
import secrets
from pathlib import Path
from pydantic import BaseModel
from dotenv import load_dotenv

# Load .env file from project root or backend directory
BASE_DIR = Path(__file__).resolve().parent.parent.parent
env_paths = [
    BASE_DIR / ".env",
    BASE_DIR.parent / ".env",
    Path(".env")
]
for p in env_paths:
    if p.exists():
        load_dotenv(p, override=False)
        break

LOCAL = os.getenv("APP_ENV") in {"development", "test"}
def signing_key():
    key = os.getenv("JWT_SECRET_KEY") or (secrets.token_urlsafe(48) if LOCAL else "")
    if len(key.encode()) < 32:
        raise ValueError("Configure JWT_SECRET_KEY with at least 32 random bytes.")
    return key


def normalize_database_url(raw_url: str) -> str:
    if not LOCAL and (not raw_url.startswith(("postgresql://", "postgres://", "postgresql+psycopg2://"))):
        raise ValueError("Production requires a PostgreSQL DATABASE_URL.")
    if not raw_url:
        return "sqlite:///./dotcom_publications.db"
    # Supabase gives postgres:// or postgresql://
    # SQLAlchemy 1.4+ requires postgresql:// or postgresql+psycopg2://
    if raw_url.startswith("postgres://"):
        return raw_url.replace("postgres://", "postgresql+psycopg2://", 1)
    if raw_url.startswith("postgresql://") and not raw_url.startswith("postgresql+"):
        return raw_url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return raw_url

class Settings(BaseModel):
    PROJECT_NAME: str = "Dotcom Publications Admin API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api"
    
    # Supabase PostgreSQL connection string (defaults to SQLite if not provided)
    DATABASE_URL: str = normalize_database_url((os.getenv("SUPABASE_DATABASE_URL") or os.getenv("DATABASE_URL", "")))
    
    # Supabase Storage & API credentials (optional for cloud storage uploads)
    SUPABASE_URL: str = os.getenv("SUPABASE_URL", "")
    # Storage writes require a server-side key. Never fall back to an anonymous key.
    SUPABASE_KEY: str = (os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
                         or os.getenv("SUPABASE_KEY") or "")
    SUPABASE_STORAGE_BUCKET: str = os.getenv("SUPABASE_STORAGE_BUCKET", "media")

    # In serverless Vercel environment, local files can only be written to /tmp
    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", "/tmp/uploads" if os.getenv("VERCEL") else "uploads")
    PUBLIC_SITE_URL: str = os.getenv("PUBLIC_SITE_URL", "http://localhost:5173" if LOCAL else "").rstrip("/")
    LOCAL_STORAGE: bool = LOCAL
    CORS_ORIGINS: list[str] = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173" if LOCAL else "").split(",") if origin.strip() and origin.strip() != "*"]

    # Security & JWT Configuration
    JWT_SECRET_KEY: str = signing_key()
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours session

settings = Settings()
