"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _parse_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _parse_list(name: str, default: list[str]) -> list[str]:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "Fake Data Generator for Demos")
    app_env: str = os.getenv("APP_ENV", "development")
    host: str = os.getenv("HOST", "127.0.0.1")
    port: int = _parse_int("PORT", 8000)
    cors_origins: tuple[str, ...] = tuple(
        _parse_list("CORS_ORIGINS", ["http://127.0.0.1:8000", "http://localhost:8000"])
    )
    default_seed: int = _parse_int("DEFAULT_SEED", 42)
    default_locale: str = os.getenv("DEFAULT_LOCALE", "en_IN")
    max_rows_per_table: int = _parse_int("MAX_ROWS_PER_TABLE", 250000)
    preview_default_limit: int = _parse_int("PREVIEW_DEFAULT_LIMIT", 50)
    demo_database_url: str = os.getenv("DEMO_DATABASE_URL", "sqlite:///./data/demo_store.db")
    external_database_url: str = os.getenv("EXTERNAL_DATABASE_URL", "")
    mock_api_key: str = os.getenv("MOCK_API_KEY", "")


settings = Settings()

# Ensure local SQLite data directory exists when using relative sqlite URL
if settings.demo_database_url.startswith("sqlite:///"):
    db_rel = settings.demo_database_url.replace("sqlite:///", "", 1)
    if db_rel and db_rel != ":memory:":
        db_path = Path(db_rel)
        if not db_path.is_absolute():
            db_path = BASE_DIR / db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
