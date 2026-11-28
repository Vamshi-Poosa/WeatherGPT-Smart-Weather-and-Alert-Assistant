"""Weather API blueprint."""

from __future__ import annotations

from flask import Blueprint, request

from app.services.weather_service import (
    get_current_weather,
    get_daily_forecast,
    get_hourly_forecast,
    get_point_weather,
    get_spatial_weather_layer,
)
from app.utils.auth import login_required
from app.utils.exceptions import ValidationAppError
from app.utils.response import success_response
from app.utils.validators import parse_int_param, validate_coordinates

weather_bp = Blueprint("weather", __name__, url_prefix="/api/weather")


@weather_bp.get("/current")
@login_required
def current_weather():
    lat, lon = validate_coordinates(request.args.get("lat"), request.args.get("lon"))
    data = get_current_weather(lat, lon)
    return success_response(data=data)


@weather_bp.get("/forecast")
@login_required
def daily_forecast():
    lat, lon = validate_coordinates(request.args.get("lat"), request.args.get("lon"))
    days = parse_int_param(
        request.args.get("days"), "days", default=7, min_value=1, max_value=16
    )
    data = get_daily_forecast(lat, lon, days=days)
    return success_response(data=data)


@weather_bp.get("/hourly")
@login_required
def hourly_forecast():
    lat, lon = validate_coordinates(request.args.get("lat"), request.args.get("lon"))
    hours = parse_int_param(
        request.args.get("hours"), "hours", default=24, min_value=1, max_value=384
    )
    data = get_hourly_forecast(lat, lon, hours=hours)
    return success_response(data=data)


@weather_bp.get("/point")
@login_required
def point_weather():
    lat, lon = validate_coordinates(request.args.get("lat"), request.args.get("lon"))
    data = get_point_weather(lat, lon)
    return success_response(data=data)


@weather_bp.get("/layer")
@login_required
def weather_layer():
    lat, lon = validate_coordinates(request.args.get("lat"), request.args.get("lon"))
    raw_span = request.args.get("span_deg", "1.2")
    try:
        span_deg = float(raw_span)
    except (TypeError, ValueError) as exc:
        raise ValidationAppError("span_deg must be a valid number.") from exc
    data = get_spatial_weather_layer(lat, lon, span_deg=span_deg)
    return success_response(data=data)
