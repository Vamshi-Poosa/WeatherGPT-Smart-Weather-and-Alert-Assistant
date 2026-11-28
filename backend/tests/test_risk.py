"""Tests for route sampling, Haversine distance, arrival estimation, and deterministic risk."""

from __future__ import annotations

from app.services.risk_service import (
    calculate_segment_risk,
    classify_risk_level,
    haversine_km,
    sample_route_coordinates,
)


def test_haversine_distance():
    assert haversine_km(17.385, 78.4867, 17.385, 78.4867) == 0.0
    dist = haversine_km(17.385, 78.4867, 16.5062, 80.648)
    assert 240.0 < dist < 260.0


def test_sample_route_coordinates_preserves_endpoints():
    coords = [
        [78.4867, 17.385],
        [78.9, 17.2],
        [79.4, 17.0],
        [80.0, 16.75],
        [80.648, 16.5062],
    ]
    samples, total_km = sample_route_coordinates(coords, interval_km=25.0)
    assert total_km > 200.0
    assert samples[0]["latitude"] == 17.385
    assert samples[-1]["latitude"] == 16.5062
    assert len(samples) >= 3


def test_deterministic_risk_bands_and_missing_factors():
    assert classify_risk_level(10) == "LOW"
    assert classify_risk_level(25) == "MODERATE"
    assert classify_risk_level(55) == "HIGH"
    assert classify_risk_level(85) == "SEVERE"

    clear_risk = calculate_segment_risk(
        {
            "temperature_c": 26.0,
            "precipitation_probability": 5,
            "precipitation_mm": 0.0,
            "wind_speed_kmh": 10.0,
            "weather_code": 0,
        }
    )
    assert clear_risk["level"] == "LOW"
    assert clear_risk["data_completeness"] == 1.0

    storm_risk = calculate_segment_risk(
        {
            "temperature_c": 22.0,
            "precipitation_probability": 90,
            "precipitation_mm": 12.0,
            "wind_speed_kmh": 65.0,
            "weather_code": 95,
        }
    )
    assert storm_risk["level"] in ("HIGH", "SEVERE")
    assert storm_risk["score"] > 70

    partial = calculate_segment_risk({"temperature_c": 24.0})
    assert partial["data_completeness"] == 0.25
    assert partial["score"] is not None

    unavailable = calculate_segment_risk(None)
    assert unavailable["score"] is None
    assert unavailable["level"] == "UNAVAILABLE"


def test_route_weather_analysis_endpoint(client, mocker):
    mocker.patch(
        "app.services.risk_service.get_hourly_window_for_route",
        return_value=[
            {
                "time": "2026-11-29T08:00:00+05:30",
                "temperature_c": 28.0,
                "precipitation_probability": 10,
                "precipitation_mm": 0.0,
                "wind_speed_kmh": 12.0,
                "weather_code": 2,
                "condition": "Partly cloudy",
            },
            {
                "time": "2026-11-29T10:00:00+05:30",
                "temperature_c": 30.0,
                "precipitation_probability": 60,
                "precipitation_mm": 4.0,
                "wind_speed_kmh": 28.0,
                "weather_code": 63,
                "condition": "Moderate rain",
            },
        ],
    )

    res = client.post(
        "/api/routes/weather-analysis",
        json={
            "route_id": "route_001",
            "departure_time": "2026-11-29T08:00:00+05:30",
            "duration_minutes": 120,
            "coordinates": [[78.4867, 17.385], [80.648, 16.5062]],
        },
    )
    assert res.status_code == 200
    data = res.get_json()["data"]
    assert data["route_id"] == "route_001"
    assert data["overall_risk"]["is_estimate"] is True
    assert len(data["segments"]) == 2
    assert data["segments"][0]["risk_level"] == "LOW"
    assert data["segments"][1]["risk_score"] > data["segments"][0]["risk_score"]
