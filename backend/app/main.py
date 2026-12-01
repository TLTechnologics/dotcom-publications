import os
from sqlalchemy.exc import OperationalError
from fastapi.responses import JSONResponse
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text, inspect

try:
    from backend.app.core.config import settings
    from backend.app.core.database import engine, Base, SessionLocal
    from backend.app.seed_data import init_database
    from backend.app.api import (
        auth, users, notifications, search, publication_pages,
        books, authors, categories, publishers, media, landing, settings as site_settings, dashboard, orders
    )
except ImportError:
    from app.core.config import settings
    from app.core.database import engine, Base, SessionLocal
    from app.seed_data import init_database
    from app.api import (
        auth, users, notifications, search, publication_pages,
        books, authors, categories, publishers, media, landing, settings as site_settings, dashboard, orders
    )

def run_safe_migrations():
    """Apply non-destructive schema migrations (e.g. adding columns to existing tables)."""
    additions = {
        "users": {"phone": "VARCHAR(30)", "address": "TEXT", "city": "VARCHAR(120)",
                  "state": "VARCHAR(120)", "pincode": "VARCHAR(12)", "session_version": "INTEGER NOT NULL DEFAULT 0"},
        "activity_logs": {"user_id": "INTEGER", "user_name": "VARCHAR(255)", "ip_address": "VARCHAR(100)"},
        "orders": {"user_id": "INTEGER", "checkout_key": "VARCHAR(36)", "request_hash": "VARCHAR(64)"},
    }
    with engine.begin() as conn:
        if conn.dialect.name == "postgresql":
            conn.execute(text("SELECT pg_advisory_xact_lock(69207361)"))
        Base.metadata.create_all(bind=conn)
        for table, columns in additions.items():
            existing = {c["name"] for c in inspect(conn).get_columns(table)}
            for column, definition in columns.items():
                if column not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {definition}"))
        conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_order_checkout ON orders(user_id, checkout_key)"))

def initialize_database():
    run_safe_migrations()
    with SessionLocal() as db:
        init_database(db)

if settings.LOCAL_STORAGE:
    initialize_database()

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Dotcom Publications Editorial Publishing Platform Admin API"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static file uploads mount
try:
    if settings.LOCAL_STORAGE:
        os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
        app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")
except Exception as e:
    print(f"Static upload mount notice: {e}")

# Include Routers under standard API prefix (/api)
app.include_router(publication_pages.router)
api_prefix = settings.API_V1_STR
app.include_router(auth.router, prefix=api_prefix)
app.include_router(users.router, prefix=api_prefix)
app.include_router(notifications.router, prefix=api_prefix)
app.include_router(search.router, prefix=api_prefix)
app.include_router(dashboard.router, prefix=api_prefix)
app.include_router(books.router, prefix=api_prefix)
app.include_router(authors.router, prefix=api_prefix)
app.include_router(categories.router, prefix=api_prefix)
app.include_router(publishers.router, prefix=api_prefix)
app.include_router(media.router, prefix=api_prefix)
app.include_router(landing.router, prefix=api_prefix)
app.include_router(site_settings.router, prefix=api_prefix)
app.include_router(orders.router, prefix=api_prefix)

@app.get("/")
@app.get("/api/health")
def root():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "operational"}

@app.exception_handler(OperationalError)
async def database_unavailable(request, exc):
    return JSONResponse({"detail": "Database temporarily unavailable. Please try again."}, status_code=503)

if __name__ == "__main__":
    if not settings.LOCAL_STORAGE:
        initialize_database()
