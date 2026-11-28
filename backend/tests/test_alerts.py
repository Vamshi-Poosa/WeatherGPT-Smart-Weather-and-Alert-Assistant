"""Tests for weather alert CRUD, scheduler evaluation, and duplicate prevention."""

from __future__ import annotations

from app.services.alert_service import evaluate_enabled_alerts


def test_alerts_crud_and_validation(client):
    bad = client.post(
        "/api/alerts/create",
        json={
            "name": "Invalid Rain Alert",
            "latitude": 17.385,
            "longitude": 78.4867,
            "alert_type": "RAIN",
            "threshold": 150,
            "enabled": True,
        },
    )
    assert bad.status_code == 422

    created = client.post(
        "/api/alerts/create",
        json={
            "name": "Heavy Rain Alert",
            "latitude": 17.385,
            "longitude": 78.4867,
            "alert_type": "RAIN",
            "threshold": 60,
            "enabled": True,
        },
    )
    assert created.status_code == 201
    alert_id = created.get_json()["data"]["alert_id"]

    listed = client.get("/api/alerts")
    assert listed.status_code == 200
    assert len(listed.get_json()["data"]["alerts"]) == 1

    patched = client.patch(f"/api/alerts/{alert_id}", json={"enabled": False})
    assert patched.status_code == 200
    assert patched.get_json()["data"]["enabled"] is False

    deleted = client.delete(f"/api/alerts/{alert_id}")
    assert deleted.status_code == 200
    assert client.get("/api/alerts").get_json()["data"]["alerts"] == []


def test_scheduler_evaluation_and_deduplication(app, client, mocker):
    created = client.post(
        "/api/alerts/create",
        json={
            "name": "Rain Spike",
            "latitude": 17.385,
            "longitude": 78.4867,
            "alert_type": "RAIN",
            "threshold": 60,
            "enabled": True,
        },
    )
    assert created.status_code == 201

    mock_point = mocker.patch(
        "app.services.weather_service.get_point_weather",
        side_effect=[
            {"precipitation_probability": 75},
            {"precipitation_probability": 80},
            {"precipitation_probability": 20},
            {"precipitation_probability": 85},
        ],
    )

    with app.app_context():
        assert evaluate_enabled_alerts() == 1
        # Still active -> must not duplicate history
        assert evaluate_enabled_alerts() == 0
        # Drops below threshold -> resets state
        assert evaluate_enabled_alerts() == 0
        # Spikes again -> triggers once more
        assert evaluate_enabled_alerts() == 1
        assert mock_point.call_count == 4

    history = client.get("/api/alerts/history")
    assert history.status_code == 200
    entries = history.get_json()["data"]["history"]
    assert len(entries) == 2
