"""Health check endpoint reporting actual backend and provider statuses."""

from __future__ import annotations

import logging
import time

import requests
from flask import Blueprint, current_app
from sqlalchemy import text

from app.extensions import db
from app.utils.response import success_response

logger = logging.getLogger(__name__)
health_bp = Blueprint("health", __name__, url_prefix="/api")

_PROVIDER_HEALTH_CACHE: dict[str, tuple[float, str]] = {}
_PLACEHOLDER_PREFIXES = ("your_", "replace_", "change-this")


def _is_configured_secret(value: str) -> bool:
    if not value:
        return False
    lowered = value.lower()
    return not any(lowered.startswith(prefix) for prefix in _PLACEHOLDER_PREFIXES)


def _cached_probe(cache_key: str, url: str, ttl: int, timeout: int) -> str:
    now = time.monotonic()
    cached = _PROVIDER_HEALTH_CACHE.get(cache_key)
    if cached and (now - cached[0]) < ttl:
        return cached[1]

    status = "unavailable"
    try:
        response = requests.get(url, timeout=min(timeout, 3))
        if response.status_code < 500:
            status = "available"
    except requests.RequestException as exc:
        logger.warning("Health probe failed for %s: %s", cache_key, exc)

    _PROVIDER_HEALTH_CACHE[cache_key] = (now, status)
    return status


def clear_health_cache() -> None:
    """Clear cached external provider health results (primarily for testing)."""
    _PROVIDER_HEALTH_CACHE.clear()


def check_database() -> str:
    """Check MySQL/SQLAlchemy database connectivity."""
    try:
        db.session.execute(text("SELECT 1"))
        return "connected"
    except Exception as exc:
        logger.error("Database health check failed: %s", exc)
        return "unavailable"


def check_weather_provider() -> str:
    """Verify Open-Meteo reachability with short-TTL caching."""
    base_url = current_app.config["OPEN_METEO_BASE_URL"]
    ttl = current_app.config["HEALTH_CACHE_TTL"]
    timeout = current_app.config["REQUEST_TIMEOUT"]
    probe_url = (
        f"{base_url}/forecast?latitude=17.385&longitude=78.4867&current=temperature_2m"
    )
    return _cached_probe("weather", probe_url, ttl, timeout)


def check_routing_provider() -> str:
    """Verify OSRM reachability with short-TTL caching."""
    base_url = current_app.config["OSRM_BASE_URL"]
    ttl = current_app.config["HEALTH_CACHE_TTL"]
    timeout = current_app.config["REQUEST_TIMEOUT"]
    probe_url = (
        f"{base_url}/route/v1/driving/78.4867,17.385;78.5,17.4?overview=false"
    )
    return _cached_probe("routing", probe_url, ttl, timeout)


def check_traffic_provider() -> str:
    """Verify TomTom availability when configured."""
    api_key = current_app.config.get("TOMTOM_API_KEY", "")
    if not _is_configured_secret(api_key):
        return "unavailable"
    ttl = current_app.config["HEALTH_CACHE_TTL"]
    timeout = current_app.config["REQUEST_TIMEOUT"]
    probe_url = (
        "https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json"
        f"?key={api_key}&point=17.385,78.4867"
    )
    return _cached_probe("traffic", probe_url, ttl, timeout)


@health_bp.get("/health")
def health_check():
    """Return backend, database, Gemini, and provider status."""
    db_status = check_database()
    gemini_status = (
        "configured"
        if _is_configured_secret(current_app.config.get("GEMINI_API_KEY", ""))
        and bool(current_app.config.get("GEMINI_MODEL"))
        else "not_configured"
    )
    weather_status = check_weather_provider()
    routing_status = check_routing_provider()
    traffic_status = check_traffic_provider()

    overall_status = (
        "healthy"
        if db_status == "connected"
        and weather_status == "available"
        and routing_status == "available"
        else "degraded"
    )

    return success_response(
        data={
            "status": overall_status,
            "database": db_status,
            "gemini": gemini_status,
            "weather_provider": weather_status,
            "routing_provider": routing_status,
            "traffic_provider": traffic_status,
        }
    )
