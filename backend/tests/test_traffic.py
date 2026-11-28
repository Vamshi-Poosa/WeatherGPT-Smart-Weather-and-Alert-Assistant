"""Tests for TomTom traffic service and traffic API endpoints."""

from __future__ import annotations

from app.services.traffic_service import clear_traffic_cache


def test_traffic_unavailable_without_api_key(client):
    clear_traffic_cache()
    flow_res = client.get("/api/traffic/flow?lat=17.385&lon=78.4867")
    assert flow_res.status_code == 200
    assert flow_res.get_json()["data"]["available"] is False
    assert flow_res.get_json()["data"]["traffic"] == []

    inc_res = client.get("/api/traffic/incidents?lat=17.385&lon=78.4867&radius_km=10")
    assert inc_res.status_code == 200
    assert inc_res.get_json()["data"]["available"] is False
    assert inc_res.get_json()["data"]["incidents"] == []


def test_traffic_flow_and_incidents_when_configured(app, client, mocker):
    clear_traffic_cache()
    app.config["TOMTOM_API_KEY"] = "real-looking-tomtom-key"
    mock_get = mocker.patch("app.services.traffic_service.requests.get")

    flow_resp = mocker.MagicMock()
    flow_resp.json.return_value = {
        "flowSegmentData": {
            "currentSpeed": 35,
            "freeFlowSpeed": 60,
            "currentTravelTime": 120,
            "freeFlowTravelTime": 70,
        }
    }
    inc_resp = mocker.MagicMock()
    inc_resp.json.return_value = {
        "incidents": [
            {
                "geometry": {"coordinates": [78.4867, 17.385]},
                "properties": {
                    "id": "inc_1",
                    "iconCategory": "ACCIDENT",
                    "magnitudeOfDelay": 2,
                    "events": [{"description": "Lane blocked"}],
                },
            }
        ]
    }
    mock_get.side_effect = [flow_resp, inc_resp]

    flow = client.get("/api/traffic/flow?lat=17.385&lon=78.4867")
    assert flow.status_code == 200
    flow_data = flow.get_json()["data"]
    assert flow_data["available"] is True
    assert flow_data["traffic"][0]["congestion_level"] == "MODERATE"

    inc = client.get("/api/traffic/incidents?lat=17.385&lon=78.4867&radius_km=10")
    assert inc.status_code == 200
    inc_data = inc.get_json()["data"]
    assert inc_data["available"] is True
    assert inc_data["incidents"][0]["incident_id"] == "inc_1"
