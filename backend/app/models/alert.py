"""Weather alert configuration and alert trigger history models."""

from __future__ import annotations

from app.extensions import db
from app.utils.datetime_utils import format_iso_datetime, utc_now

BIGINT_PK = db.BigInteger().with_variant(db.Integer, "sqlite")


class WeatherAlert(db.Model):
    """Configured threshold-based weather alert for a geographic point."""

    __tablename__ = "weather_alerts"

    id = db.Column(BIGINT_PK, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    alert_type = db.Column(db.String(30), nullable=False)
    threshold = db.Column(db.Float, nullable=False)
    enabled = db.Column(db.Boolean, nullable=False, default=True)
    is_active = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    history_entries = db.relationship(
        "AlertHistory",
        back_populates="alert",
    )

    def to_dict(self) -> dict:
        return {
            "alert_id": self.id,
            "name": self.name,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "alert_type": self.alert_type,
            "threshold": self.threshold,
            "enabled": bool(self.enabled),
        }


class AlertHistory(db.Model):
    """Persisted record of triggered weather alerts."""

    __tablename__ = "alert_history"
    __table_args__ = (
        db.Index("ix_alert_history_alert_triggered", "alert_id", "triggered_at"),
    )

    id = db.Column(BIGINT_PK, primary_key=True, autoincrement=True)
    alert_id = db.Column(
        BIGINT_PK,
        db.ForeignKey("weather_alerts.id", ondelete="SET NULL"),
        nullable=True,
    )
    message = db.Column(db.Text, nullable=False)
    observed_value = db.Column(db.Float, nullable=True)
    severity = db.Column(db.String(20), nullable=False, default="MODERATE")
    triggered_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utc_now
    )

    alert = db.relationship("WeatherAlert", back_populates="history_entries")

    def to_dict(self) -> dict:
        return {
            "history_id": self.id,
            "alert_id": self.alert_id,
            "message": self.message,
            "observed_value": self.observed_value,
            "severity": self.severity,
            "triggered_at": format_iso_datetime(self.triggered_at),
        }
