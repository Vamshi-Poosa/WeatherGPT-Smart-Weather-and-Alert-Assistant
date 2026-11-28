"""Saved locations API blueprint."""

from __future__ import annotations

from flask import Blueprint

from app.extensions import db
from app.models import SavedLocation
from app.utils.auth import login_required
from app.utils.exceptions import NotFoundError, ValidationAppError
from app.utils.response import success_response
from app.utils.validators import get_json_body, validate_coordinates

locations_bp = Blueprint("locations", __name__, url_prefix="/api/locations")


@locations_bp.get("")
@login_required
def list_locations():
    locations = (
        db.session.query(SavedLocation)
        .order_by(SavedLocation.created_at.desc(), SavedLocation.id.desc())
        .all()
    )
    return success_response(data={"locations": [loc.to_dict() for loc in locations]})


@locations_bp.post("")
@login_required
def save_location():
    body = get_json_body()
    name = body.get("name")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 100:
        raise ValidationAppError("name must be a non-empty string up to 100 characters.")

    cleaned_name = name.strip()
    lat, lon = validate_coordinates(body.get("latitude"), body.get("longitude"))

    existing = db.session.query(SavedLocation).all()
    for loc in existing:
        if loc.name.lower() == cleaned_name.lower():
            raise ValidationAppError(f"Location '{cleaned_name}' is already saved.")
        if abs(loc.latitude - lat) < 1e-4 and abs(loc.longitude - lon) < 1e-4:
            raise ValidationAppError("A location with these coordinates is already saved.")

    location = SavedLocation(name=cleaned_name, latitude=lat, longitude=lon)
    db.session.add(location)
    db.session.commit()
    return success_response(data=location.to_dict(), status_code=201)


@locations_bp.delete("/<int:location_id>")
@login_required
def delete_location(location_id: int):
    location = db.session.get(SavedLocation, location_id)
    if location is None:
        raise NotFoundError(f"Saved location {location_id} not found.")
    db.session.delete(location)
    db.session.commit()
    return success_response(message="Location deleted")
