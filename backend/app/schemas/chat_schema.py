"""Pydantic schemas for Gemini structured intent extraction and chat requests."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

IntentType = Literal[
    "WEATHER_QUERY",
    "ROUTE_QUERY",
    "ROUTE_WEATHER_ANALYSIS",
    "TRAFFIC_QUERY",
    "MAP_CONTROL",
    "ALTERNATIVE_ROUTE",
    "ALERT_CREATE",
    "GENERAL_QUESTION",
]


class MapControlsIntent(BaseModel):
    open_map: bool | None = None
    style: Literal["standard", "satellite", "terrain", "dark"] | None = None
    activate_layers: list[Literal["rainfall", "temperature", "wind", "traffic", "risk"]] = Field(
        default_factory=list
    )
    deactivate_layers: list[Literal["rainfall", "temperature", "wind", "traffic", "risk"]] = Field(
        default_factory=list
    )
    fit_route: bool = False
    zoom_location: str | None = None
    zoom_level: int | None = None


class AlertConfigIntent(BaseModel):
    name: str | None = None
    location: str | None = None
    alert_type: Literal["RAIN", "TEMPERATURE", "WIND", "WEATHER_RISK"] | None = None
    threshold: float | None = None


class ExtractedIntent(BaseModel):
    intent: IntentType = "GENERAL_QUESTION"
    source: str | None = None
    destination: str | None = None
    location: str | None = None
    departure_time: str | None = None
    forecast_days: int | None = None
    requires_weather_analysis: bool = True
    requires_traffic: bool = False
    map_controls: MapControlsIntent = Field(default_factory=MapControlsIntent)
    alert_config: AlertConfigIntent | None = None
    needs_clarification: bool = False
    clarification_question: str | None = None
