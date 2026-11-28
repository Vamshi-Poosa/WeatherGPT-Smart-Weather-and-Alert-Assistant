"""Routing and route weather-analysis API blueprint."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from flask import Blueprint

from app.services.geocoding_service import resolve_location_input
from app.services.risk_service import analyze_route_weather
from app.services.routing_service import generate_routes
from app.utils.auth import login_required
from app.utils.exceptions import ValidationAppError
from app.utils.response import success_response
from app.utils.validators import get_json_body

routing_bp = Blueprint("routing", __name__, url_prefix="/api/routes")
_CURRENT_DATA_NOTICE = "Showing current data, enter date and time for exact details"


def _resolve_departure_time(raw_value: Any) -> tuple[str, bool]:
    if raw_value is None or (isinstance(raw_value, str) and not raw_value.strip()):
        return datetime.now().astimezone().isoformat(timespec="seconds"), True
    if isinstance(raw_value, str):
        return raw_value.strip(), False
    raise ValidationAppError("departure_time must be a valid ISO 8601 timestamp.")


@routing_bp.post("/generate")
@login_required
def generate_route_endpoint():
    body = get_json_body()
    if "source" not in body or "destination" not in body:
        raise ValidationAppError("source and destination are required.")
    departure_time, using_current_time = _resolve_departure_time(body.get("departure_time"))
    alternatives = body.get("alternatives", True)
    if not isinstance(alternatives, bool):
        raise ValidationAppError("alternatives must be a boolean.")

    source = resolve_location_input(body["source"], "source")
    destination = resolve_location_input(body["destination"], "destination")
    routes = generate_routes(
        source=source,
        destination=destination,
        departure_time=departure_time,
        alternatives=alternatives,
    )
    payload: dict[str, Any] = {
        "routes": routes,
        "departure_time": departure_time,
        "using_current_time": using_current_time,
    }
    if using_current_time:
        payload["notice"] = _CURRENT_DATA_NOTICE
    return success_response(data=payload)


@routing_bp.post("/weather-analysis")
@login_required
def route_weather_analysis_endpoint():
    body = get_json_body()
    route_id = body.get("route_id")
    if not isinstance(route_id, str) or not route_id.strip():
        raise ValidationAppError("route_id must be a non-empty string.")
    departure_time, using_current_time = _resolve_departure_time(body.get("departure_time"))
    coordinates = body.get("coordinates")
    duration_minutes = body.get("duration_minutes")
    if duration_minutes is not None:
        if isinstance(duration_minutes, bool) or not isinstance(duration_minutes, (int, float)) or duration_minutes <= 0:
            raise ValidationAppError("duration_minutes must be a positive number.")

    data = analyze_route_weather(
        route_id=route_id.strip(),
        departure_time=departure_time,
        coordinates=coordinates,
        duration_minutes=duration_minutes,
    )
    data["departure_time"] = departure_time
    data["using_current_time"] = using_current_time
    if using_current_time:
        data["notice"] = _CURRENT_DATA_NOTICE
    return success_response(data=data)
