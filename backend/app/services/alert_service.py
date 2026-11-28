"""Weather alert CRUD and evaluation service."""

from __future__ import annotations

import logging
from typing import Any

from app.extensions import db
from app.models import AlertHistory, WeatherAlert
from app.services import risk_service, weather_service
from app.utils.datetime_utils import utc_now
from app.utils.exceptions import NotFoundError, ValidationAppError
from app.utils.validators import validate_coordinates

logger = logging.getLogger(__name__)
SUPPORTED_ALERT_TYPES = frozenset({"RAIN", "TEMPERATURE", "WIND", "WEATHER_RISK"})


def validate_alert_threshold(alert_type: str, threshold: Any) -> float:
    """Validate threshold value according to alert type."""
    if alert_type not in SUPPORTED_ALERT_TYPES:
        raise ValidationAppError(
            "alert_type must be one of RAIN, TEMPERATURE, WIND, WEATHER_RISK."
        )
    if isinstance(threshold, bool) or threshold is None:
        raise ValidationAppError("threshold must be a numeric value.")
    try:
        val = float(threshold)
    except (TypeError, ValueError) as exc:
        raise ValidationAppError("threshold must be a numeric value.") from exc

    if alert_type in ("RAIN", "WEATHER_RISK") and not (0.0 <= val <= 100.0):
        raise ValidationAppError(f"{alert_type} threshold must be between 0 and 100.")
    if alert_type == "WIND" and val < 0.0:
        raise ValidationAppError("WIND threshold must be >= 0.")
    if alert_type == "TEMPERATURE" and not (-100.0 <= val <= 100.0):
        raise ValidationAppError("TEMPERATURE threshold must be between -100 and 100.")
    return val


def create_alert(payload: dict[str, Any]) -> dict[str, Any]:
    name = payload.get("name")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 100:
        raise ValidationAppError("name must be a non-empty string up to 100 characters.")

    lat, lon = validate_coordinates(payload.get("latitude"), payload.get("longitude"))
    alert_type = payload.get("alert_type")
    threshold = validate_alert_threshold(str(alert_type), payload.get("threshold"))

    enabled = payload.get("enabled", True)
    if not isinstance(enabled, bool):
        raise ValidationAppError("enabled must be a boolean.")

    alert = WeatherAlert(
        name=name.strip(),
        latitude=lat,
        longitude=lon,
        alert_type=str(alert_type),
        threshold=threshold,
        enabled=enabled,
    )
    db.session.add(alert)
    db.session.commit()
    return alert.to_dict()


def list_alerts() -> list[dict[str, Any]]:
    alerts = db.session.query(WeatherAlert).order_by(WeatherAlert.id.desc()).all()
    return [alert.to_dict() for alert in alerts]


def update_alert(alert_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    alert = db.session.get(WeatherAlert, alert_id)
    if alert is None:
        raise NotFoundError(f"Alert {alert_id} not found.")

    if "name" in payload:
        name = payload["name"]
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 100:
            raise ValidationAppError("name must be a non-empty string up to 100 characters.")
        alert.name = name.strip()

    if "latitude" in payload or "longitude" in payload:
        lat, lon = validate_coordinates(
            payload.get("latitude", alert.latitude),
            payload.get("longitude", alert.longitude),
        )
        alert.latitude = lat
        alert.longitude = lon

    new_type = str(payload.get("alert_type", alert.alert_type))
    if "alert_type" in payload or "threshold" in payload:
        new_threshold = validate_alert_threshold(
            new_type, payload.get("threshold", alert.threshold)
        )
        alert.alert_type = new_type
        alert.threshold = new_threshold

    if "enabled" in payload:
        if not isinstance(payload["enabled"], bool):
            raise ValidationAppError("enabled must be a boolean.")
        alert.enabled = payload["enabled"]
        if not alert.enabled:
            alert.is_active = False

    alert.updated_at = utc_now()
    db.session.commit()
    return alert.to_dict()


def delete_alert(alert_id: int) -> None:
    alert = db.session.get(WeatherAlert, alert_id)
    if alert is None:
        raise NotFoundError(f"Alert {alert_id} not found.")
    db.session.delete(alert)
    db.session.commit()


def list_alert_history() -> list[dict[str, Any]]:
    entries = (
        db.session.query(AlertHistory)
        .order_by(AlertHistory.triggered_at.desc(), AlertHistory.id.desc())
        .limit(100)
        .all()
    )
    return [entry.to_dict() for entry in entries]


def _extract_observed_value(alert: WeatherAlert) -> float | None:
    if alert.alert_type == "RAIN":
        point = weather_service.get_point_weather(alert.latitude, alert.longitude)
        return point.get("precipitation_probability")

    if alert.alert_type == "TEMPERATURE":
        current = weather_service.get_current_weather(alert.latitude, alert.longitude)
        return current.get("temperature_c")

    if alert.alert_type == "WIND":
        current = weather_service.get_current_weather(alert.latitude, alert.longitude)
        return current.get("wind_speed_kmh")

    if alert.alert_type == "WEATHER_RISK":
        hourly = weather_service.get_hourly_forecast(alert.latitude, alert.longitude, hours=1)
        rows = hourly.get("hourly") or []
        if not rows:
            return None
        risk = risk_service.calculate_segment_risk(rows[0])
        return risk.get("score")

    return None


def evaluate_enabled_alerts() -> int:
    """Evaluate all enabled alerts and record transitions into alert_history."""
    alerts = db.session.query(WeatherAlert).filter_by(enabled=True).all()
    triggered_count = 0

    for alert in alerts:
        try:
            observed = _extract_observed_value(alert)
            if observed is None:
                continue

            condition_active = float(observed) >= float(alert.threshold)
            if condition_active and not alert.is_active:
                severity = (
                    "HIGH"
                    if alert.threshold > 0 and float(observed) >= float(alert.threshold) * 1.25
                    else "MODERATE"
                )
                msg = (
                    f"{alert.name}: {alert.alert_type} observed at {observed} "
                    f"(threshold {alert.threshold})."
                )
                db.session.add(
                    AlertHistory(
                        alert_id=alert.id,
                        message=msg,
                        observed_value=float(observed),
                        severity=severity,
                    )
                )
                alert.is_active = True
                triggered_count += 1
                logger.info("Alert triggered [%s]: %s", alert.id, msg)
            elif not condition_active and alert.is_active:
                alert.is_active = False
        except Exception as exc:
            logger.warning("Failed to evaluate alert %s: %s", alert.id, exc)

    db.session.commit()
    return triggered_count
