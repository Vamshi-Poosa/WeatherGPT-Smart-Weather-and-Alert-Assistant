"""Open-Meteo weather integration, normalization, and caching."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import requests
from flask import current_app

from app.services.geocoding_service import reverse_geocode_name
from app.utils.cache import TTLCache
from app.utils.exceptions import WeatherProviderError
from app.utils.validators import validate_coordinates

logger = logging.getLogger(__name__)
_WEATHER_CACHE = TTLCache()

WMO_WEATHER_CODES: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snow fall",
    73: "Moderate snow fall",
    75: "Heavy snow fall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


def clear_weather_cache() -> None:
    """Clear cached weather responses."""
    _WEATHER_CACHE.clear()


def map_weather_code(code: Any) -> str | None:
    """Translate an Open-Meteo WMO weather code into a human-readable condition."""
    if code is None:
        return None
    try:
        return WMO_WEATHER_CODES.get(int(code), f"Weather code {int(code)}")
    except (TypeError, ValueError):
        return None


def _round_or_none(value: Any, digits: int = 1) -> float | None:
    if value is None:
        return None
    try:
        rounded = round(float(value), digits)
        if rounded.is_integer() and digits == 0:
            return int(rounded)
        return rounded
    except (TypeError, ValueError):
        return None


def _format_offset_time(raw_time: str | None, utc_offset_seconds: int) -> str | None:
    if not raw_time:
        return None
    try:
        dt = datetime.fromisoformat(raw_time)
    except ValueError:
        return raw_time
    if dt.tzinfo is None:
        tz = timezone(timedelta(seconds=int(utc_offset_seconds or 0)))
        dt = dt.replace(tzinfo=tz)
    return dt.isoformat()


def _fetch_open_meteo(params: dict[str, Any]) -> dict[str, Any]:
    base_url = current_app.config["OPEN_METEO_BASE_URL"]
    timeout = current_app.config["REQUEST_TIMEOUT"]
    try:
        response = requests.get(f"{base_url}/forecast", params=params, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        logger.error("Open-Meteo request failed: %s", exc)
        raise WeatherProviderError(
            "Weather information is temporarily unavailable."
        ) from exc
    except ValueError as exc:
        logger.error("Open-Meteo returned invalid JSON: %s", exc)
        raise WeatherProviderError(
            "Weather provider returned an invalid response."
        ) from exc

    if not isinstance(payload, dict) or payload.get("error"):
        reason = payload.get("reason") if isinstance(payload, dict) else "Unknown error"
        logger.error("Open-Meteo error payload: %s", reason)
        raise WeatherProviderError("Weather provider failed to return forecast data.")
    return payload


def get_current_weather(lat: float, lon: float, location_name: str | None = None) -> dict[str, Any]:
    """Fetch and normalize current weather for coordinates."""
    lat, lon = validate_coordinates(lat, lon)
    ttl = current_app.config["WEATHER_CACHE_TTL"]
    cache_key = f"current:{lat:.4f}:{lon:.4f}"
    cached = _WEATHER_CACHE.get(cache_key)
    if cached is not None:
        if location_name and not cached["location"]["name"]:
            cached = {**cached, "location": {**cached["location"], "name": location_name}}
        return cached

    payload = _fetch_open_meteo(
        {
            "latitude": lat,
            "longitude": lon,
            "timezone": "auto",
            "current": (
                "temperature_2m,apparent_temperature,relative_humidity_2m,"
                "precipitation,weather_code,wind_speed_10m,visibility"
            ),
        }
    )
    current = payload.get("current") or {}
    utc_offset = int(payload.get("utc_offset_seconds") or 0)
    visibility_m = current.get("visibility")
    visibility_km = _round_or_none(visibility_m / 1000.0, 1) if visibility_m is not None else None
    resolved_name = location_name or reverse_geocode_name(lat, lon) or f"{lat:.4f}, {lon:.4f}"

    result = {
        "location": {
            "name": resolved_name,
            "latitude": lat,
            "longitude": lon,
        },
        "temperature_c": _round_or_none(current.get("temperature_2m"), 1),
        "feels_like_c": _round_or_none(current.get("apparent_temperature"), 1),
        "condition": map_weather_code(current.get("weather_code")),
        "humidity_percent": _round_or_none(current.get("relative_humidity_2m"), 0),
        "wind_speed_kmh": _round_or_none(current.get("wind_speed_10m"), 1),
        "precipitation_mm": _round_or_none(current.get("precipitation"), 2),
        "visibility_km": visibility_km,
        "observed_at": _format_offset_time(current.get("time"), utc_offset),
    }
    _WEATHER_CACHE.set(cache_key, result, ttl)
    return result


def get_daily_forecast(
    lat: float,
    lon: float,
    days: int = 7,
    location_name: str | None = None,
) -> dict[str, Any]:
    """Fetch and normalize multi-day daily weather forecast."""
    lat, lon = validate_coordinates(lat, lon)
    ttl = max(current_app.config["WEATHER_CACHE_TTL"], 900)
    cache_key = f"daily:{lat:.4f}:{lon:.4f}:{days}"
    cached = _WEATHER_CACHE.get(cache_key)
    if cached is not None:
        return cached

    payload = _fetch_open_meteo(
        {
            "latitude": lat,
            "longitude": lon,
            "timezone": "auto",
            "forecast_days": days,
            "daily": (
                "weather_code,temperature_2m_max,temperature_2m_min,"
                "precipitation_probability_max,wind_speed_10m_max"
            ),
        }
    )
    daily = payload.get("daily") or {}
    dates = daily.get("time") or []
    mins = daily.get("temperature_2m_min") or []
    maxs = daily.get("temperature_2m_max") or []
    codes = daily.get("weather_code") or []
    probs = daily.get("precipitation_probability_max") or []
    winds = daily.get("wind_speed_10m_max") or []

    forecast_items = []
    for idx, date_str in enumerate(dates):
        forecast_items.append(
            {
                "date": date_str,
                "min_temperature_c": _round_or_none(mins[idx] if idx < len(mins) else None, 1),
                "max_temperature_c": _round_or_none(maxs[idx] if idx < len(maxs) else None, 1),
                "condition": map_weather_code(codes[idx] if idx < len(codes) else None),
                "precipitation_probability": _round_or_none(
                    probs[idx] if idx < len(probs) else None, 0
                ),
                "wind_speed_kmh": _round_or_none(winds[idx] if idx < len(winds) else None, 1),
            }
        )

    resolved_name = location_name or reverse_geocode_name(lat, lon) or f"{lat:.4f}, {lon:.4f}"
    result = {
        "location": resolved_name,
        "forecast": forecast_items,
    }
    _WEATHER_CACHE.set(cache_key, result, ttl)
    return result


def get_hourly_forecast(lat: float, lon: float, hours: int = 24) -> dict[str, Any]:
    """Fetch and normalize hourly weather forecast."""
    lat, lon = validate_coordinates(lat, lon)
    ttl = current_app.config["WEATHER_CACHE_TTL"]
    cache_key = f"hourly:{lat:.4f}:{lon:.4f}:{hours}"
    cached = _WEATHER_CACHE.get(cache_key)
    if cached is not None:
        return cached

    params: dict[str, Any] = {
        "latitude": lat,
        "longitude": lon,
        "timezone": "auto",
        "hourly": "temperature_2m,precipitation_probability,precipitation,wind_speed_10m,weather_code",
    }
    if hours <= 168:
        params["forecast_hours"] = hours
    else:
        params["forecast_days"] = min(16, (hours + 23) // 24)

    payload = _fetch_open_meteo(params)
    hourly = payload.get("hourly") or {}
    utc_offset = int(payload.get("utc_offset_seconds") or 0)
    times = hourly.get("time") or []
    temps = hourly.get("temperature_2m") or []
    probs = hourly.get("precipitation_probability") or []
    precips = hourly.get("precipitation") or []
    winds = hourly.get("wind_speed_10m") or []
    codes = hourly.get("weather_code") or []

    items = []
    for idx, raw_time in enumerate(times[:hours]):
        items.append(
            {
                "time": _format_offset_time(raw_time, utc_offset),
                "temperature_c": _round_or_none(temps[idx] if idx < len(temps) else None, 1),
                "precipitation_probability": _round_or_none(
                    probs[idx] if idx < len(probs) else None, 0
                ),
                "precipitation_mm": _round_or_none(precips[idx] if idx < len(precips) else None, 2),
                "wind_speed_kmh": _round_or_none(winds[idx] if idx < len(winds) else None, 1),
                "weather_code": codes[idx] if idx < len(codes) else None,
                "condition": map_weather_code(codes[idx] if idx < len(codes) else None),
            }
        )

    result = {"hourly": items}
    _WEATHER_CACHE.set(cache_key, result, ttl)
    return result


def get_point_weather(lat: float, lon: float) -> dict[str, Any]:
    """Fetch and normalize point weather for map click inspections."""
    lat, lon = validate_coordinates(lat, lon)
    ttl = current_app.config["WEATHER_CACHE_TTL"]
    cache_key = f"point:{lat:.4f}:{lon:.4f}"
    cached = _WEATHER_CACHE.get(cache_key)
    if cached is not None:
        return cached

    payload = _fetch_open_meteo(
        {
            "latitude": lat,
            "longitude": lon,
            "timezone": "auto",
            "current": "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m",
            "hourly": "precipitation_probability",
            "forecast_hours": 1,
        }
    )
    current = payload.get("current") or {}
    hourly = payload.get("hourly") or {}
    probs = hourly.get("precipitation_probability") or []

    result = {
        "latitude": lat,
        "longitude": lon,
        "temperature_c": _round_or_none(current.get("temperature_2m"), 1),
        "condition": map_weather_code(current.get("weather_code")),
        "precipitation_probability": _round_or_none(probs[0] if probs else None, 0),
        "wind_speed_kmh": _round_or_none(current.get("wind_speed_10m"), 1),
        "humidity_percent": _round_or_none(current.get("relative_humidity_2m"), 0),
    }
    _WEATHER_CACHE.set(cache_key, result, ttl)
    return result


def get_hourly_window_for_route(lat: float, lon: float, forecast_days: int = 7) -> list[dict[str, Any]]:
    """Fetch hourly forecast rows across multi-day window for route segment matching."""
    lat, lon = validate_coordinates(lat, lon)
    ttl = current_app.config["WEATHER_CACHE_TTL"]
    cache_key = f"route_hourly:{lat:.3f}:{lon:.3f}:{forecast_days}"
    cached = _WEATHER_CACHE.get(cache_key)
    if cached is not None:
        return cached

    payload = _fetch_open_meteo(
        {
            "latitude": lat,
            "longitude": lon,
            "timezone": "auto",
            "forecast_days": max(1, min(16, forecast_days)),
            "hourly": "temperature_2m,precipitation_probability,precipitation,wind_speed_10m,weather_code",
        }
    )
    hourly = payload.get("hourly") or {}
    utc_offset = int(payload.get("utc_offset_seconds") or 0)
    times = hourly.get("time") or []
    temps = hourly.get("temperature_2m") or []
    probs = hourly.get("precipitation_probability") or []
    precips = hourly.get("precipitation") or []
    winds = hourly.get("wind_speed_10m") or []
    codes = hourly.get("weather_code") or []

    rows = []
    for idx, raw_time in enumerate(times):
        rows.append(
            {
                "time": _format_offset_time(raw_time, utc_offset),
                "temperature_c": _round_or_none(temps[idx] if idx < len(temps) else None, 1),
                "precipitation_probability": _round_or_none(
                    probs[idx] if idx < len(probs) else None, 0
                ),
                "precipitation_mm": _round_or_none(precips[idx] if idx < len(precips) else None, 2),
                "wind_speed_kmh": _round_or_none(winds[idx] if idx < len(winds) else None, 1),
                "weather_code": codes[idx] if idx < len(codes) else None,
                "condition": map_weather_code(codes[idx] if idx < len(codes) else None),
            }
        )
    _WEATHER_CACHE.set(cache_key, rows, ttl)
    return rows


def get_spatial_weather_layer(
    lat: float,
    lon: float,
    span_deg: float = 1.2,
) -> dict[str, Any]:
    """Fetch a 3x3 spatial grid of live weather and risk metrics centered at (lat, lon)."""
    lat, lon = validate_coordinates(lat, lon)
    clamped_span = max(0.15, min(6.0, float(span_deg)))
    half = clamped_span / 2.0

    ttl = current_app.config["WEATHER_CACHE_TTL"]
    cache_key = f"layer:{lat:.2f}:{lon:.2f}:{clamped_span:.2f}"
    cached = _WEATHER_CACHE.get(cache_key)
    if cached is not None:
        return cached

    coords: list[tuple[float, float]] = []
    for d_lat in (-half, 0.0, half):
        for d_lon in (-half, 0.0, half):
            p_lat = max(-89.5, min(89.5, round(lat + d_lat, 4)))
            p_lon = max(-179.5, min(179.5, round(lon + d_lon, 4)))
            coords.append((p_lat, p_lon))

    base_url = current_app.config["OPEN_METEO_BASE_URL"]
    timeout = current_app.config["REQUEST_TIMEOUT"]
    try:
        response = requests.get(
            f"{base_url}/forecast",
            params={
                "latitude": ",".join(str(p[0]) for p in coords),
                "longitude": ",".join(str(p[1]) for p in coords),
                "timezone": "auto",
                "current": "temperature_2m,precipitation,weather_code,wind_speed_10m",
                "hourly": "precipitation_probability",
                "forecast_hours": 1,
            },
            timeout=timeout,
        )
        response.raise_for_status()
        raw_payload = response.json()
    except requests.RequestException as exc:
        logger.error("Open-Meteo spatial layer request failed: %s", exc)
        raise WeatherProviderError("Spatial weather layer is temporarily unavailable.") from exc
    except ValueError as exc:
        raise WeatherProviderError("Weather provider returned invalid JSON.") from exc

    entries = raw_payload if isinstance(raw_payload, list) else [raw_payload]
    from app.services.risk_service import calculate_segment_risk

    points: list[dict[str, Any]] = []
    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            continue
        p_lat, p_lon = coords[idx] if idx < len(coords) else (lat, lon)
        current = entry.get("current") or {}
        hourly = entry.get("hourly") or {}
        probs = hourly.get("precipitation_probability") or []

        temp_c = _round_or_none(current.get("temperature_2m"), 1)
        precip_mm = _round_or_none(current.get("precipitation"), 2)
        precip_prob = _round_or_none(probs[0] if probs else None, 0)
        wind_kmh = _round_or_none(current.get("wind_speed_10m"), 1)
        w_code = current.get("weather_code")

        risk = calculate_segment_risk(
            {
                "temperature_c": temp_c,
                "precipitation_mm": precip_mm,
                "precipitation_probability": precip_prob,
                "wind_speed_kmh": wind_kmh,
                "weather_code": w_code,
            }
        )
        points.append(
            {
                "latitude": p_lat,
                "longitude": p_lon,
                "temperature_c": temp_c,
                "precipitation_mm": precip_mm,
                "precipitation_probability": precip_prob,
                "wind_speed_kmh": wind_kmh,
                "weather_code": w_code,
                "condition": map_weather_code(w_code),
                "risk_score": risk.get("score"),
                "risk_level": risk.get("level"),
            }
        )

    result = {
        "center": {"latitude": lat, "longitude": lon},
        "span_deg": clamped_span,
        "points": points,
    }
    _WEATHER_CACHE.set(cache_key, result, ttl)
    return result
