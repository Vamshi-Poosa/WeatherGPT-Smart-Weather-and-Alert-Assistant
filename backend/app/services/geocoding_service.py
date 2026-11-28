"""Geocoding service using Open-Meteo Geocoding API."""

from __future__ import annotations

import logging
from typing import Any

import requests
from flask import current_app

from app.utils.cache import TTLCache
from app.utils.exceptions import AppError, LocationNotFoundError, ValidationAppError
from app.utils.validators import validate_coordinates

logger = logging.getLogger(__name__)
_GEOCODE_CACHE = TTLCache()


def clear_geocoding_cache() -> None:
    """Clear cached geocoding lookups."""
    _GEOCODE_CACHE.clear()


def geocode_place(place_name: str) -> dict[str, Any]:
    """Resolve a place name into geographic coordinates via Open-Meteo Geocoding."""
    if not isinstance(place_name, str) or not place_name.strip():
        raise ValidationAppError("Location name must be a non-empty string.")

    cleaned = place_name.strip()
    cache_key = f"fwd:{cleaned.lower()}"
    cached = _GEOCODE_CACHE.get(cache_key)
    if cached is not None:
        return cached

    base_url = current_app.config["OPEN_METEO_GEOCODING_URL"]
    timeout = current_app.config["REQUEST_TIMEOUT"]
    try:
        response = requests.get(
            f"{base_url}/search",
            params={"name": cleaned, "count": 5, "language": "en", "format": "json"},
            timeout=timeout,
        )
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        logger.error("Geocoding request failed for '%s': %s", cleaned, exc)
        raise AppError(
            "Geocoding service is temporarily unavailable.",
            code="WEATHER_PROVIDER_UNAVAILABLE",
            status_code=502,
        ) from exc
    except ValueError as exc:
        raise AppError(
            "Geocoding provider returned invalid JSON.",
            code="WEATHER_PROVIDER_UNAVAILABLE",
            status_code=502,
        ) from exc

    results = payload.get("results") or []
    if not results:
        raise LocationNotFoundError(f"Could not find location '{cleaned}'.")

    top = results[0]
    lat, lon = validate_coordinates(top.get("latitude"), top.get("longitude"))
    resolved = {
        "name": top.get("name") or cleaned,
        "latitude": lat,
        "longitude": lon,
    }
    _GEOCODE_CACHE.set(cache_key, resolved, ttl_seconds=3600)
    return resolved


def resolve_location_input(location_input: Any, field_name: str = "location") -> dict[str, Any]:
    """Validate direct coordinates dict or geocode a string place name."""
    if isinstance(location_input, str):
        return geocode_place(location_input)
    if isinstance(location_input, dict):
        if "latitude" in location_input and "longitude" in location_input:
            lat, lon = validate_coordinates(
                location_input.get("latitude"), location_input.get("longitude")
            )
            name = location_input.get("name")
            if name is not None and not isinstance(name, str):
                raise ValidationAppError(f"{field_name}.name must be a string.")
            return {
                "name": name.strip() if isinstance(name, str) and name.strip() else f"{lat:.4f}, {lon:.4f}",
                "latitude": lat,
                "longitude": lon,
            }
        if isinstance(location_input.get("name"), str) and location_input["name"].strip():
            return geocode_place(location_input["name"])
    raise ValidationAppError(
        f"{field_name} must provide valid latitude/longitude or a location name."
    )


def reverse_geocode_name(lat: float, lon: float) -> str | None:
    """Best-effort reverse geocoding for human-readable place names; returns None on failure."""
    cache_key = f"rev:{lat:.3f}:{lon:.3f}"
    cached = _GEOCODE_CACHE.get(cache_key)
    if cached is not None:
        return cached or None

    try:
        response = requests.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={"lat": lat, "lon": lon, "format": "jsonv2", "zoom": 10},
            headers={"User-Agent": "WeatherGPT-Backend/1.0"},
            timeout=3,
        )
        if response.status_code == 200:
            data = response.json()
            address = data.get("address") or {}
            name = (
                address.get("city")
                or address.get("town")
                or address.get("village")
                or address.get("state_district")
                or address.get("state")
                or data.get("name")
            )
            if isinstance(name, str) and name.strip():
                _GEOCODE_CACHE.set(cache_key, name.strip(), ttl_seconds=3600)
                return name.strip()
    except (requests.RequestException, ValueError):
        pass

    _GEOCODE_CACHE.set(cache_key, "", ttl_seconds=600)
    return None
