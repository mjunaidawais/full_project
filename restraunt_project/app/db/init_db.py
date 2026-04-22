from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.core.settings import get_settings
from app.db.base import Base
from app.db.session import engine
from app.models.user import Role, User


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def ensure_bootstrap_admin(db: Session) -> None:
    settings = get_settings()
    if not (settings.first_admin_email and settings.first_admin_password):
        return

    existing = db.query(User).filter(User.email == settings.first_admin_email).first()
    if existing:
        return

    user = User(
        name=settings.first_admin_name or "Admin",
        email=settings.first_admin_email,
        hashed_password=hash_password(settings.first_admin_password),
        role=Role.admin,
        is_active=True,
    )
    db.add(user)
    db.commit()

