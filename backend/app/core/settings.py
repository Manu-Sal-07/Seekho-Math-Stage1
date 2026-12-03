"""Application settings.

Secrets and deployment values come from environment variables / `.env`
(repo root or backend/). Non-secret tuning lives in `config.yaml`.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(REPO_DIR / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gemini_api_key: SecretStr | None = None
    anthropic_api_key: SecretStr | None = None
    sarvam_api_key: SecretStr | None = None
    # Any OpenAI-compatible host (Groq, OpenRouter, NVIDIA NIM, local Ollama...)
    openai_compat_base_url: str | None = None
    openai_compat_api_key: SecretStr | None = None

    database_url: str = "sqlite:///./storage/seekho.db"
    storage_dir: Path = Path("./storage")
    cors_origins: str = "http://localhost:5173"
    image_retention_days: int = 7

    config: dict[str, Any] = Field(default_factory=dict)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def storage_path(self) -> Path:
        """Storage dir resolved against backend/, so cwd doesn't matter."""
        p = self.storage_dir
        return p if p.is_absolute() else (BACKEND_DIR / p).resolve()

    def provider_configured(self) -> dict[str, bool]:
        """Which provider keys are present. Booleans only: never expose values."""
        return {
            "gemini": bool(self.gemini_api_key and self.gemini_api_key.get_secret_value()),
            "anthropic": bool(self.anthropic_api_key and self.anthropic_api_key.get_secret_value()),
            "sarvam": bool(self.sarvam_api_key and self.sarvam_api_key.get_secret_value()),
            "openai_compatible": bool(self.openai_compat_base_url),
        }


def load_yaml_config(path: Path | None = None) -> dict[str, Any]:
    path = path or BACKEND_DIR / "config.yaml"
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.config = load_yaml_config()
    settings.storage_path.mkdir(parents=True, exist_ok=True)
    return settings
