from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_name: str = "Meeting Room Booking API"
    app_version: str = "1.0.0"
    api_prefix: str = "/api/v1"

    database_url: SecretStr
    database_echo: bool = False

    database_pool_size: int = Field(default=10, ge=1)
    database_max_overflow: int = Field(default=20, ge=0)
    database_pool_timeout: float = Field(default=10.0, gt=0)
    database_command_timeout: float = Field(default=15.0, gt=0)
    database_connect_timeout: float = Field(default=5.0, gt=0)

    calendar_base_url: str
    calendar_connect_timeout: float = Field(default=1.0, gt=0)
    calendar_read_timeout: float = Field(default=2.0, gt=0)
    calendar_cache_ttl_seconds: float = Field(default=3600.0, gt=0)
    calendar_failure_ttl_seconds: float = Field(default=5.0, ge=0)
    calendar_total_timeout: float = Field(default=8.0, gt=0)
    calendar_cache_max_entries: int = Field(default=4096, ge=1)
    booking_expiration_seconds: int = Field(default=900, ge=1)
    expiration_check_interval: float = Field(default=30.0, gt=0)

    jwt_secret_key: SecretStr

    jwt_algorithm: Literal["HS256"] = "HS256"

    jwt_access_token_expire_minutes: int = Field(
        default=60,
        ge=1,
        le=1440,
    )

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_jwt_secret_key(cls, value: SecretStr) -> SecretStr:
        secret = value.get_secret_value()

        if len(secret.encode("utf-8")) < 32:
            raise ValueError("JWT secret key must contain at least 32 bytes")

        if secret.strip().upper() == "CHANGE_ME":
            raise ValueError("JWT secret key must not be a placeholder")

        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
