"""Flask application factory for WeatherGPT backend."""

from __future__ import annotations

import logging
from typing import Any

from flask import Flask
from werkzeug.exceptions import HTTPException

from app.config import get_config_class
from app.extensions import cors, db, migrate
from app.routes.alerts import alerts_bp
from app.routes.auth import auth_bp
from app.routes.chat import chat_bp
from app.routes.geocoding import geocode_bp
from app.routes.health import health_bp
from app.routes.locations import locations_bp
from app.routes.routing import routing_bp
from app.routes.settings import settings_bp
from app.routes.traffic import traffic_bp
from app.routes.weather import weather_bp
from app.scheduler.alert_scheduler import init_scheduler
from app.utils.exceptions import AppError
from app.utils.logging_config import configure_logging
from app.utils.response import error_response

logger = logging.getLogger(__name__)


def _parse_cors_origins(raw_origins: str) -> list[str]:
    origins = [item.strip() for item in raw_origins.split(",") if item.strip()]
    if "http://localhost:5173" in origins and "http://127.0.0.1:5173" not in origins:
        origins.append("http://127.0.0.1:5173")
    return origins or ["http://localhost:5173", "http://127.0.0.1:5173"]


def _register_error_handlers(app: Flask) -> None:
    @app.errorhandler(AppError)
    def handle_app_error(exc: AppError):
        logger.warning("Application error [%s]: %s", exc.code, exc.message)
        return error_response(exc.code, exc.message, exc.status_code)

    @app.errorhandler(HTTPException)
    def handle_http_exception(exc: HTTPException):
        code_map = {
            400: "INVALID_REQUEST",
            404: "RESOURCE_NOT_FOUND",
            405: "INVALID_REQUEST",
            413: "INVALID_REQUEST",
            415: "INVALID_REQUEST",
            422: "VALIDATION_ERROR",
        }
        code = code_map.get(exc.code or 500, "INTERNAL_SERVER_ERROR")
        message = exc.description or "Request failed."
        return error_response(code, message, exc.code or 500)

    @app.errorhandler(Exception)
    def handle_unexpected_error(exc: Exception):
        logger.exception("Unhandled server exception: %s", exc)
        return error_response(
            "INTERNAL_SERVER_ERROR",
            "An unexpected internal error occurred.",
            500,
        )


def create_app(
    config_name: str | None = None,
    config_overrides: dict[str, Any] | None = None,
) -> Flask:
    """Create and configure the WeatherGPT Flask application."""
    app = Flask(__name__)
    config_class = get_config_class(config_name)
    app.config.from_object(config_class)
    if config_overrides:
        app.config.update(config_overrides)

    configure_logging(app.config.get("LOG_LEVEL", "INFO"))

    origins = _parse_cors_origins(app.config.get("FRONTEND_URL", ""))
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": origins}},
        methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
        supports_credentials=True,
    )
    db.init_app(app)
    from app import models  # noqa: F401
    migrate.init_app(app, db)

    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(geocode_bp)
    app.register_blueprint(weather_bp)
    app.register_blueprint(routing_bp)
    app.register_blueprint(traffic_bp)
    app.register_blueprint(alerts_bp)
    app.register_blueprint(locations_bp)
    app.register_blueprint(settings_bp)
    _register_error_handlers(app)
    init_scheduler(app)

    logger.info("WeatherGPT backend initialized (env=%s)", app.config.get("FLASK_ENV"))
    return app
