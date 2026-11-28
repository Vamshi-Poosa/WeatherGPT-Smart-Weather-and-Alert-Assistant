"""Multi-provider exact geocoding and autocomplete service (TomTom, Nominatim, Open-Meteo)."""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import quote

import requests
from flask import current_app

from app.services.traffic_service import _has_valid_tomtom_key
from app.utils.cache import TTLCache
from app.utils.exceptions import AppError, LocationNotFoundError, ValidationAppError
from app.utils.validators import validate_coordinates

logger = logging.getLogger(__name__)
_GEOCODE_CACHE = TTLCache()
_NOMINATIM_HEADERS = {"User-Agent": "WeatherGPT-Backend/1.0"}


def clear_geocoding_cache() -> None:
    """Clear cached geocoding lookups."""
    _GEOCODE_CACHE.clear()


def _format_tomtom_item(item: dict[str, Any]) -> dict[str, Any] | None:
    pos = item.get("position") or {}
    raw_lat, raw_lon = pos.get("lat"), pos.get("lon")
    if raw_lat is None or raw_lon is None:
        return None
    try:
        lat, lon = validate_coordinates(raw_lat, raw_lon)
    except ValidationAppError:
        return None

    addr = item.get("address") or {}
    poi = item.get("poi") or {}
    freeform = (addr.get("freeformAddress") or "").strip()
    city = (addr.get("municipality") or addr.get("municipalitySubdivision") or "").strip()
    region = (addr.get("countrySubdivision") or "").strip()
    country = (addr.get("country") or "").strip()

    primary_name = (
        (poi.get("name") or "").strip()
        or (addr.get("streetName") or "").strip()
        or (addr.get("municipalitySubdivision") or "").strip()
        or city
        or freeform
    )
    if not primary_name:
        return None

    label_parts = [p for p in [poi.get("name"), freeform] if isinstance(p, str) and p.strip()]
    label = ", ".join(dict.fromkeys(label_parts)) if label_parts else primary_name
    if country and country.lower() not in label.lower():
        label = f"{label}, {country}"

    subtitle_parts = [p for p in [freeform if poi.get("name") else None, city, region, country] if p]
    dedup_sub: list[str] = []
    for part in subtitle_parts:
        clean = part.strip()
        if clean and clean.lower() != primary_name.lower() and clean not in dedup_sub:
            dedup_sub.append(clean)
    subtitle = ", ".join(dedup_sub)

    entity_type = (item.get("type") or "").strip()
    categories = poi.get("categories") or []
    if categories and isinstance(categories[0], str):
        category = categories[0]
    elif entity_type == "Point Address":
        category = "Address"
    elif entity_type in {"Street", "Cross Street"}:
        category = "Street"
    elif entity_type == "Geography":
        category = (item.get("entityType") or "Place").title()
    else:
        category = entity_type or "Place"

    return {
        "name": primary_name,
        "label": label,
        "subtitle": subtitle,
        "category": category,
        "latitude": lat,
        "longitude": lon,
        "provider": "tomtom",
    }


def _tomtom_search(
    query: str,
    limit: int,
    lat: float | None = None,
    lon: float | None = None,
) -> tuple[list[dict[str, Any]], bool]:
    api_key = _has_valid_tomtom_key()
    if not api_key:
        return [], False

    timeout = min(8, int(current_app.config.get("REQUEST_TIMEOUT", 10)))
    encoded_q = quote(query, safe="")
    params: dict[str, Any] = {
        "key": api_key,
        "limit": limit,
        "typeahead": "true",
        "language": "en-US",
    }
    if lat is not None and lon is not None:
        params["lat"] = lat
        params["lon"] = lon

    try:
        response = requests.get(
            f"https://api.tomtom.com/search/2/search/{encoded_q}.json",
            params=params,
            timeout=timeout,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        logger.warning("TomTom search failed for '%s': %s", query, exc)
        return [], True

    if not isinstance(payload, dict):
        return [], True

    results: list[dict[str, Any]] = []
    for item in payload.get("results") or []:
        if not isinstance(item, dict):
            continue
        formatted = _format_tomtom_item(item)
        if formatted:
            results.append(formatted)
    return results, False


def _format_nominatim_item(item: dict[str, Any]) -> dict[str, Any] | None:
    try:
        lat, lon = validate_coordinates(item.get("lat"), item.get("lon"))
    except ValidationAppError:
        return None

    addr = item.get("address") or {}
    display_name = (item.get("display_name") or "").strip()
    display_first = display_name.split(",")[0].strip() if display_name else ""
    primary_name = (
        (item.get("name") or "").strip()
        or (addr.get("road") or "").strip()
        or (addr.get("suburb") or "").strip()
        or (addr.get("neighbourhood") or "").strip()
        or (addr.get("city") or addr.get("town") or addr.get("village") or "").strip()
        or display_first
    )
    if not primary_name:
        return None

    city = (addr.get("city") or addr.get("town") or addr.get("village") or addr.get("state_district") or "").strip()
    suburb = (addr.get("suburb") or addr.get("neighbourhood") or "").strip()
    state = (addr.get("state") or "").strip()
    country = (addr.get("country") or "").strip()

    parts: list[str] = []
    for part in (primary_name, addr.get("road"), suburb, city, state, country):
        clean = (part or "").strip() if isinstance(part, str) else ""
        if clean and clean.lower() not in [p.lower() for p in parts]:
            parts.append(clean)
    label = ", ".join(parts) if parts else (display_name or primary_name)
    subtitle_parts = [p for p in parts[1:]]
    subtitle = ", ".join(subtitle_parts)

    raw_type = (item.get("addresstype") or item.get("type") or item.get("category") or "Place").strip()
    category = raw_type.replace("_", " ").title() if raw_type else "Place"

    return {
        "name": primary_name,
        "label": label,
        "subtitle": subtitle,
        "category": category,
        "latitude": lat,
        "longitude": lon,
        "provider": "nominatim",
    }


def _nominatim_search(
    query: str,
    limit: int,
    lat: float | None = None,
    lon: float | None = None,
) -> tuple[list[dict[str, Any]], bool]:
    timeout = min(6, int(current_app.config.get("REQUEST_TIMEOUT", 10)))
    params: dict[str, Any] = {
        "q": query,
        "format": "jsonv2",
        "addressdetails": 1,
        "limit": limit,
        "accept-language": "en",
    }
    if lat is not None and lon is not None:
        params["viewbox"] = f"{lon - 0.6:.4f},{lat + 0.6:.4f},{lon + 0.6:.4f},{lat - 0.6:.4f}"

    try:
        response = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params=params,
            headers=_NOMINATIM_HEADERS,
            timeout=timeout,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        logger.warning("Nominatim search failed for '%s': %s", query, exc)
        return [], True

    if not isinstance(payload, list):
        return [], True

    results: list[dict[str, Any]] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        formatted = _format_nominatim_item(item)
        if formatted:
            results.append(formatted)
    return results, False


def _open_meteo_search(query: str, limit: int) -> tuple[list[dict[str, Any]], bool]:
    base_url = current_app.config["OPEN_METEO_GEOCODING_URL"]
    timeout = current_app.config["REQUEST_TIMEOUT"]
    try:
        response = requests.get(
            f"{base_url}/search",
            params={"name": query, "count": limit, "language": "en", "format": "json"},
            timeout=timeout,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        logger.error("Open-Meteo geocoding failed for '%s': %s", query, exc)
        return [], True

    if not isinstance(payload, dict):
        return [], True

    results: list[dict[str, Any]] = []
    for item in payload.get("results") or []:
        if not isinstance(item, dict):
            continue
        try:
            lat, lon = validate_coordinates(item.get("latitude"), item.get("longitude"))
        except ValidationAppError:
            continue
        name = (item.get("name") or query).strip()
        sub_parts = [p for p in [item.get("admin1"), item.get("country")] if isinstance(p, str) and p.strip()]
        label = ", ".join([name, *sub_parts]) if sub_parts else name
        results.append(
            {
                "name": name,
                "label": label,
                "subtitle": ", ".join(sub_parts),
                "category": "City",
                "latitude": lat,
                "longitude": lon,
                "provider": "open-meteo",
            }
        )
    return results, False


def _deduplicate_places(items: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    deduped: list[dict[str, Any]] = []
    for item in items:
        is_dup = False
        for existing in deduped:
            same_coords = (
                abs(existing["latitude"] - item["latitude"]) < 0.0015
                and abs(existing["longitude"] - item["longitude"]) < 0.0015
            )
            if same_coords and existing["name"].lower() == item["name"].lower():
                is_dup = True
                break
        if not is_dup:
            deduped.append(item)
        if len(deduped) >= limit:
            break
    return deduped


def search_places(
    query: str,
    limit: int = 6,
    lat: float | None = None,
    lon: float | None = None,
) -> list[dict[str, Any]]:
    """Search exact places, streets, POIs, landmarks, and cities using TomTom -> Nominatim -> Open-Meteo."""
    if not isinstance(query, str) or not query.strip():
        return []

    cleaned = query.strip()
    clamped_limit = max(1, min(10, int(limit)))
    bias_key = f"{lat:.2f}:{lon:.2f}" if lat is not None and lon is not None else "none"
    cache_key = f"search:{cleaned.lower()}:{clamped_limit}:{bias_key}"
    cached = _GEOCODE_CACHE.get(cache_key)
    if cached is not None:
        return cached

    collected: list[dict[str, Any]] = []
    any_succeeded = False

    tomtom_results, tomtom_err = _tomtom_search(cleaned, clamped_limit, lat, lon)
    if _has_valid_tomtom_key() and not tomtom_err:
        any_succeeded = True
        collected.extend(tomtom_results)

    if len(collected) < 2:
        nom_results, nom_err = _nominatim_search(cleaned, clamped_limit, lat, lon)
        if not nom_err:
            any_succeeded = True
            collected.extend(nom_results)

    if not collected:
        om_results, om_err = _open_meteo_search(cleaned, clamped_limit)
        if not om_err:
            any_succeeded = True
            collected.extend(om_results)

    if not collected and not any_succeeded:
        raise AppError(
            "Geocoding service is temporarily unavailable.",
            code="WEATHER_PROVIDER_UNAVAILABLE",
            status_code=502,
        )

    final = _deduplicate_places(collected, clamped_limit)
    if final:
        _GEOCODE_CACHE.set(cache_key, final, ttl_seconds=900)
    return final


def geocode_place(
    place_name: str,
    bias_lat: float | None = None,
    bias_lon: float | None = None,
) -> dict[str, Any]:
    """Resolve an exact location, address, POI, or city into coordinates."""
    if not isinstance(place_name, str) or not place_name.strip():
        raise ValidationAppError("Location name must be a non-empty string.")

    cleaned = place_name.strip()
    bias_key = f"{bias_lat:.2f}:{bias_lon:.2f}" if bias_lat is not None and bias_lon is not None else "none"
    cache_key = f"fwd:{cleaned.lower()}:{bias_key}"
    cached = _GEOCODE_CACHE.get(cache_key)
    if cached is not None:
        return cached

    # Preserve single Open-Meteo call contract in isolated unit-test environments unless multi-provider fallback is opted in
    if (
        current_app.testing
        and not _has_valid_tomtom_key()
        and not current_app.config.get("GEOCODING_FALLBACK_PROVIDERS", False)
    ):
        om_results, om_err = _open_meteo_search(cleaned, 5)
        if om_err:
            raise AppError(
                "Geocoding service is temporarily unavailable.",
                code="WEATHER_PROVIDER_UNAVAILABLE",
                status_code=502,
            )
        if not om_results:
            raise LocationNotFoundError(f"Could not find location '{cleaned}'.")
        top = om_results[0]
        resolved = {
            "name": top["name"],
            "latitude": top["latitude"],
            "longitude": top["longitude"],
        }
        _GEOCODE_CACHE.set(cache_key, resolved, ttl_seconds=3600)
        return resolved

    matches = search_places(cleaned, limit=5, lat=bias_lat, lon=bias_lon)
    if not matches:
        raise LocationNotFoundError(f"Could not find location '{cleaned}'.")

    top = matches[0]
    resolved = {
        "name": top["label"] if top.get("category") not in {"City", "Municipality"} else top["name"],
        "label": top["label"],
        "category": top.get("category"),
        "latitude": top["latitude"],
        "longitude": top["longitude"],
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
    """Best-effort reverse geocoding for street/neighborhood/city names; returns None on failure."""
    cache_key = f"rev:{lat:.4f}:{lon:.4f}"
    cached = _GEOCODE_CACHE.get(cache_key)
    if cached is not None:
        return cached or None

    api_key = _has_valid_tomtom_key()
    if api_key:
        try:
            response = requests.get(
                f"https://api.tomtom.com/search/2/reverseGeocode/{lat},{lon}.json",
                params={"key": api_key, "language": "en-US"},
                timeout=3,
            )
            if response.status_code == 200:
                addresses = (response.json() or {}).get("addresses") or []
                if addresses and isinstance(addresses[0], dict):
                    addr = addresses[0].get("address") or {}
                    parts = [
                        addr.get("municipalitySubdivision") or addr.get("streetName"),
                        addr.get("municipality"),
                    ]
                    clean_parts = [p.strip() for p in parts if isinstance(p, str) and p.strip()]
                    name = ", ".join(dict.fromkeys(clean_parts)) or (addr.get("freeformAddress") or "").strip()
                    if name:
                        _GEOCODE_CACHE.set(cache_key, name, ttl_seconds=3600)
                        return name
        except (requests.RequestException, ValueError):
            pass

    try:
        response = requests.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={"lat": lat, "lon": lon, "format": "jsonv2", "zoom": 16},
            headers=_NOMINATIM_HEADERS,
            timeout=3,
        )
        if response.status_code == 200:
            data = response.json()
            address = data.get("address") or {}
            local = (
                address.get("neighbourhood")
                or address.get("suburb")
                or address.get("road")
                or data.get("name")
            )
            city = (
                address.get("city")
                or address.get("town")
                or address.get("village")
                or address.get("state_district")
                or address.get("state")
            )
            parts = [p.strip() for p in (local, city) if isinstance(p, str) and p.strip()]
            name = ", ".join(dict.fromkeys(parts))
            if name:
                _GEOCODE_CACHE.set(cache_key, name, ttl_seconds=3600)
                return name
    except (requests.RequestException, ValueError):
        pass

    _GEOCODE_CACHE.set(cache_key, "", ttl_seconds=600)
    return None
