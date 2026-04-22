from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # App
    app_name: str = Field(default="Restaurant Platform API", alias="APP_NAME")
    environment: str = Field(default="local", alias="ENVIRONMENT")
    debug: bool = Field(default=False, alias="DEBUG")

    # Security / JWT
    secret_key: str = Field(alias="SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    access_token_expire_minutes: int = Field(default=60, alias="ACCESS_TOKEN_EXPIRE_MINUTES")

    # Database
    database_url: str = Field(default="sqlite:///./app.db", alias="DATABASE_URL")

    # CORS
    cors_origins: str = Field(default="", alias="CORS_ORIGINS")

    # Optional bootstrap admin
    first_admin_name: str | None = Field(default=None, alias="FIRST_ADMIN_NAME")
    first_admin_email: str | None = Field(default=None, alias="FIRST_ADMIN_EMAIL")
    first_admin_password: str | None = Field(default=None, alias="FIRST_ADMIN_PASSWORD")

    # Finance
    tax_rate_percent: float = Field(default=0.0, alias="TAX_RATE_PERCENT")

    @property
    def cors_origin_list(self) -> List[str]:
        if not self.cors_origins:
            return []
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()

