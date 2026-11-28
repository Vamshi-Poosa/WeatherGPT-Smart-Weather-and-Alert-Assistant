"""Geocoding and location autocomplete API blueprint."""

from __future__ import annotations

from flask import Blueprint, request

from app.services.geocoding_service import geocode_place, search_places
from app.utils.auth import login_required
from app.utils.exceptions import ValidationAppError
from app.utils.response import success_response
from app.utils.validators import parse_int_param, validate_coordinates

geocode_bp = Blueprint("geocode", __name__, url_prefix="/api/geocode")


def _parse_optional_bias() -> tuple[float | None, float | None]:
    raw_lat = request.args.get("lat")
    raw_lon = request.args.get("lon")
    if raw_lat in (None, "") or raw_lon in (None, ""):
        return None, None
    return validate_coordinates(raw_lat, raw_lon)


@geocode_bp.get("/search")
@login_required
def geocode_search():
    query = (request.args.get("q") or "").strip()
    if len(query) < 2:
        return success_response(data={"results": []})

    limit = parse_int_param(
        request.args.get("limit"), "limit", default=6, min_value=1, max_value=10
    )
    bias_lat, bias_lon = _parse_optional_bias()
    results = search_places(query, limit=limit, lat=bias_lat, lon=bias_lon)
    return success_response(data={"results": results})


@geocode_bp.get("/resolve")
@login_required
def geocode_resolve():
    query = (request.args.get("q") or "").strip()
    if not query:
        raise ValidationAppError("Query parameter 'q' is required.")
    bias_lat, bias_lon = _parse_optional_bias()
    resolved = geocode_place(query, bias_lat=bias_lat, bias_lon=bias_lon)
    return success_response(data=resolved)
