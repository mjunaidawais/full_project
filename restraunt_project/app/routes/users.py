from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_db, require_roles
from app.models.user import Role
from app.schemas.user import UserCreate, UserOut
from app.services.user_service import UserService


router = APIRouter(prefix="/users", tags=["users"])


@router.post("", response_model=UserOut, dependencies=[Depends(require_roles([Role.admin]))])
def create_user(payload: UserCreate, db: Session = Depends(get_db)) -> UserOut:
    return UserService.create_user(db, data=payload)


@router.get("", response_model=list[UserOut], dependencies=[Depends(require_roles([Role.admin]))])
def list_users(db: Session = Depends(get_db)) -> list[UserOut]:
    return UserService.list_users(db)

