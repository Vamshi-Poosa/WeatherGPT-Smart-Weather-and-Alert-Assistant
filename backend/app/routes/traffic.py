"""Traffic API blueprint."""

from __future__ import annotations

from flask import Blueprint, request

from app.services.traffic_service import get_traffic_flow, get_traffic_incidents
from app.utils.auth import login_required
from app.utils.response import success_response
from app.utils.validators import parse_int_param, validate_coordinates

traffic_bp = Blueprint("traffic", __name__, url_prefix="/api/traffic")


@traffic_bp.get("/flow")
@login_required
def traffic_flow():
    lat, lon = validate_coordinates(request.args.get("lat"), request.args.get("lon"))
    data = get_traffic_flow(lat, lon)
    return success_response(data=data)


@traffic_bp.get("/incidents")
@login_required
def traffic_incidents():
    lat, lon = validate_coordinates(request.args.get("lat"), request.args.get("lon"))
    radius_km = parse_int_param(
        request.args.get("radius_km"), "radius_km", default=10, min_value=1, max_value=100
    )
    data = get_traffic_incidents(lat, lon, radius_km=radius_km)
    return success_response(data=data)
