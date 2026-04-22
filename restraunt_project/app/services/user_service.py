from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models.user import Role, User
from app.schemas.user import UserCreate
from app.utils.errors import AppError


class UserService:
    @staticmethod
    def get_by_email(db: Session, *, email: str) -> User | None:
        return db.query(User).filter(User.email == email).first()

    @staticmethod
    def get_by_id(db: Session, *, user_id: int) -> User | None:
        return db.query(User).filter(User.id == user_id).first()

    @staticmethod
    def authenticate(db: Session, *, email: str, password: str) -> User:
        user = UserService.get_by_email(db, email=email)
        if not user or not user.is_active:
            raise AppError("Invalid credentials", status_code=401, code="invalid_credentials")
        if not verify_password(password, user.hashed_password):
            raise AppError("Invalid credentials", status_code=401, code="invalid_credentials")
        return user

    @staticmethod
    def create_user(db: Session, *, data: UserCreate) -> User:
        if UserService.get_by_email(db, email=data.email):
            raise AppError("Email already exists", status_code=409, code="email_exists")

        user = User(
            name=data.name,
            email=data.email,
            hashed_password=hash_password(data.password),
            role=data.role,
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def list_users(db: Session) -> list[User]:
        return db.query(User).order_by(User.id.asc()).all()

    @staticmethod
    def ensure_at_least_one_admin(db: Session) -> None:
        admin_exists = db.query(User).filter(User.role == Role.admin).first() is not None
        if not admin_exists:
            raise AppError(
                "No admin user exists; set FIRST_ADMIN_* in .env and restart once",
                status_code=500,
                code="no_admin_bootstrap",
            )

