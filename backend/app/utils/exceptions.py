"""Application exception hierarchy mapped to API contract error codes."""

from __future__ import annotations


class AppError(Exception):
    """Base application error serialized via standard error envelope."""

    status_code = 500
    code = "INTERNAL_SERVER_ERROR"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code


class InvalidRequestError(AppError):
    status_code = 400
    code = "INVALID_REQUEST"


class ValidationAppError(AppError):
    status_code = 422
    code = "VALIDATION_ERROR"


class AuthenticationError(AppError):
    status_code = 401
    code = "AUTHENTICATION_REQUIRED"


class EmailNotVerifiedError(AppError):
    status_code = 403
    code = "EMAIL_NOT_VERIFIED"


class ConflictError(AppError):
    status_code = 409
    code = "CONFLICT"


class NotFoundError(AppError):
    status_code = 404
    code = "RESOURCE_NOT_FOUND"


class LocationNotFoundError(AppError):
    status_code = 404
    code = "LOCATION_NOT_FOUND"


class RouteNotFoundError(AppError):
    status_code = 404
    code = "ROUTE_NOT_FOUND"


class SessionNotFoundError(AppError):
    status_code = 404
    code = "SESSION_NOT_FOUND"


class WeatherProviderError(AppError):
    status_code = 502
    code = "WEATHER_PROVIDER_UNAVAILABLE"


class RoutingProviderError(AppError):
    status_code = 502
    code = "ROUTING_PROVIDER_UNAVAILABLE"


class TrafficProviderError(AppError):
    status_code = 503
    code = "TRAFFIC_PROVIDER_UNAVAILABLE"


class GeminiProviderError(AppError):
    status_code = 503
    code = "GEMINI_UNAVAILABLE"


class DatabaseError(AppError):
    status_code = 500
    code = "DATABASE_ERROR"
