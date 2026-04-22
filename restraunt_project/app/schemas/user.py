from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field

from app.models.user import Role


class UserBase(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    role: Role
    is_active: bool = True


class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: Role


class UserOut(BaseModel):
    id: int
    name: str
    email: EmailStr
    role: Role
    is_active: bool

    class Config:
        from_attributes = True

