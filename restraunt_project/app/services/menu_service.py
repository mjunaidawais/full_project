from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.menu_item import MenuItem
from app.schemas.menu_item import MenuItemCreate, MenuItemUpdate
from app.utils.errors import AppError


class MenuService:
    @staticmethod
    def list_items(db: Session, *, only_available: bool | None = None) -> list[MenuItem]:
        q = db.query(MenuItem)
        if only_available is True:
            q = q.filter(MenuItem.is_available.is_(True))
        return q.order_by(MenuItem.category.asc(), MenuItem.name.asc()).all()

    @staticmethod
    def get_item(db: Session, *, item_id: int) -> MenuItem:
        item = db.query(MenuItem).filter(MenuItem.id == item_id).first()
        if not item:
            raise AppError("Menu item not found", status_code=404, code="menu_item_not_found")
        return item

    @staticmethod
    def create_item(db: Session, *, data: MenuItemCreate) -> MenuItem:
        item = MenuItem(
            name=data.name,
            price=data.price,
            category=data.category,
            is_available=data.is_available,
        )
        db.add(item)
        db.commit()
        db.refresh(item)
        return item

    @staticmethod
    def update_item(db: Session, *, item_id: int, data: MenuItemUpdate) -> MenuItem:
        item = MenuService.get_item(db, item_id=item_id)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(item, field, value)
        db.add(item)
        db.commit()
        db.refresh(item)
        return item

    @staticmethod
    def delete_item(db: Session, *, item_id: int) -> None:
        item = MenuService.get_item(db, item_id=item_id)
        db.delete(item)
        db.commit()

