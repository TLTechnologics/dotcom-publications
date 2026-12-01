import os
from sqlalchemy.orm import Session

try:
    from backend.app.models.models import LandingPage, SiteSettings, User
    from backend.app.core.security import hash_password
except ImportError:
    from app.models.models import LandingPage, SiteSettings, User
    from app.core.security import hash_password


def init_database(db: Session):
    """Create only empty site configuration and an explicitly configured admin."""
    email = os.getenv("BOOTSTRAP_ADMIN_EMAIL")
    password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD")
    if email and password and not db.query(User.id).filter(User.role.in_(["admin", "super-admin"])).first():
        db.add(User(username="admin", email=email.strip().lower(), full_name="Admin",
                    role="admin", hashed_password=hash_password(password)))

    if not db.query(SiteSettings.id).filter(SiteSettings.id == 1).first():
        db.add(SiteSettings(id=1, company_name="Dotcom Publications", logo_url="/logo.jpg", currency="INR"))

    if not db.query(LandingPage.id).filter(LandingPage.id == 1).first():
        db.add(LandingPage(id=1))

    db.commit()
