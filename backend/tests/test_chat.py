"""Tests for Gemini chat orchestration, map actions, and chat history endpoints."""

from __future__ import annotations

from app.schemas.chat_schema import ExtractedIntent, MapControlsIntent
from app.services.map_action_service import filter_valid_map_actions, validate_map_action


def test_map_action_validation():
    assert validate_map_action({"type": "OPEN_MAP", "payload": {}}) == {
        "type": "OPEN_MAP",
        "payload": {},
    }
    assert validate_map_action({"type": "SET_MAP_STYLE", "payload": {"style": "satellite"}}) is not None
    assert validate_map_action({"type": "SET_MAP_STYLE", "payload": {"style": "neon"}}) is None
    assert validate_map_action({"type": "ACTIVATE_LAYER", "payload": {"layer": "rainfall"}}) is not None
    assert validate_map_action({"type": "ACTIVATE_LAYER", "payload": {"layer": "lava"}}) is None
    assert validate_map_action({"type": "HACK_BROWSER", "payload": {}}) is None
    assert (
        validate_map_action(
            {"type": "ZOOM_TO_LOCATION", "payload": {"latitude": 999, "longitude": 78.4}}
        )
        is None
    )

    filtered = filter_valid_map_actions(
        [
            {"type": "SET_MAP_STYLE", "payload": {"style": "dark"}},
            {"type": "INVALID_ACTION", "payload": {}},
            {"type": "ACTIVATE_LAYER", "payload": {"layer": "rainfall"}},
        ]
    )
    assert len(filtered) == 2


def test_chat_route_weather_orchestration_and_history(client, mocker):
    mocker.patch(
        "app.services.gemini_service.extract_intent",
        return_value=ExtractedIntent(
            intent="ROUTE_WEATHER_ANALYSIS",
            source="Hyderabad",
            destination="Vijayawada",
            departure_time="2026-11-29T08:00:00+05:30",
            requires_weather_analysis=True,
        ),
    )
    mocker.patch(
        "app.services.geocoding_service.geocode_place",
        side_effect=[
            {"name": "Hyderabad", "latitude": 17.385, "longitude": 78.4867},
            {"name": "Vijayawada", "latitude": 16.5062, "longitude": 80.648},
        ],
    )
    mocker.patch(
        "app.services.routing_service.generate_routes",
        return_value=[
            {
                "route_id": "route_001",
                "source": "Hyderabad",
                "destination": "Vijayawada",
                "distance_km": 275.4,
                "duration_minutes": 285,
                "estimated_arrival": "2026-11-29T12:45:00+05:30",
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[78.4867, 17.385], [80.648, 16.5062]],
                },
                "is_primary": True,
            }
        ],
    )
    mocker.patch(
        "app.services.risk_service.analyze_route_weather",
        return_value={
            "route_id": "route_001",
            "overall_risk": {
                "score": 20,
                "level": "LOW",
                "summary": "Estimated travel weather risk is low.",
                "factors": [{"type": "RAIN", "level": "LOW", "description": "Low rain chance."}],
                "data_completeness": 1.0,
                "is_estimate": True,
            },
            "segments": [
                {
                    "latitude": 17.385,
                    "longitude": 78.4867,
                    "estimated_arrival": "2026-11-29T08:00:00+05:30",
                    "temperature_c": 28.0,
                    "precipitation_mm": 0.0,
                    "precipitation_probability": 15,
                    "wind_speed_kmh": 12.0,
                    "condition": "Partly cloudy",
                    "risk_score": 15,
                    "risk_level": "LOW",
                    "data_available": True,
                }
            ],
        },
    )
    mocker.patch(
        "app.services.gemini_service.generate_reply",
        return_value="Your 275.4 km route from Hyderabad to Vijayawada has low estimated weather risk.",
    )

    res = client.post(
        "/api/chat",
        json={
            "session_id": "session_001",
            "message": "Can I travel from Hyderabad to Vijayawada tomorrow at 8 AM?",
            "context": {
                "active_route_id": None,
                "selected_map_style": "standard",
                "active_layers": [],
                "selected_location": None,
            },
        },
    )
    assert res.status_code == 200
    data = res.get_json()["data"]
    assert data["session_id"] == "session_001"
    assert data["intent"] == "ROUTE_WEATHER_ANALYSIS"
    assert data["route"]["route_id"] == "route_001"
    assert data["risk"]["level"] == "LOW"
    assert data["provider_status"]["traffic"] == "unavailable"
    action_types = [a["type"] for a in data["map_actions"]]
    assert action_types == ["OPEN_MAP", "SHOW_ROUTE", "FIT_ROUTE_BOUNDS", "ACTIVATE_LAYER"]

    hist = client.get("/api/chat/history/session_001")
    assert hist.status_code == 200
    messages = hist.get_json()["data"]["messages"]
    assert len(messages) == 2
    assert messages[0]["role"] == "user"
    assert messages[1]["role"] == "assistant"

    cleared = client.delete("/api/chat/history/session_001")
    assert cleared.status_code == 200
    hist_after = client.get("/api/chat/history/session_001")
    assert hist_after.get_json()["data"]["messages"] == []


def test_chat_map_control_intent(client, mocker):
    mocker.patch(
        "app.services.gemini_service.extract_intent",
        return_value=ExtractedIntent(
            intent="MAP_CONTROL",
            map_controls=MapControlsIntent(
                style="satellite",
                activate_layers=["rainfall"],
            ),
        ),
    )

    res = client.post(
        "/api/chat",
        json={
            "session_id": "session_map",
            "user_id": "user_42",
            "message": "Switch to satellite and show rainfall",
        },
    )
    assert res.status_code == 200
    body_data = res.get_json()["data"]
    actions = body_data["map_actions"]
    assert actions == [
        {"type": "SET_MAP_STYLE", "payload": {"style": "satellite"}},
        {"type": "ACTIVATE_LAYER", "payload": {"layer": "rainfall"}},
    ]

    meta = body_data["file_metadata"]
    assert meta["user_id"].startswith("usr_")
    assert meta["file_name"] == "session_map.txt"
    assert meta["secure_filename"] == "session_map.txt"
    assert meta["mime_type"] == "text/plain"
    assert meta["file_size_bytes"] > 0

    from pathlib import Path

    transcript_path = Path(meta["file_path"])
    assert transcript_path.exists()
    content = transcript_path.read_text(encoding="utf-8")
    assert f"User ID: {meta['user_id']}" in content
    assert "Switch to satellite and show rainfall" in content


def test_chat_transcript_secure_filename_sanitizes_traversal(client, mocker):
    mocker.patch(
        "app.services.gemini_service.extract_intent",
        return_value=ExtractedIntent(
            intent="MAP_CONTROL",
            map_controls=MapControlsIntent(open_map=True),
        ),
    )

    res = client.post(
        "/api/chat",
        json={
            "session_id": "../../evil session!@#",
            "message": "Open map",
        },
    )
    assert res.status_code == 200
    meta = res.get_json()["data"]["file_metadata"]
    assert ".." not in meta["secure_filename"]
    assert "/" not in meta["secure_filename"]
    assert meta["secure_filename"].endswith(".txt")
    assert meta["mime_type"] == "text/plain"

    from pathlib import Path

    transcript_path = Path(meta["file_path"])
    assert transcript_path.exists()

    # Also verify delete removes the .txt transcript on disk for a URL-valid session_id
    res2 = client.post(
        "/api/chat",
        json={
            "session_id": "session_cleanup_99",
            "message": "Open map",
        },
    )
    assert res2.status_code == 200
    cleanup_path = Path(res2.get_json()["data"]["file_metadata"]["file_path"])
    assert cleanup_path.exists()

    del_res = client.delete("/api/chat/history/session_cleanup_99")
    assert del_res.status_code == 200
    assert not cleanup_path.exists()
