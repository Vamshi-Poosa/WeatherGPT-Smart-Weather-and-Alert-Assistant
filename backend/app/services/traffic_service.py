"""TomTom traffic flow and incidents service with graceful fallback."""

from __future__ import annotations

import logging
from typing import Any

import requests
from flask import current_app

from app.utils.cache import TTLCache
from app.utils.validators import validate_coordinates

logger = logging.getLogger(__name__)
_TRAFFIC_CACHE = TTLCache()
_PLACEHOLDER_PREFIXES = ("your_", "replace_", "change-this")


def clear_traffic_cache() -> None:
    """Clear cached traffic responses."""
    _TRAFFIC_CACHE.clear()


def _has_valid_tomtom_key() -> str | None:
    key = (current_app.config.get("TOMTOM_API_KEY") or "").strip()
    if not key or any(key.lower().startswith(p) for p in _PLACEHOLDER_PREFIXES):
        return None
    return key


def _classify_congestion(current_speed: float | None, free_flow: float | None) -> str:
    if current_speed is None or not free_flow or free_flow <= 0:
        return "UNKNOWN"
    ratio = current_speed / free_flow
    if ratio >= 0.8:
        return "LOW"
    if ratio >= 0.55:
        return "MODERATE"
    if ratio >= 0.3:
        return "HIGH"
    return "SEVERE"


def _unavailable_flow() -> dict[str, Any]:
    return {
        "available": False,
        "traffic": [],
        "message": "Traffic service is currently unavailable",
    }


def _unavailable_incidents() -> dict[str, Any]:
    return {
        "available": False,
        "incidents": [],
        "message": "Traffic service is currently unavailable",
    }


def get_traffic_flow(lat: float, lon: float) -> dict[str, Any]:
    """Fetch normalized traffic flow around coordinates, or return available=false."""
    lat, lon = validate_coordinates(lat, lon)
    api_key = _has_valid_tomtom_key()
    if not api_key:
        return _unavailable_flow()

    ttl = current_app.config["TRAFFIC_CACHE_TTL"]
    cache_key = f"flow:{lat:.4f}:{lon:.4f}"
    cached = _TRAFFIC_CACHE.get(cache_key)
    if cached is not None:
        return cached

    timeout = current_app.config["REQUEST_TIMEOUT"]
    url = "https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json"
    try:
        response = requests.get(
            url,
            params={"key": api_key, "point": f"{lat},{lon}", "unit": "KMPH"},
            timeout=timeout,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        logger.warning("TomTom traffic flow failed: %s", exc)
        return _unavailable_flow()

    flow = payload.get("flowSegmentData")
    if not isinstance(flow, dict):
        return _unavailable_flow()

    current_speed = flow.get("currentSpeed")
    free_flow = flow.get("freeFlowSpeed")
    result = {
        "available": True,
        "traffic": [
            {
                "latitude": lat,
                "longitude": lon,
                "current_speed_kmh": current_speed,
                "free_flow_speed_kmh": free_flow,
                "current_travel_time_s": flow.get("currentTravelTime"),
                "free_flow_travel_time_s": flow.get("freeFlowTravelTime"),
                "congestion_level": _classify_congestion(current_speed, free_flow),
            }
        ],
    }
    _TRAFFIC_CACHE.set(cache_key, result, ttl)
    return result


def get_traffic_incidents(lat: float, lon: float, radius_km: int = 10) -> dict[str, Any]:
    """Fetch normalized traffic incidents within radius_km, or return available=false."""
    lat, lon = validate_coordinates(lat, lon)
    api_key = _has_valid_tomtom_key()
    if not api_key:
        return _unavailable_incidents()

    ttl = current_app.config["TRAFFIC_CACHE_TTL"]
    cache_key = f"incidents:{lat:.3f}:{lon:.3f}:{radius_km}"
    cached = _TRAFFIC_CACHE.get(cache_key)
    if cached is not None:
        return cached

    # Approximate degree delta for bounding box (~111 km per degree)
    lat_delta = max(0.01, radius_km / 111.0)
    lon_delta = max(0.01, radius_km / 111.0)
    bbox = f"{lon - lon_delta:.4f},{lat - lat_delta:.4f},{lon + lon_delta:.4f},{lat + lat_delta:.4f}"

    timeout = current_app.config["REQUEST_TIMEOUT"]
    url = "https://api.tomtom.com/traffic/services/5/incidentDetails"
    try:
        response = requests.get(
            url,
            params={"key": api_key, "bbox": bbox, "language": "en-GB"},
            timeout=timeout,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        logger.warning("TomTom traffic incidents failed: %s", exc)
        return _unavailable_incidents()

    raw_incidents = payload.get("incidents") or []
    severity_map = {0: "UNKNOWN", 1: "LOW", 2: "MODERATE", 3: "HIGH", 4: "SEVERE"}
    category_map = {
        0: ("UNKNOWN", "Reported traffic incident"),
        1: ("ACCIDENT", "Traffic accident"),
        2: ("FOG", "Fog / reduced visibility"),
        3: ("DANGEROUS_CONDITIONS", "Dangerous road conditions"),
        4: ("RAIN", "Heavy rain on road"),
        5: ("ICE", "Icy road conditions"),
        6: ("JAM", "Traffic jam"),
        7: ("LANE_CLOSED", "Lane closed"),
        8: ("ROAD_CLOSED", "Road closed"),
        9: ("ROAD_WORKS", "Road works"),
        10: ("WIND", "Strong wind advisory"),
        11: ("FLOODING", "Road flooding"),
        14: ("BROKEN_DOWN_VEHICLE", "Broken down vehicle"),
    }
    incidents: list[dict[str, Any]] = []

    for idx, item in enumerate(raw_incidents[:50]):
        props = item.get("properties") or {}
        geom = item.get("geometry") or {}
        coords = geom.get("coordinates") or []
        point = coords[0] if coords and isinstance(coords[0], list) else coords
        inc_lon = point[0] if isinstance(point, list) and len(point) >= 2 else lon
        inc_lat = point[1] if isinstance(point, list) and len(point) >= 2 else lat
        events = props.get("events") or []
        raw_cat = props.get("iconCategory")
        if isinstance(raw_cat, int) and raw_cat in category_map:
            inc_type, default_desc = category_map[raw_cat]
        else:
            inc_type = str(raw_cat or "INCIDENT").upper()
            default_desc = "Reported traffic incident"
        description = (
            events[0].get("description")
            if events and isinstance(events[0], dict) and events[0].get("description")
            else default_desc
        )
        incidents.append(
            {
                "incident_id": str(props.get("id") or f"incident_{idx + 1}"),
                "type": inc_type,
                "description": str(description),
                "latitude": inc_lat,
                "longitude": inc_lon,
                "severity": severity_map.get(props.get("magnitudeOfDelay"), "MODERATE"),
                "start_time": props.get("startTime"),
                "end_time": props.get("endTime"),
            }
        )

    result = {"available": True, "incidents": incidents}
    _TRAFFIC_CACHE.set(cache_key, result, ttl)
    return result
