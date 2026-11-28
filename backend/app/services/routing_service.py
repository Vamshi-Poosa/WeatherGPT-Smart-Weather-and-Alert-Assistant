"""OSRM driving route generation service."""

from __future__ import annotations

import logging
import uuid
from datetime import timedelta
from typing import Any

import requests
from flask import current_app

from app.utils.datetime_utils import format_iso_datetime, parse_iso_datetime
from app.utils.exceptions import RouteNotFoundError, RoutingProviderError, ValidationAppError
from app.utils.validators import validate_coordinates

logger = logging.getLogger(__name__)


def _validate_geojson_linestring(geometry: Any) -> dict[str, Any]:
    if (
        not isinstance(geometry, dict)
        or geometry.get("type") != "LineString"
        or not isinstance(geometry.get("coordinates"), list)
        or len(geometry["coordinates"]) < 2
    ):
        raise RoutingProviderError("Routing provider returned invalid route geometry.")
    return geometry


def generate_routes(
    source: dict[str, Any],
    destination: dict[str, Any],
    departure_time: str,
    alternatives: bool = True,
) -> list[dict[str, Any]]:
    """Generate driving route(s) from OSRM with GeoJSON [lon, lat] coordinates."""
    src_lat, src_lon = validate_coordinates(source.get("latitude"), source.get("longitude"))
    dst_lat, dst_lon = validate_coordinates(
        destination.get("latitude"), destination.get("longitude")
    )
    if abs(src_lat - dst_lat) < 1e-6 and abs(src_lon - dst_lon) < 1e-6:
        raise ValidationAppError("Source and destination coordinates must be different.")

    departure_dt = parse_iso_datetime(departure_time, require_timezone=True)
    base_url = current_app.config["OSRM_BASE_URL"]
    timeout = current_app.config["REQUEST_TIMEOUT"]

    coord_pair = f"{src_lon},{src_lat};{dst_lon},{dst_lat}"
    url = f"{base_url}/route/v1/driving/{coord_pair}"
    params = {
        "overview": "full",
        "geometries": "geojson",
        "alternatives": "true" if alternatives else "false",
    }

    try:
        response = requests.get(url, params=params, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        logger.error("OSRM request failed: %s", exc)
        raise RoutingProviderError("Routing service is temporarily unavailable.") from exc
    except ValueError as exc:
        raise RoutingProviderError("Routing provider returned invalid JSON.") from exc

    code = payload.get("code")
    raw_routes = payload.get("routes") or []
    if code in ("NoRoute", "NoSegment") or not raw_routes:
        raise RouteNotFoundError("No driving route could be found between these locations.")
    if code != "Ok":
        raise RoutingProviderError(f"Routing provider error: {code or 'unknown'}.")

    normalized: list[dict[str, Any]] = []
    for index, raw_route in enumerate(raw_routes):
        geometry = _validate_geojson_linestring(raw_route.get("geometry"))
        distance_m = float(raw_route.get("distance") or 0.0)
        duration_s = float(raw_route.get("duration") or 0.0)
        arrival_dt = departure_dt + timedelta(seconds=duration_s)

        normalized.append(
            {
                "route_id": f"route_{uuid.uuid4().hex[:8]}",
                "source": source.get("name") or f"{src_lat:.4f}, {src_lon:.4f}",
                "destination": destination.get("name") or f"{dst_lat:.4f}, {dst_lon:.4f}",
                "distance_km": round(distance_m / 1000.0, 2),
                "duration_minutes": max(1, round(duration_s / 60.0)) if duration_s > 0 else 0,
                "estimated_arrival": format_iso_datetime(arrival_dt),
                "geometry": geometry,
                "is_primary": index == 0,
            }
        )

    return normalized
