from __future__ import annotations

from functools import lru_cache
import os
from typing import Literal

from pydantic import AnyHttpUrl, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: Literal["dev", "test", "prod"] = "prod"
    admin_api_key: SecretStr
    llm_api_key: SecretStr = SecretStr("")
    llm_base_url: AnyHttpUrl = Field(default="https://api.openai.com/v1")
    llm_model: str = Field(default="gpt-4o-mini", min_length=1)
    database_url: str = Field(
        default="sqlite:///./data/writing_feedback.db",
        min_length=1,
    )

    @field_validator("admin_api_key")
    @classmethod
    def validate_admin_key(cls, value: SecretStr) -> SecretStr:
        secret = value.get_secret_value()
        if len(secret) < 40:
            raise ValueError("ADMIN_API_KEY must contain at least 40 characters")
        if secret == "replace-with-at-least-40-random-characters":
            raise ValueError("ADMIN_API_KEY must be replaced with a generated secret")
        return value

    @field_validator("llm_api_key")
    @classmethod
    def validate_llm_key(cls, value: SecretStr) -> SecretStr:
        secret = value.get_secret_value().strip()
        if secret == "replace-with-your-provider-api-key":
            return SecretStr("")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings(_env_file=os.environ.get("WFA_ENV_FILE", ".env"))

