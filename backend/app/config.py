"""Centralized application configuration loaded from environment variables."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BACKEND_DIR / ".env"

if ENV_FILE.exists():
    load_dotenv(ENV_FILE, override=True)


def _as_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _as_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw == "":
        return default
    try:
        return float(raw)
    except ValueError:
        return default


class Config:
    """Base configuration."""

    FLASK_ENV = os.getenv("FLASK_ENV", "development")
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-me")

    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "mysql+pymysql://root:password@localhost/weathergpt",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
    }

    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash").strip()
    GEMINI_FALLBACK_MODELS = [
        m.strip()
        for m in os.getenv(
            "GEMINI_FALLBACK_MODELS", "gemini-3.1-flash-lite,gemini-3.7-flash,gemini-3.8-flash"
        ).split(",")
        if m.strip()
    ]

    TOMTOM_API_KEY = os.getenv("TOMTOM_API_KEY", "").strip()

    FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173").strip()

    WEATHER_CACHE_TTL = _as_int("WEATHER_CACHE_TTL", 600)
    TRAFFIC_CACHE_TTL = _as_int("TRAFFIC_CACHE_TTL", 120)
    ALERT_CHECK_INTERVAL = _as_int("ALERT_CHECK_INTERVAL", 300)
    REQUEST_TIMEOUT = _as_int("REQUEST_TIMEOUT", 15)
    ROUTE_SAMPLE_INTERVAL_KM = _as_float("ROUTE_SAMPLE_INTERVAL_KM", 25.0)
    HEALTH_CACHE_TTL = _as_int("HEALTH_CACHE_TTL", 60)

    OPEN_METEO_BASE_URL = os.getenv(
        "OPEN_METEO_BASE_URL", "https://api.open-meteo.com/v1"
    ).rstrip("/")
    OPEN_METEO_GEOCODING_URL = os.getenv(
        "OPEN_METEO_GEOCODING_URL", "https://geocoding-api.open-meteo.com/v1"
    ).rstrip("/")
    OSRM_BASE_URL = os.getenv(
        "OSRM_BASE_URL", "https://router.project-osrm.org"
    ).rstrip("/")

    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
    AUTH_TOKEN_TTL_SECONDS = _as_int("AUTH_TOKEN_TTL_SECONDS", 7 * 24 * 3600)
    AUTH_COOKIE_NAME = os.getenv("AUTH_COOKIE_NAME", "weathergpt_session")
    AUTH_COOKIE_SECURE = os.getenv("AUTH_COOKIE_SECURE", "").lower() in ("1", "true", "yes")
    AUTH_COOKIE_SAMESITE = os.getenv("AUTH_COOKIE_SAMESITE", "Lax")

    SMTP_HOST = os.getenv("SMTP_HOST", "").strip()
    SMTP_PORT = _as_int("SMTP_PORT", 587)
    SMTP_USER = os.getenv("SMTP_USER", "").strip()
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "").strip()
    SMTP_FROM_EMAIL = os.getenv("SMTP_FROM_EMAIL", "").strip()
    SMTP_USE_TLS = os.getenv("SMTP_USE_TLS", "true").lower() in ("1", "true", "yes")

    CHAT_STORAGE_DIR = os.getenv(
        "CHAT_STORAGE_DIR", str(BACKEND_DIR / "storage" / "chat_logs")
    )
    USER_MEMORY_DIR = os.getenv(
        "USER_MEMORY_DIR", str(BACKEND_DIR / "storage" / "user_memory")
    )
    MAX_CONTENT_LENGTH = _as_int("MAX_CONTENT_LENGTH", 1024 * 1024)  # 1 MB
    ENABLE_SCHEDULER = False


class DevelopmentConfig(Config):
    """Local development configuration."""

    DEBUG = True
    ENABLE_SCHEDULER = True


class TestingConfig(Config):
    """Automated test configuration."""

    TESTING = True
    DEBUG = False
    ENABLE_SCHEDULER = False
    SQLALCHEMY_DATABASE_URI = os.getenv("TEST_DATABASE_URL", "sqlite:///:memory:")
    SQLALCHEMY_ENGINE_OPTIONS = {}


class ProductionConfig(Config):
    """Production configuration."""

    DEBUG = False
    ENABLE_SCHEDULER = False


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config_class(config_name: str | None = None) -> type[Config]:
    """Return the configuration class for the requested environment."""
    name = (config_name or os.getenv("FLASK_ENV", "development")).lower()
    return CONFIG_MAP.get(name, DevelopmentConfig)
