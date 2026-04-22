from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, Field


class MenuItemCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    price: Decimal = Field(gt=0)
    category: str = Field(min_length=1, max_length=120)
    is_available: bool = True


class MenuItemUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    price: Decimal | None = Field(default=None, gt=0)
    category: str | None = Field(default=None, min_length=1, max_length=120)
    is_available: bool | None = None


class MenuItemOut(BaseModel):
    id: int
    name: str
    price: Decimal
    category: str
    is_available: bool

    class Config:
        from_attributes = True

