"""Structured Map Action Protocol generation and validation."""

from __future__ import annotations

from typing import Any

from app.utils.exceptions import ValidationAppError
from app.utils.validators import validate_coordinates

SUPPORTED_ACTION_TYPES = frozenset(
    {
        "OPEN_MAP",
        "CLOSE_MAP",
        "SET_MAP_STYLE",
        "ACTIVATE_LAYER",
        "DEACTIVATE_LAYER",
        "SHOW_ROUTE",
        "SHOW_ALTERNATIVE_ROUTE",
        "ZOOM_TO_LOCATION",
        "SHOW_LOCATION_MARKER",
        "FIT_ROUTE_BOUNDS",
    }
)

ALLOWED_STYLES = frozenset({"standard", "satellite", "terrain", "dark"})
ALLOWED_LAYERS = frozenset({"rainfall", "temperature", "wind", "traffic", "risk"})


def validate_map_action(action: dict[str, Any]) -> dict[str, Any] | None:
    """Validate and normalize a single map action; return None if unsupported or invalid."""
    if not isinstance(action, dict):
        return None
    action_type = action.get("type")
    payload = action.get("payload")
    if action_type not in SUPPORTED_ACTION_TYPES or not isinstance(payload, dict):
        return None

    if action_type in ("OPEN_MAP", "CLOSE_MAP"):
        return {"type": action_type, "payload": {}}

    if action_type == "SET_MAP_STYLE":
        style = payload.get("style")
        if style not in ALLOWED_STYLES:
            return None
        return {"type": action_type, "payload": {"style": style}}

    if action_type in ("ACTIVATE_LAYER", "DEACTIVATE_LAYER"):
        layer = payload.get("layer")
        if layer not in ALLOWED_LAYERS:
            return None
        return {"type": action_type, "payload": {"layer": layer}}

    if action_type in ("SHOW_ROUTE", "SHOW_ALTERNATIVE_ROUTE", "FIT_ROUTE_BOUNDS"):
        route_id = payload.get("route_id")
        if not isinstance(route_id, str) or not route_id.strip():
            return None
        return {"type": action_type, "payload": {"route_id": route_id.strip()}}

    if action_type == "ZOOM_TO_LOCATION":
        try:
            lat, lon = validate_coordinates(payload.get("latitude"), payload.get("longitude"))
        except ValidationAppError:
            return None
        normalized_payload: dict[str, Any] = {"latitude": lat, "longitude": lon}
        zoom = payload.get("zoom")
        if isinstance(zoom, int) and not isinstance(zoom, bool) and 1 <= zoom <= 18:
            normalized_payload["zoom"] = zoom
        return {"type": action_type, "payload": normalized_payload}

    if action_type == "SHOW_LOCATION_MARKER":
        try:
            lat, lon = validate_coordinates(payload.get("latitude"), payload.get("longitude"))
        except ValidationAppError:
            return None
        label = payload.get("label")
        label_str = label.strip() if isinstance(label, str) and label.strip() else "Selected location"
        return {
            "type": action_type,
            "payload": {"latitude": lat, "longitude": lon, "label": label_str},
        }

    return None


def filter_valid_map_actions(actions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Filter and normalize a list of map actions in order."""
    valid: list[dict[str, Any]] = []
    for raw in actions:
        checked = validate_map_action(raw)
        if checked is not None:
            valid.append(checked)
    return valid


def build_route_map_actions(
    route_id: str,
    *,
    include_risk_layer: bool = True,
    is_alternative: bool = False,
) -> list[dict[str, Any]]:
    """Build standard map actions to display and focus a route."""
    raw = [
        {"type": "OPEN_MAP", "payload": {}},
        {
            "type": "SHOW_ALTERNATIVE_ROUTE" if is_alternative else "SHOW_ROUTE",
            "payload": {"route_id": route_id},
        },
        {"type": "FIT_ROUTE_BOUNDS", "payload": {"route_id": route_id}},
    ]
    if include_risk_layer:
        raw.append({"type": "ACTIVATE_LAYER", "payload": {"layer": "risk"}})
    return filter_valid_map_actions(raw)


def build_location_map_actions(
    latitude: float,
    longitude: float,
    label: str,
    *,
    zoom: int = 11,
    activate_layer: str | None = None,
) -> list[dict[str, Any]]:
    """Build map actions to mark and zoom into a geographic point."""
    raw: list[dict[str, Any]] = [
        {"type": "OPEN_MAP", "payload": {}},
        {
            "type": "SHOW_LOCATION_MARKER",
            "payload": {"latitude": latitude, "longitude": longitude, "label": label},
        },
        {
            "type": "ZOOM_TO_LOCATION",
            "payload": {"latitude": latitude, "longitude": longitude, "zoom": zoom},
        },
    ]
    if activate_layer:
        raw.append({"type": "ACTIVATE_LAYER", "payload": {"layer": activate_layer}})
    return filter_valid_map_actions(raw)
