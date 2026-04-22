from __future__ import annotations

from typing import Callable, Iterable, Sequence

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_token
from app.core.settings import get_settings
from app.db.session import SessionLocal
from app.models.user import Role, User
from app.utils.errors import AppError


def get_db() -> Iterable[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise AppError("Not authenticated", status_code=401, code="not_authenticated")

    settings = get_settings()
    try:
        payload = decode_token(
            token=credentials.credentials,
            secret_key=settings.secret_key,
            algorithm=settings.jwt_algorithm,
        )
    except ValueError:
        raise AppError("Invalid or expired token", status_code=401, code="invalid_token")

    subject = payload.get("sub")
    if not subject:
        raise AppError("Invalid token subject", status_code=401, code="invalid_token")

    try:
        user_id = int(subject)
    except ValueError:
        raise AppError("Invalid token subject", status_code=401, code="invalid_token")

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise AppError("User not found or inactive", status_code=401, code="user_inactive")
    return user


def require_roles(allowed: Sequence[Role]) -> Callable[[User], User]:
    allowed_set = set(allowed)

    def _guard(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_set:
            raise AppError("Forbidden", status_code=403, code="forbidden")
        return user

    return _guard

