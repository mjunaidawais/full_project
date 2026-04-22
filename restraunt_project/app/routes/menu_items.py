from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import get_db, require_roles
from app.models.user import Role
from app.schemas.menu_item import MenuItemCreate, MenuItemOut, MenuItemUpdate
from app.services.menu_service import MenuService


router = APIRouter(prefix="/menu-items", tags=["menu"])


@router.get(
    "",
    response_model=list[MenuItemOut],
    dependencies=[Depends(require_roles([Role.admin, Role.cashier, Role.kitchen]))],
)
def list_menu_items(
    only_available: bool | None = Query(default=None, description="If true, only return available items"),
    db: Session = Depends(get_db),
) -> list[MenuItemOut]:
    return MenuService.list_items(db, only_available=only_available)


@router.post("", response_model=MenuItemOut, dependencies=[Depends(require_roles([Role.admin]))])
def create_menu_item(payload: MenuItemCreate, db: Session = Depends(get_db)) -> MenuItemOut:
    return MenuService.create_item(db, data=payload)


@router.patch("/{item_id}", response_model=MenuItemOut, dependencies=[Depends(require_roles([Role.admin]))])
def update_menu_item(item_id: int, payload: MenuItemUpdate, db: Session = Depends(get_db)) -> MenuItemOut:
    return MenuService.update_item(db, item_id=item_id, data=payload)


@router.delete("/{item_id}", status_code=204, dependencies=[Depends(require_roles([Role.admin]))])
def delete_menu_item(item_id: int, db: Session = Depends(get_db)) -> None:
    MenuService.delete_item(db, item_id=item_id)
    return None

