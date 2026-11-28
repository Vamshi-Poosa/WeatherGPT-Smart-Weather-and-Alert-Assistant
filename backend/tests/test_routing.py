"""Tests for geocoding and OSRM route generation."""

from __future__ import annotations

import requests

from app.services.geocoding_service import clear_geocoding_cache, geocode_place


def test_geocode_place_success_and_missing(app, mocker):
    clear_geocoding_cache()
    mock_get = mocker.patch("app.services.geocoding_service.requests.get")
    ok_resp = mocker.MagicMock()
    ok_resp.json.return_value = {
        "results": [{"name": "Hyderabad", "latitude": 17.385, "longitude": 78.4867}]
    }
    empty_resp = mocker.MagicMock()
    empty_resp.json.return_value = {"results": []}
    mock_get.side_effect = [ok_resp, empty_resp]

    resolved = geocode_place("Hyderabad")
    assert resolved == {"name": "Hyderabad", "latitude": 17.385, "longitude": 78.4867}

    from app.utils.exceptions import LocationNotFoundError
    import pytest

    with pytest.raises(LocationNotFoundError):
        geocode_place("AtlantisUnknownXYZ")


def test_generate_route_endpoint_with_alternatives(client, mocker):
    mock_get = mocker.patch("app.services.routing_service.requests.get")
    osrm_resp = mocker.MagicMock()
    osrm_resp.json.return_value = {
        "code": "Ok",
        "routes": [
            {
                "distance": 275400.0,
                "duration": 17100.0,
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[78.4867, 17.385], [79.5, 17.0], [80.648, 16.5062]],
                },
            },
            {
                "distance": 295000.0,
                "duration": 18900.0,
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[78.4867, 17.385], [79.2, 16.8], [80.648, 16.5062]],
                },
            },
        ],
    }
    mock_get.return_value = osrm_resp

    response = client.post(
        "/api/routes/generate",
        json={
            "source": {"name": "Hyderabad", "latitude": 17.385, "longitude": 78.4867},
            "destination": {"name": "Vijayawada", "latitude": 16.5062, "longitude": 80.648},
            "departure_time": "2026-11-29T08:00:00+05:30",
            "alternatives": True,
        },
    )
    assert response.status_code == 200
    routes = response.get_json()["data"]["routes"]
    assert len(routes) == 2
    assert routes[0]["is_primary"] is True
    assert routes[1]["is_primary"] is False
    assert routes[0]["distance_km"] == 275.4
    assert routes[0]["duration_minutes"] == 285
    assert routes[0]["estimated_arrival"] == "2026-11-29T12:45:00+05:30"
    assert routes[0]["geometry"]["coordinates"][0] == [78.4867, 17.385]


def test_generate_route_provider_failure(client, mocker):
    mocker.patch(
        "app.services.routing_service.requests.get",
        side_effect=requests.RequestException("OSRM down"),
    )
    res = client.post(
        "/api/routes/generate",
        json={
            "source": {"name": "Hyderabad", "latitude": 17.385, "longitude": 78.4867},
            "destination": {"name": "Vijayawada", "latitude": 16.5062, "longitude": 80.648},
            "departure_time": "2026-11-29T08:00:00+05:30",
            "alternatives": False,
        },
    )
    assert res.status_code == 502
    assert res.get_json()["error"]["code"] == "ROUTING_PROVIDER_UNAVAILABLE"


def test_generate_route_optional_departure_uses_current_data_notice(client, mocker):
    mock_get = mocker.patch("app.services.routing_service.requests.get")
    osrm_resp = mocker.MagicMock()
    osrm_resp.json.return_value = {
        "code": "Ok",
        "routes": [
            {
                "distance": 120000.0,
                "duration": 7200.0,
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[78.4867, 17.385], [79.5, 17.0], [80.648, 16.5062]],
                },
            }
        ],
    }
    mock_get.return_value = osrm_resp

    res = client.post(
        "/api/routes/generate",
        json={
            "source": {"name": "Hyderabad", "latitude": 17.385, "longitude": 78.4867},
            "destination": {"name": "Vijayawada", "latitude": 16.5062, "longitude": 80.648},
        },
    )
    assert res.status_code == 200
    data = res.get_json()["data"]
    assert data["using_current_time"] is True
    assert data["notice"] == "Showing current data, enter date and time for exact details"
    assert len(data["routes"]) == 1
