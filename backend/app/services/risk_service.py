"""Route sampling, arrival-time estimation, and deterministic weather risk engine."""

from __future__ import annotations

import logging
import math
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any

from flask import current_app

from app.services.weather_service import get_hourly_window_for_route
from app.utils.datetime_utils import ensure_utc, format_iso_datetime, parse_iso_datetime, utc_now
from app.utils.exceptions import ValidationAppError
from app.utils.validators import validate_coordinates

logger = logging.getLogger(__name__)

FACTOR_WEIGHTS = {
    "precipitation": 0.35,
    "wind": 0.25,
    "temperature": 0.15,
    "severe_weather": 0.25,
}

WEATHER_CODE_RISK: dict[int, float] = {
    0: 0.0,
    1: 5.0,
    2: 10.0,
    3: 15.0,
    45: 45.0,
    48: 55.0,
    51: 25.0,
    53: 35.0,
    55: 45.0,
    56: 65.0,
    57: 75.0,
    61: 40.0,
    63: 60.0,
    65: 80.0,
    66: 80.0,
    67: 90.0,
    71: 55.0,
    73: 70.0,
    75: 85.0,
    77: 65.0,
    80: 50.0,
    81: 70.0,
    82: 88.0,
    85: 65.0,
    86: 85.0,
    95: 90.0,
    96: 95.0,
    99: 100.0,
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in kilometers between two coordinates."""
    lat1, lon1 = validate_coordinates(lat1, lon1)
    lat2, lon2 = validate_coordinates(lat2, lon2)
    if abs(lat1 - lat2) < 1e-9 and abs(lon1 - lon2) < 1e-9:
        return 0.0

    radius_km = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    return 2.0 * radius_km * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def classify_risk_level(score: int | float | None) -> str:
    """Map deterministic 0-100 risk score into API contract risk band."""
    if score is None:
        return "UNAVAILABLE"
    if score <= 20:
        return "LOW"
    if score <= 40:
        return "MODERATE"
    if score <= 70:
        return "HIGH"
    return "SEVERE"


def sample_route_coordinates(
    coordinates: list[Any],
    interval_km: float = 25.0,
    max_samples: int = 10,
) -> tuple[list[dict[str, float]], float]:
    """Sample ordered points along a GeoJSON [lon, lat] polyline."""
    if not isinstance(coordinates, list) or len(coordinates) < 2:
        raise ValidationAppError("coordinates must contain at least 2 [longitude, latitude] points.")

    validated: list[tuple[float, float]] = []
    for idx, point in enumerate(coordinates):
        if not isinstance(point, (list, tuple)) or len(point) < 2:
            raise ValidationAppError(f"Coordinate at index {idx} must be [longitude, latitude].")
        lat, lon = validate_coordinates(point[1], point[0])
        if not validated or haversine_km(validated[-1][0], validated[-1][1], lat, lon) > 0.0:
            validated.append((lat, lon))

    if len(validated) < 2:
        lat0, lon0 = validate_coordinates(coordinates[0][1], coordinates[0][0])
        return [{"latitude": lat0, "longitude": lon0, "distance_from_start_km": 0.0}], 0.0

    cumulative: list[float] = [0.0]
    for idx in range(1, len(validated)):
        seg_dist = haversine_km(
            validated[idx - 1][0],
            validated[idx - 1][1],
            validated[idx][0],
            validated[idx][1],
        )
        cumulative.append(cumulative[-1] + seg_dist)

    total_distance_km = cumulative[-1]
    effective_interval = max(5.0, interval_km)
    if total_distance_km > 0 and max_samples > 2:
        min_interval_for_cap = total_distance_km / (max_samples - 1)
        effective_interval = max(effective_interval, min_interval_for_cap)

    samples: list[dict[str, float]] = [
        {
            "latitude": validated[0][0],
            "longitude": validated[0][1],
            "distance_from_start_km": 0.0,
        }
    ]
    last_sampled_dist = 0.0

    for idx in range(1, len(validated) - 1):
        dist = cumulative[idx]
        if (dist - last_sampled_dist) >= effective_interval and (
            total_distance_km - dist
        ) >= (effective_interval * 0.4):
            samples.append(
                {
                    "latitude": validated[idx][0],
                    "longitude": validated[idx][1],
                    "distance_from_start_km": round(dist, 2),
                }
            )
            last_sampled_dist = dist

    # For medium-short routes with many vertices, include midpoint if nothing intermediate was picked
    if len(samples) == 1 and total_distance_km >= 5.0 and len(validated) >= 3:
        mid_idx = len(validated) // 2
        samples.append(
            {
                "latitude": validated[mid_idx][0],
                "longitude": validated[mid_idx][1],
                "distance_from_start_km": round(cumulative[mid_idx], 2),
            }
        )

    samples.append(
        {
            "latitude": validated[-1][0],
            "longitude": validated[-1][1],
            "distance_from_start_km": round(total_distance_km, 2),
        }
    )
    return samples, round(total_distance_km, 2)


def _score_precipitation(prob: float | None, mm: float | None) -> float | None:
    scores = []
    if prob is not None:
        scores.append(max(0.0, min(100.0, float(prob))))
    if mm is not None:
        scores.append(max(0.0, min(100.0, float(mm) * 12.0)))
    if not scores:
        return None
    return max(scores)


def _score_wind(wind_kmh: float | None) -> float | None:
    if wind_kmh is None:
        return None
    w = max(0.0, float(wind_kmh))
    if w <= 15.0:
        return w
    if w <= 40.0:
        return 15.0 + ((w - 15.0) / 25.0) * 40.0
    if w <= 70.0:
        return 55.0 + ((w - 40.0) / 30.0) * 35.0
    return min(100.0, 90.0 + ((w - 70.0) / 30.0) * 10.0)


def _score_temperature(temp_c: float | None) -> float | None:
    if temp_c is None:
        return None
    t = float(temp_c)
    if 12.0 <= t <= 30.0:
        return 5.0
    if t < 12.0:
        return min(100.0, 5.0 + ((12.0 - t) / 22.0) * 95.0)
    return min(100.0, 5.0 + ((t - 30.0) / 15.0) * 95.0)


def _score_severe_weather(weather_code: Any) -> float | None:
    if weather_code is None:
        return None
    try:
        return WEATHER_CODE_RISK.get(int(weather_code), 25.0)
    except (TypeError, ValueError):
        return None


def calculate_segment_risk(weather_point: dict[str, Any] | None) -> dict[str, Any]:
    """Calculate deterministic 0-100 risk score and factors for a single segment."""
    if not weather_point:
        return {
            "score": None,
            "level": "UNAVAILABLE",
            "data_completeness": 0.0,
            "factor_scores": {},
        }

    raw_factors = {
        "precipitation": _score_precipitation(
            weather_point.get("precipitation_probability"),
            weather_point.get("precipitation_mm"),
        ),
        "wind": _score_wind(weather_point.get("wind_speed_kmh")),
        "temperature": _score_temperature(weather_point.get("temperature_c")),
        "severe_weather": _score_severe_weather(weather_point.get("weather_code")),
    }

    available = {k: v for k, v in raw_factors.items() if v is not None}
    if not available:
        return {
            "score": None,
            "level": "UNAVAILABLE",
            "data_completeness": 0.0,
            "factor_scores": {},
        }

    weight_sum = sum(FACTOR_WEIGHTS[k] for k in available)
    weighted_score = sum(FACTOR_WEIGHTS[k] * v for k, v in available.items()) / weight_sum
    final_score = int(round(max(0.0, min(100.0, weighted_score))))

    return {
        "score": final_score,
        "level": classify_risk_level(final_score),
        "data_completeness": round(len(available) / len(FACTOR_WEIGHTS), 2),
        "factor_scores": {k: round(v, 1) for k, v in available.items()},
    }


def _match_forecast_for_time(
    hourly_rows: list[dict[str, Any]],
    target_dt: datetime,
) -> dict[str, Any] | None:
    target_utc = ensure_utc(target_dt)
    best_row = None
    best_diff = timedelta(minutes=91)

    for row in hourly_rows:
        raw_time = row.get("time")
        if not raw_time:
            continue
        try:
            row_dt = ensure_utc(parse_iso_datetime(raw_time, require_timezone=False))
        except ValidationAppError:
            continue
        diff = abs(row_dt - target_utc)
        if diff < best_diff:
            best_diff = diff
            best_row = row

    return best_row


def _build_risk_factors(segments: list[dict[str, Any]]) -> list[dict[str, str]]:
    available_segments = [s for s in segments if s.get("data_available")]
    if not available_segments:
        return [
            {
                "type": "DATA_UNAVAILABLE",
                "level": "UNAVAILABLE",
                "description": "Weather forecast data was unavailable for the requested arrival times.",
            }
        ]

    factors: list[dict[str, str]] = []
    max_precip_prob = max(
        (s.get("precipitation_probability") or 0 for s in available_segments), default=0
    )
    max_wind = max((s.get("wind_speed_kmh") or 0 for s in available_segments), default=0)
    temps = [s["temperature_c"] for s in available_segments if s.get("temperature_c") is not None]

    if max_precip_prob >= 50:
        factors.append(
            {
                "type": "RAIN",
                "level": "HIGH" if max_precip_prob >= 70 else "MODERATE",
                "description": f"Precipitation probability reaches {int(round(max_precip_prob))}% along the route.",
            }
        )
    else:
        factors.append(
            {
                "type": "RAIN",
                "level": "LOW",
                "description": f"Low precipitation probability (peak {int(round(max_precip_prob))}%).",
            }
        )

    if max_wind >= 35:
        factors.append(
            {
                "type": "WIND",
                "level": "HIGH" if max_wind >= 55 else "MODERATE",
                "description": f"Wind speeds up to {round(max_wind, 1)} km/h expected along segments.",
            }
        )

    if temps and (min(temps) <= 2 or max(temps) >= 38):
        factors.append(
            {
                "type": "TEMPERATURE",
                "level": "HIGH" if (min(temps) <= -5 or max(temps) >= 42) else "MODERATE",
                "description": f"Temperature range along route: {min(temps)}°C to {max(temps)}°C.",
            }
        )

    return factors


def analyze_route_weather(
    route_id: str,
    departure_time: str,
    coordinates: list[Any],
    duration_minutes: float | None = None,
) -> dict[str, Any]:
    """Sample route coordinates, estimate arrival times, fetch forecasts, and compute risk."""
    departure_dt = parse_iso_datetime(departure_time, require_timezone=True)
    interval_km = current_app.config.get("ROUTE_SAMPLE_INTERVAL_KM", 25.0)
    samples, total_distance_km = sample_route_coordinates(coordinates, interval_km=interval_km)

    if duration_minutes is not None and duration_minutes > 0:
        total_duration_min = float(duration_minutes)
    else:
        # Fallback average highway/arterial speed when caller omits duration
        total_duration_min = (total_distance_km / 60.0) * 60.0 if total_distance_km > 0 else 0.0

    max_arrival_dt = departure_dt + timedelta(minutes=total_duration_min)
    days_ahead = max(1, (ensure_utc(max_arrival_dt).date() - utc_now().date()).days + 2)
    forecast_days = min(16, max(2, days_ahead))

    app = current_app._get_current_object()

    def _fetch_sample_rows(sample: dict[str, float]) -> list[dict[str, Any]] | None:
        with app.app_context():
            try:
                return get_hourly_window_for_route(
                    sample["latitude"], sample["longitude"], forecast_days=forecast_days
                )
            except Exception as exc:
                logger.warning(
                    "Weather lookup failed for route segment (%.4f, %.4f): %s",
                    sample["latitude"],
                    sample["longitude"],
                    exc,
                )
                return None

    worker_count = max(1, min(6, len(samples)))
    if worker_count > 1:
        with ThreadPoolExecutor(max_workers=worker_count) as executor:
            sample_hourly_lists = list(executor.map(_fetch_sample_rows, samples))
    else:
        sample_hourly_lists = [_fetch_sample_rows(s) for s in samples]

    analyzed_segments: list[dict[str, Any]] = []
    segment_weights_and_scores: list[tuple[float, float]] = []

    for idx, sample in enumerate(samples):
        fraction = (
            sample["distance_from_start_km"] / total_distance_km
            if total_distance_km > 0
            else 0.0
        )
        eta_dt = departure_dt + timedelta(minutes=total_duration_min * fraction)
        eta_iso = format_iso_datetime(eta_dt)

        hourly_rows = sample_hourly_lists[idx]
        matched_weather = _match_forecast_for_time(hourly_rows, eta_dt) if hourly_rows else None

        risk_info = calculate_segment_risk(matched_weather)
        data_available = matched_weather is not None and risk_info["score"] is not None

        segment_entry = {
            "latitude": sample["latitude"],
            "longitude": sample["longitude"],
            "estimated_arrival": eta_iso,
            "temperature_c": matched_weather.get("temperature_c") if matched_weather else None,
            "precipitation_mm": matched_weather.get("precipitation_mm") if matched_weather else None,
            "precipitation_probability": (
                matched_weather.get("precipitation_probability") if matched_weather else None
            ),
            "wind_speed_kmh": matched_weather.get("wind_speed_kmh") if matched_weather else None,
            "condition": matched_weather.get("condition") if matched_weather else None,
            "risk_score": risk_info["score"],
            "risk_level": risk_info["level"],
            "data_available": data_available,
        }
        analyzed_segments.append(segment_entry)

        if data_available:
            prev_dist = samples[idx - 1]["distance_from_start_km"] if idx > 0 else 0.0
            next_dist = (
                samples[idx + 1]["distance_from_start_km"]
                if idx < len(samples) - 1
                else total_distance_km
            )
            coverage_km = max(1.0, (next_dist - prev_dist) / 2.0)
            segment_weights_and_scores.append((coverage_km, float(risk_info["score"])))

    if not segment_weights_and_scores:
        overall_score = None
        overall_level = "UNAVAILABLE"
        summary = (
            "Weather forecast data is unavailable for the requested route and departure time."
        )
    else:
        total_weight = sum(w for w, _ in segment_weights_and_scores)
        weighted_mean = sum(w * s for w, s in segment_weights_and_scores) / total_weight
        peak_score = max(s for _, s in segment_weights_and_scores)
        # Distance-weighted mean (70%) + capped peak-segment contribution (30%)
        overall_score = int(round(max(0.0, min(100.0, 0.70 * weighted_mean + 0.30 * peak_score))))
        overall_level = classify_risk_level(overall_score)
        if overall_level == "LOW":
            summary = "Estimated travel weather risk is low with generally favorable conditions."
        elif overall_level == "MODERATE":
            summary = "Estimated travel weather risk is moderate; monitor rain or wind along some segments."
        elif overall_level == "HIGH":
            summary = "Estimated travel weather risk is high along parts of the route; plan cautiously."
        else:
            summary = "Estimated travel weather risk is severe along parts of the route."

    completeness = round(len(segment_weights_and_scores) / len(analyzed_segments), 2)
    factors = _build_risk_factors(analyzed_segments)

    return {
        "route_id": route_id,
        "overall_risk": {
            "score": overall_score,
            "level": overall_level,
            "summary": summary,
            "factors": factors,
            "data_completeness": completeness,
            "is_estimate": True,
        },
        "segments": analyzed_segments,
    }
