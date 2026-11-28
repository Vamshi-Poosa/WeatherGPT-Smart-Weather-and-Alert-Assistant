"""Tests for Open-Meteo weather service and weather API endpoints."""

from __future__ import annotations

import requests

from app.services.weather_service import clear_weather_cache, map_weather_code


def test_weather_code_mapping():
    assert map_weather_code(0) == "Clear sky"
    assert map_weather_code(2) == "Partly cloudy"
    assert map_weather_code(95) == "Thunderstorm"
    assert map_weather_code(None) is None


def test_current_weather_endpoint_and_caching(client, mocker):
    clear_weather_cache()
    mock_get = mocker.patch("app.services.weather_service.requests.get")
    mocker.patch("app.services.weather_service.reverse_geocode_name", return_value="Hyderabad")
    mock_resp = mocker.MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "utc_offset_seconds": 19800,
        "current": {
            "time": "2026-11-28T10:00",
            "temperature_2m": 29.0,
            "apparent_temperature": 31.0,
            "relative_humidity_2m": 65,
            "precipitation": 0.0,
            "weather_code": 2,
            "wind_speed_10m": 12.0,
            "visibility": 10000,
        },
    }
    mock_get.return_value = mock_resp

    res1 = client.get("/api/weather/current?lat=17.385&lon=78.4867")
    assert res1.status_code == 200
    body = res1.get_json()
    assert body["success"] is True
    assert body["data"]["location"]["name"] == "Hyderabad"
    assert body["data"]["condition"] == "Partly cloudy"
    assert body["data"]["visibility_km"] == 10.0
    assert body["data"]["observed_at"] == "2026-11-28T10:00:00+05:30"

    # Second call should hit cache rather than Open-Meteo
    res2 = client.get("/api/weather/current?lat=17.385&lon=78.4867")
    assert res2.status_code == 200
    assert mock_get.call_count == 1


def test_daily_and_hourly_and_point_weather(client, mocker):
    clear_weather_cache()
    mock_get = mocker.patch("app.services.weather_service.requests.get")
    mocker.patch("app.services.weather_service.reverse_geocode_name", return_value="Hyderabad")

    daily_resp = mocker.MagicMock()
    daily_resp.json.return_value = {
        "daily": {
            "time": ["2026-11-29"],
            "temperature_2m_min": [22.0],
            "temperature_2m_max": [30.0],
            "weather_code": [2],
            "precipitation_probability_max": [20],
            "wind_speed_10m_max": [14.0],
        }
    }
    hourly_resp = mocker.MagicMock()
    hourly_resp.json.return_value = {
        "utc_offset_seconds": 19800,
        "hourly": {
            "time": ["2026-11-28T11:00"],
            "temperature_2m": [29.0],
            "precipitation_probability": [10],
            "precipitation": [0.0],
            "wind_speed_10m": [12.0],
            "weather_code": [2],
        },
    }
    point_resp = mocker.MagicMock()
    point_resp.json.return_value = {
        "current": {
            "temperature_2m": 29.0,
            "relative_humidity_2m": 65,
            "weather_code": 2,
            "wind_speed_10m": 12.0,
        },
        "hourly": {"precipitation_probability": [10]},
    }
    mock_get.side_effect = [daily_resp, hourly_resp, point_resp]

    res_daily = client.get("/api/weather/forecast?lat=17.385&lon=78.4867&days=7")
    assert res_daily.status_code == 200
    assert len(res_daily.get_json()["data"]["forecast"]) == 1

    res_hourly = client.get("/api/weather/hourly?lat=17.385&lon=78.4867&hours=24")
    assert res_hourly.status_code == 200
    assert res_hourly.get_json()["data"]["hourly"][0]["time"] == "2026-11-28T11:00:00+05:30"

    res_point = client.get("/api/weather/point?lat=17.385&lon=78.4867")
    assert res_point.status_code == 200
    assert res_point.get_json()["data"]["precipitation_probability"] == 10


def test_weather_validation_and_provider_failure(client, mocker):
    clear_weather_cache()
    bad = client.get("/api/weather/current?lat=120&lon=78.4")
    assert bad.status_code == 422
    assert bad.get_json()["error"]["code"] == "VALIDATION_ERROR"

    mocker.patch(
        "app.services.weather_service.requests.get",
        side_effect=requests.RequestException("timeout"),
    )
    failed = client.get("/api/weather/current?lat=17.385&lon=78.4867")
    assert failed.status_code == 502
    assert failed.get_json()["error"]["code"] == "WEATHER_PROVIDER_UNAVAILABLE"


def test_spatial_weather_layer_endpoint(client, mocker):
    clear_weather_cache()
    mock_get = mocker.patch("app.services.weather_service.requests.get")
    batch_resp = mocker.MagicMock()
    batch_resp.json.return_value = [
        {
            "current": {
                "temperature_2m": 28.0 + idx * 0.2,
                "precipitation": 0.0,
                "weather_code": 2,
                "wind_speed_10m": 12.0,
            },
            "hourly": {"precipitation_probability": [15]},
        }
        for idx in range(9)
    ]
    mock_get.return_value = batch_resp

    res = client.get("/api/weather/layer?lat=17.385&lon=78.4867&span_deg=1.0")
    assert res.status_code == 200
    data = res.get_json()["data"]
    assert len(data["points"]) == 9
    assert data["points"][0]["risk_level"] == "LOW"
    assert data["points"][0]["condition"] == "Partly cloudy"
