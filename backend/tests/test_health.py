"""Tests for Phase 1 Flask foundation and /api/health endpoint."""

from __future__ import annotations

from app.routes import health as health_module


def test_health_endpoint_healthy(client, mocker):
    mocker.patch.object(health_module, "check_weather_provider", return_value="available")
    mocker.patch.object(health_module, "check_routing_provider", return_value="available")

    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.get_json()
    assert body["success"] is True
    assert body["data"] == {
        "status": "healthy",
        "database": "connected",
        "gemini": "configured",
        "weather_provider": "available",
        "routing_provider": "available",
        "traffic_provider": "unavailable",
    }


def test_health_endpoint_degraded_when_provider_unavailable(client, mocker):
    mocker.patch.object(health_module, "check_weather_provider", return_value="unavailable")
    mocker.patch.object(health_module, "check_routing_provider", return_value="available")

    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.get_json()
    assert body["success"] is True
    assert body["data"]["status"] == "degraded"
    assert body["data"]["weather_provider"] == "unavailable"


def test_404_uses_standard_error_envelope(client):
    response = client.get("/api/does-not-exist")
    assert response.status_code == 404
    body = response.get_json()
    assert body["success"] is False
    assert body["error"]["code"] == "RESOURCE_NOT_FOUND"
    assert isinstance(body["error"]["message"], str)


def test_cors_headers_present_for_configured_frontend(client, mocker):
    mocker.patch.object(health_module, "check_weather_provider", return_value="available")
    mocker.patch.object(health_module, "check_routing_provider", return_value="available")

    response = client.get(
        "/api/health",
        headers={"Origin": "http://localhost:5173"},
    )
    assert response.status_code == 200
    assert response.headers.get("Access-Control-Allow-Origin") == "http://localhost:5173"
