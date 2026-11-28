"""Chat orchestration engine coordinating Gemini, Python services, map actions, and MySQL history."""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from typing import Any

from flask import current_app

from app.extensions import db
from app.models import ChatMessage, ChatSession, User, WeatherAlert
from app.schemas.chat_schema import ExtractedIntent
from app.services import (
    chat_storage_service,
    gemini_service,
    geocoding_service,
    map_action_service,
    risk_service,
    routing_service,
    traffic_service,
    user_memory_service,
    weather_service,
)
from app.utils.datetime_utils import ensure_utc, format_iso_datetime, parse_iso_datetime, utc_now
from app.utils.exceptions import LocationNotFoundError, RoutingProviderError, ValidationAppError, WeatherProviderError

logger = logging.getLogger(__name__)
LOCAL_TZ_OFFSET = timedelta(hours=5, minutes=30)


def _current_local_iso() -> str:
    now_utc = utc_now()
    # Preserve system local timezone when available
    local_now = datetime.now().astimezone()
    return format_iso_datetime(local_now if local_now.tzinfo else now_utc)


def _get_or_create_session(session_id: str, user_id: str | None = None) -> ChatSession:
    session = db.session.query(ChatSession).filter_by(session_id=session_id).first()
    if session is None:
        session = ChatSession(session_id=session_id, user_id=user_id)
        db.session.add(session)
        db.session.flush()
    elif user_id and not session.user_id:
        session.user_id = user_id
    return session


def _recent_history_dicts(session: ChatSession, limit: int = 6) -> list[dict[str, str]]:
    recent = (
        db.session.query(ChatMessage)
        .filter_by(session_id=session.id)
        .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
        .limit(limit)
        .all()
    )
    recent.reverse()
    return [{"role": m.role, "content": m.content} for m in recent]


def _is_current_location_phrase(value: str | None) -> bool:
    if not isinstance(value, str):
        return False
    normalized = " ".join(value.strip().lower().split())
    return normalized in {
        "current location",
        "my location",
        "my current location",
        "current_location",
        "here",
        "my area",
    }


def _resolve_context_location(context: dict[str, Any]) -> dict[str, Any] | None:
    selected = context.get("selected_location")
    if isinstance(selected, dict) and "latitude" in selected and "longitude" in selected:
        try:
            return geocoding_service.resolve_location_input(selected, "selected_location")
        except ValidationAppError:
            return None
    return None


def _context_bias_coords(context: dict[str, Any]) -> tuple[float | None, float | None]:
    loc = _resolve_context_location(context)
    if loc:
        return loc["latitude"], loc["longitude"]
    return None, None


def _resolve_place_or_context(
    place: str | None,
    context: dict[str, Any],
) -> dict[str, Any] | None:
    if place and not _is_current_location_phrase(place):
        bias_lat, bias_lon = _context_bias_coords(context)
        if bias_lat is not None and bias_lon is not None:
            return geocoding_service.geocode_place(place, bias_lat=bias_lat, bias_lon=bias_lon)
        return geocoding_service.geocode_place(place)
    return _resolve_context_location(context)


def _summarize_route_weather(analysis: dict[str, Any]) -> dict[str, Any] | None:
    segments = [s for s in analysis.get("segments", []) if s.get("data_available")]
    if not segments:
        return None
    first = segments[0]
    max_precip = max((s.get("precipitation_probability") or 0 for s in segments), default=0)
    max_wind = max((s.get("wind_speed_kmh") or 0 for s in segments), default=0)
    return {
        "condition": first.get("condition") or "Unavailable",
        "temperature_c": first.get("temperature_c"),
        "precipitation_probability": max_precip,
        "wind_speed_kmh": max_wind,
    }


def _handle_route_intent(
    extracted: ExtractedIntent,
    context: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any] | None, list[dict[str, Any]], dict[str, Any] | None, dict[str, Any] | None, list[dict[str, Any]], dict[str, str]]:
    provider_status = {
        "weather": "available",
        "routing": "available",
        "traffic": "unavailable",
    }

    if not extracted.source or not extracted.destination:
        clarification = (
            extracted.clarification_question
            or "Please specify both your starting location and destination so I can plan the route."
        )
        return (
            {"clarification": clarification},
            None,
            [],
            None,
            None,
            None,
            [],
            provider_status,
        )

    departure_str = extracted.departure_time or context.get("target_datetime")
    using_current_time = False
    if departure_str:
        try:
            parsed_dep = parse_iso_datetime(departure_str, require_timezone=False)
            if parsed_dep.tzinfo is None:
                local_tz = datetime.now().astimezone().tzinfo
                parsed_dep = parsed_dep.replace(tzinfo=local_tz)
            departure_str = format_iso_datetime(parsed_dep)
        except ValidationAppError:
            departure_str = _current_local_iso()
            using_current_time = True
    else:
        departure_str = _current_local_iso()
        using_current_time = True

    app = current_app._get_current_object()

    def _resolve_endpoint(place: str) -> dict[str, Any]:
        with app.app_context():
            resolved = _resolve_place_or_context(place, context)
            if resolved is None:
                raise LocationNotFoundError(
                    "I don't have your current location yet. Please allow browser location access, click on the map, or specify a city name."
                )
            return resolved

    with ThreadPoolExecutor(max_workers=2) as executor:
        src_future = executor.submit(_resolve_endpoint, extracted.source)
        dst_future = executor.submit(_resolve_endpoint, extracted.destination)
        src_geo = src_future.result()
        dst_geo = dst_future.result()

    routes = routing_service.generate_routes(
        source=src_geo,
        destination=dst_geo,
        departure_time=departure_str,
        alternatives=True,
    )
    primary_route = routes[0]
    alternative_routes = routes[1:]

    risk_data = None
    weather_summary = None

    def _run_risk() -> dict[str, Any]:
        with app.app_context():
            return risk_service.analyze_route_weather(
                route_id=primary_route["route_id"],
                departure_time=departure_str,
                coordinates=primary_route["geometry"]["coordinates"],
                duration_minutes=primary_route["duration_minutes"],
            )

    def _run_traffic() -> dict[str, Any]:
        with app.app_context():
            return traffic_service.get_traffic_flow(dst_geo["latitude"], dst_geo["longitude"])

    with ThreadPoolExecutor(max_workers=2) as executor:
        risk_future = executor.submit(_run_risk)
        traffic_future = executor.submit(_run_traffic)

        try:
            analysis = risk_future.result()
            overall = analysis["overall_risk"]
            risk_data = {
                "score": overall["score"],
                "level": overall["level"],
                "summary": overall["summary"],
                "factors": overall["factors"],
            }
            weather_summary = _summarize_route_weather(analysis)
            if overall["level"] == "UNAVAILABLE":
                provider_status["weather"] = "unavailable"
        except WeatherProviderError:
            provider_status["weather"] = "unavailable"

        traffic_info = traffic_future.result()
        if traffic_info.get("available"):
            provider_status["traffic"] = "available"

    is_alt_request = extracted.intent == "ALTERNATIVE_ROUTE" and bool(alternative_routes)
    chosen_route = alternative_routes[0] if is_alt_request else primary_route
    map_actions = map_action_service.build_route_map_actions(
        chosen_route["route_id"],
        include_risk_layer=(risk_data is not None),
        is_alternative=is_alt_request,
    )

    verified = {
        "route": {
            "source": chosen_route["source"],
            "destination": chosen_route["destination"],
            "distance_km": chosen_route["distance_km"],
            "duration_minutes": chosen_route["duration_minutes"],
            "estimated_arrival": chosen_route["estimated_arrival"],
            "alternatives_count": len(alternative_routes),
        },
        "weather_summary": weather_summary,
        "risk": risk_data,
        "traffic_available": provider_status["traffic"] == "available",
        "traffic": traffic_info.get("traffic", []),
        "departure_time_used": departure_str,
        "using_current_time": using_current_time,
    }
    if using_current_time:
        verified["time_notice"] = "Showing current data, enter date and time for exact details"
    return (
        verified,
        primary_route,
        alternative_routes,
        weather_summary,
        risk_data,
        analysis,
        map_actions,
        provider_status,
    )


def _handle_weather_intent(
    extracted: ExtractedIntent,
    context: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any] | None, list[dict[str, Any]], dict[str, str]]:
    provider_status = {"weather": "available", "routing": "available", "traffic": "unavailable"}

    target = _resolve_place_or_context(extracted.location, context)

    if not target:
        return (
            {
                "clarification": (
                    "I don't have your current location yet. Allow browser location access, "
                    "click the locate button or anywhere on the map, or tell me your city name "
                    "(or save your home city in Settings → AI Memory)."
                )
            },
            None,
            [],
            provider_status,
        )

    current = weather_service.get_current_weather(
        target["latitude"], target["longitude"], location_name=target["name"]
    )
    point = weather_service.get_point_weather(target["latitude"], target["longitude"])

    matched_forecast = None
    target_time_iso = None
    using_current_time = True
    target_raw = extracted.departure_time or context.get("target_datetime")
    if target_raw:
        try:
            parsed_target = parse_iso_datetime(target_raw, require_timezone=False)
            if parsed_target.tzinfo is None:
                parsed_target = parsed_target.replace(tzinfo=datetime.now().astimezone().tzinfo)
            target_time_iso = format_iso_datetime(parsed_target)
            hours_delta = int((ensure_utc(parsed_target) - utc_now()).total_seconds() // 3600)
            fetch_hours = max(24, min(384, hours_delta + 6))
            hourly_data = weather_service.get_hourly_forecast(
                target["latitude"], target["longitude"], hours=fetch_hours
            )
            matched_forecast = risk_service._match_forecast_for_time(
                hourly_data.get("hourly") or [], parsed_target
            )
            if matched_forecast is not None:
                using_current_time = False
        except (ValidationAppError, WeatherProviderError):
            matched_forecast = None

    daily = None
    if extracted.forecast_days and extracted.forecast_days > 1:
        days = max(1, min(16, int(extracted.forecast_days)))
        daily = weather_service.get_daily_forecast(
            target["latitude"], target["longitude"], days=days, location_name=target["name"]
        )

    active_metrics = matched_forecast or current
    weather_summary = {
        "condition": active_metrics.get("condition"),
        "temperature_c": active_metrics.get("temperature_c"),
        "precipitation_probability": (
            matched_forecast.get("precipitation_probability")
            if matched_forecast
            else point.get("precipitation_probability")
        ),
        "wind_speed_kmh": active_metrics.get("wind_speed_kmh"),
    }
    map_actions = map_action_service.build_location_map_actions(
        target["latitude"], target["longitude"], target["name"], zoom=11
    )
    verified: dict[str, Any] = {
        "location": target["name"],
        "current_weather": current,
        "precipitation_probability": point.get("precipitation_probability"),
        "daily_forecast": daily["forecast"][:5] if daily else None,
        "using_current_time": using_current_time,
    }
    if matched_forecast is not None:
        verified["target_time"] = target_time_iso
        verified["forecast_for_target_time"] = matched_forecast
    else:
        verified["time_notice"] = "Showing current data, enter date and time for exact details"
    return verified, weather_summary, map_actions, provider_status


def _handle_traffic_intent(
    extracted: ExtractedIntent,
    context: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, str]]:
    provider_status = {"weather": "available", "routing": "available", "traffic": "unavailable"}
    target = _resolve_place_or_context(extracted.location, context)
    if not target:
        return (
            {
                "clarification": "Please allow location access, select a point on the map, or specify a city to check traffic."
            },
            [],
            provider_status,
        )

    flow = traffic_service.get_traffic_flow(target["latitude"], target["longitude"])
    incidents = traffic_service.get_traffic_incidents(target["latitude"], target["longitude"])
    available = bool(flow.get("available") or incidents.get("available"))
    provider_status["traffic"] = "available" if available else "unavailable"

    map_actions = map_action_service.build_location_map_actions(
        target["latitude"],
        target["longitude"],
        target["name"],
        zoom=12,
        activate_layer="traffic",
    )
    return (
        {
            "location": target["name"],
            "traffic_available": available,
            "flow": flow,
            "incidents": incidents,
        },
        map_actions,
        provider_status,
    )


def _handle_map_control_intent(
    extracted: ExtractedIntent,
    context: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    controls = extracted.map_controls
    raw_actions: list[dict[str, Any]] = []

    if controls.open_map is True:
        raw_actions.append({"type": "OPEN_MAP", "payload": {}})
    elif controls.open_map is False:
        raw_actions.append({"type": "CLOSE_MAP", "payload": {}})

    if controls.style:
        raw_actions.append({"type": "SET_MAP_STYLE", "payload": {"style": controls.style}})

    for layer in controls.activate_layers:
        raw_actions.append({"type": "ACTIVATE_LAYER", "payload": {"layer": layer}})

    for layer in controls.deactivate_layers:
        raw_actions.append({"type": "DEACTIVATE_LAYER", "payload": {"layer": layer}})

    if controls.fit_route and context.get("active_route_id"):
        raw_actions.append(
            {"type": "FIT_ROUTE_BOUNDS", "payload": {"route_id": context["active_route_id"]}}
        )

    if controls.zoom_location:
        if _is_current_location_phrase(controls.zoom_location):
            geo = _resolve_context_location(context)
            if not geo:
                raise LocationNotFoundError("Could not determine your current location to zoom to.")
        else:
            bias_lat, bias_lon = _context_bias_coords(context)
            if bias_lat is not None and bias_lon is not None:
                geo = geocoding_service.geocode_place(
                    controls.zoom_location, bias_lat=bias_lat, bias_lon=bias_lon
                )
            else:
                geo = geocoding_service.geocode_place(controls.zoom_location)
        zoom_payload: dict[str, Any] = {
            "latitude": geo["latitude"],
            "longitude": geo["longitude"],
        }
        if controls.zoom_level:
            zoom_payload["zoom"] = controls.zoom_level
        raw_actions.append({"type": "ZOOM_TO_LOCATION", "payload": zoom_payload})
        raw_actions.append(
            {
                "type": "SHOW_LOCATION_MARKER",
                "payload": {
                    "latitude": geo["latitude"],
                    "longitude": geo["longitude"],
                    "label": geo["name"],
                },
            }
        )

    valid_actions = map_action_service.filter_valid_map_actions(raw_actions)
    return {"applied_actions": valid_actions}, valid_actions


def _handle_alert_create_intent(
    extracted: ExtractedIntent,
    context: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    cfg = extracted.alert_config
    if not cfg or not cfg.alert_type or cfg.threshold is None:
        return (
            {
                "clarification": (
                    "Please specify the location, alert type (RAIN, TEMPERATURE, WIND, or WEATHER_RISK), "
                    "and threshold to create an alert."
                )
            },
            [],
        )

    loc_name = cfg.location or extracted.location
    target = _resolve_place_or_context(loc_name, context)
    if not target:
        return (
            {"clarification": "Which location should this weather alert monitor?"},
            [],
        )

    alert_name = (cfg.name or f"{cfg.alert_type.title()} Alert - {target['name']}")[:100]
    alert = WeatherAlert(
        name=alert_name,
        latitude=target["latitude"],
        longitude=target["longitude"],
        alert_type=cfg.alert_type,
        threshold=float(cfg.threshold),
        enabled=True,
    )
    db.session.add(alert)
    db.session.flush()

    map_actions = map_action_service.build_location_map_actions(
        target["latitude"], target["longitude"], target["name"], zoom=11
    )
    return {"created_alert": alert.to_dict()}, map_actions


def process_chat_message(
    *,
    session_id: str,
    message: str,
    context: dict[str, Any] | None = None,
    user_id: str | None = None,
) -> dict[str, Any]:
    """Orchestrate a chat message through Gemini, Python domain services, and DB persistence."""
    cleaned_session_id = session_id.strip()
    cleaned_message = message.strip()
    if not cleaned_session_id or len(cleaned_session_id) > 100:
        raise ValidationAppError("session_id must be a non-empty string up to 100 characters.")
    if not cleaned_message or len(cleaned_message) > 4000:
        raise ValidationAppError("message must be a non-empty string up to 4000 characters.")

    ui_context = context if isinstance(context, dict) else {}
    resolved_user_id = (
        user_id.strip()[:100]
        if isinstance(user_id, str) and user_id.strip()
        else (
            ui_context.get("user_id").strip()[:100]
            if isinstance(ui_context.get("user_id"), str) and ui_context.get("user_id").strip()
            else None
        )
    )
    user_obj = (
        db.session.query(User).filter_by(user_id=resolved_user_id).first()
        if resolved_user_id
        else None
    )
    user_memory = user_memory_service.load_user_memory_for_chat(user_obj)

    session = _get_or_create_session(cleaned_session_id, user_id=resolved_user_id)
    history = _recent_history_dicts(session, limit=6)

    extracted = gemini_service.extract_intent(
        message=cleaned_message,
        history=history,
        context=ui_context,
        current_iso_time=_current_local_iso(),
        user_memory=user_memory,
    )

    route_data = None
    alternative_routes: list[dict[str, Any]] = []
    weather_summary = None
    risk_data = None
    route_analysis = None
    map_actions: list[dict[str, Any]] = []
    provider_status = {
        "weather": "available",
        "routing": "available",
        "traffic": "available" if (current_app.config.get("TOMTOM_API_KEY") or "").strip() else "unavailable",
    }
    verified_data: dict[str, Any] = {}
    direct_reply: str | None = None

    try:
        if extracted.needs_clarification and extracted.clarification_question:
            direct_reply = extracted.clarification_question
        elif extracted.intent in ("ROUTE_QUERY", "ROUTE_WEATHER_ANALYSIS", "ALTERNATIVE_ROUTE"):
            (
                verified_data,
                route_data,
                alternative_routes,
                weather_summary,
                risk_data,
                route_analysis,
                map_actions,
                provider_status,
            ) = _handle_route_intent(extracted, ui_context)
            if "clarification" in verified_data:
                direct_reply = verified_data["clarification"]
        elif extracted.intent == "WEATHER_QUERY":
            verified_data, weather_summary, map_actions, provider_status = _handle_weather_intent(
                extracted, ui_context
            )
            if "clarification" in verified_data:
                direct_reply = verified_data["clarification"]
        elif extracted.intent == "TRAFFIC_QUERY":
            verified_data, map_actions, provider_status = _handle_traffic_intent(
                extracted, ui_context
            )
            if "clarification" in verified_data:
                direct_reply = verified_data["clarification"]
        elif extracted.intent == "MAP_CONTROL":
            verified_data, map_actions = _handle_map_control_intent(extracted, ui_context)
            if not map_actions:
                direct_reply = (
                    "I could not apply that map change because the requested route or control was unavailable."
                )
        elif extracted.intent == "ALERT_CREATE":
            verified_data, map_actions = _handle_alert_create_intent(extracted, ui_context)
            if "clarification" in verified_data:
                direct_reply = verified_data["clarification"]
        else:
            verified_data = {
                "note": "Answer general WeatherGPT usage or conceptual weather/travel questions without inventing live data.",
                "capabilities": [
                    "Route planning with OSRM",
                    "Hourly/daily weather forecasts via Open-Meteo",
                    "Deterministic route weather risk scoring",
                    "Interactive map controls and weather alerts",
                ],
            }
    except (LocationNotFoundError, RoutingProviderError, WeatherProviderError) as exc:
        logger.warning("Domain service error during chat (%s): %s", exc.code, exc.message)
        if exc.code == "WEATHER_PROVIDER_UNAVAILABLE":
            provider_status["weather"] = "unavailable"
        elif exc.code == "ROUTING_PROVIDER_UNAVAILABLE":
            provider_status["routing"] = "unavailable"
        direct_reply = exc.message

    if direct_reply is not None:
        reply_text = direct_reply
    elif extracted.intent == "MAP_CONTROL" and map_actions:
        summary_parts = [a["type"].replace("_", " ").lower() for a in map_actions]
        reply_text = f"Updated the map: {', '.join(summary_parts)}."
    else:
        reply_text = gemini_service.generate_reply(
            user_message=cleaned_message,
            intent_name=extracted.intent,
            verified_data=verified_data,
            history=history,
            user_memory=user_memory,
        )

    user_msg = ChatMessage(
        session_id=session.id,
        role="user",
        content=cleaned_message,
        intent=extracted.intent,
    )
    assistant_msg = ChatMessage(
        session_id=session.id,
        role="assistant",
        content=reply_text,
        intent=extracted.intent,
    )
    session.updated_at = utc_now()
    db.session.add_all([user_msg, assistant_msg])
    db.session.flush()
    chat_storage_service.sync_session_transcript(session)
    db.session.commit()

    response_data: dict[str, Any] = {
        "session_id": session.session_id,
        "message_id": f"msg_{assistant_msg.id}",
        "reply": reply_text,
        "intent": extracted.intent,
        "route": route_data,
        "weather_summary": weather_summary,
        "risk": risk_data,
        "map_actions": map_actions,
        "provider_status": provider_status,
        "file_metadata": session.to_metadata_dict(),
    }
    if alternative_routes:
        response_data["alternative_routes"] = alternative_routes
    if route_analysis is not None:
        response_data["route_analysis"] = route_analysis
    return response_data


def get_session_history(session_id: str) -> dict[str, Any]:
    """Return chronological messages for a chat session."""
    cleaned = session_id.strip()
    if not cleaned:
        raise ValidationAppError("session_id must not be empty.")
    session = db.session.query(ChatSession).filter_by(session_id=cleaned).first()
    if session is None:
        return {"session_id": cleaned, "messages": [], "file_metadata": None}
    return {
        "session_id": session.session_id,
        "messages": [msg.to_dict() for msg in session.messages],
        "file_metadata": session.to_metadata_dict(),
    }


def clear_session_history(session_id: str) -> None:
    """Delete all messages, local transcript file, and the session record for session_id."""
    cleaned = session_id.strip()
    if not cleaned:
        raise ValidationAppError("session_id must not be empty.")
    session = db.session.query(ChatSession).filter_by(session_id=cleaned).first()
    if session is not None:
        chat_storage_service.delete_session_transcript(session)
        db.session.delete(session)
        db.session.commit()
