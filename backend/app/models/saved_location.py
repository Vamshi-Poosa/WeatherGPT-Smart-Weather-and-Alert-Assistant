"""Saved user location model."""

from __future__ import annotations

from app.extensions import db
from app.utils.datetime_utils import utc_now

BIGINT_PK = db.BigInteger().with_variant(db.Integer, "sqlite")


class SavedLocation(db.Model):
    """Persisted bookmark for a user-saved geographic location."""

    __tablename__ = "saved_locations"

    id = db.Column(BIGINT_PK, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    def to_dict(self) -> dict:
        return {
            "location_id": self.id,
            "name": self.name,
            "latitude": self.latitude,
            "longitude": self.longitude,
        }
