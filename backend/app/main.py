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
        "site_settings": {"customer_theme": "VARCHAR(40) NOT NULL DEFAULT 'heritage'"},
        "users": {"phone": "VARCHAR(30)", "address": "TEXT", "city": "VARCHAR(120)",
                  "state": "VARCHAR(120)", "pincode": "VARCHAR(12)", "session_version": "INTEGER NOT NULL DEFAULT 0"},
        "activity_logs": {"user_id": "INTEGER", "user_name": "VARCHAR(255)", "ip_address": "VARCHAR(100)"},
        "orders": {"user_id": "INTEGER", "checkout_key": "VARCHAR(36)", "request_hash": "VARCHAR(64)"},
        "authors": {"is_draft": "BOOLEAN NOT NULL DEFAULT FALSE"},
        "publishers": {"is_draft": "BOOLEAN NOT NULL DEFAULT FALSE"},
        "categories": {"is_draft": "BOOLEAN NOT NULL DEFAULT FALSE"},
        "books": {"cost_price": "NUMERIC(10,2)", "discount_percent": "NUMERIC(5,2) NOT NULL DEFAULT 0",
                  "stock_quantity": "INTEGER"},
        "order_items": {"unit_cost": "NUMERIC(10,2)", "publisher_id_at_sale": "INTEGER", "author_ids_at_sale": "TEXT"},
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
        conn.execute(text("UPDATE authors SET is_draft = TRUE WHERE is_draft = FALSE AND "
                          "(NULLIF(TRIM(COALESCE(name, '')), '') IS NULL OR NULLIF(TRIM(COALESCE(bio, '')), '') IS NULL "
                          "OR NULLIF(TRIM(COALESCE(profile_picture, '')), '') IS NULL OR NULLIF(TRIM(COALESCE(email, '')), '') IS NULL)"))
        conn.execute(text("UPDATE publishers SET is_draft = TRUE WHERE is_draft = FALSE AND "
                          "(NULLIF(TRIM(COALESCE(name, '')), '') IS NULL OR NULLIF(TRIM(COALESCE(description, '')), '') IS NULL "
                          "OR NULLIF(TRIM(COALESCE(logo_url, '')), '') IS NULL OR NULLIF(TRIM(COALESCE(email, '')), '') IS NULL)"))
        conn.execute(text("UPDATE categories SET is_draft = TRUE WHERE is_draft = FALSE AND "
                          "(NULLIF(TRIM(COALESCE(name, '')), '') IS NULL OR NULLIF(TRIM(COALESCE(slug, '')), '') IS NULL "
                          "OR NULLIF(TRIM(COALESCE(description, '')), '') IS NULL OR NULLIF(TRIM(COALESCE(image_url, '')), '') IS NULL)"))
        conn.execute(text("UPDATE books SET is_draft = TRUE WHERE is_draft = FALSE AND "
                          "(cost_price IS NULL OR cost_price <= 0 OR stock_quantity IS NULL OR stock_quantity < 0 OR selling_price <= 0 OR "
                          "NULLIF(TRIM(COALESCE(title, '')), '') IS NULL OR NULLIF(TRIM(COALESCE(cover_image, '')), '') IS NULL OR "
                          "NULLIF(TRIM(COALESCE(isbn, '')), '') IS NULL OR "
                          "(NULLIF(TRIM(COALESCE(short_description, '')), '') IS NULL AND NULLIF(TRIM(COALESCE(full_description, '')), '') IS NULL) OR "
                          "publisher_id IS NULL OR category_id IS NULL OR "
                          "NOT EXISTS (SELECT 1 FROM book_authors ba WHERE ba.book_id = books.id) OR "
                          "EXISTS (SELECT 1 FROM book_authors ba JOIN authors a ON a.id = ba.author_id "
                          "WHERE ba.book_id = books.id AND a.is_draft = TRUE) OR "
                          "EXISTS (SELECT 1 FROM publishers p WHERE p.id = books.publisher_id AND p.is_draft = TRUE) OR "
                          "EXISTS (SELECT 1 FROM categories c WHERE c.id = books.category_id AND c.is_draft = TRUE) OR "
                          "EXISTS (SELECT 1 FROM categories c WHERE c.id = books.subcategory_id AND c.is_draft = TRUE))"))

def initialize_database():
    run_safe_migrations()
    with SessionLocal() as db:
        init_database(db)

if settings.LOCAL_STORAGE:
    initialize_database()
else:
    run_safe_migrations()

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
