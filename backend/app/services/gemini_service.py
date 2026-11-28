"""Google Gemini AI integration using the official google-genai SDK."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from flask import current_app
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import ValidationError

from app.schemas.chat_schema import ExtractedIntent
from app.utils.exceptions import GeminiProviderError

logger = logging.getLogger(__name__)
_PLACEHOLDER_PREFIXES = ("your_", "replace_", "change-this")


def _get_client_and_models() -> tuple[genai.Client, list[str]]:
    api_key = (current_app.config.get("GEMINI_API_KEY") or "").strip()
    primary = (current_app.config.get("GEMINI_MODEL") or "").strip()
    fallbacks = current_app.config.get("GEMINI_FALLBACK_MODELS") or []
    if (
        not api_key
        or not primary
        or any(api_key.lower().startswith(prefix) for prefix in _PLACEHOLDER_PREFIXES)
    ):
        raise GeminiProviderError("Gemini AI is not configured on the server.")
    timeout_s = max(12, min(20, int(current_app.config.get("REQUEST_TIMEOUT", 15))))
    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=timeout_s * 1000),
    )
    models = [primary] + [m for m in fallbacks if m and m != primary]
    return client, models


def _strip_json_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return cleaned


def _call_gemini(
    *,
    system_instruction: str,
    prompt: str,
    response_mime_type: str | None = None,
) -> str:
    client, models = _get_client_and_models()
    config_kwargs: dict[str, Any] = {
        "system_instruction": system_instruction,
        "temperature": 0.2,
    }
    if response_mime_type:
        config_kwargs["response_mime_type"] = response_mime_type

    config = types.GenerateContentConfig(**config_kwargs)

    last_error: Exception | None = None
    for model in models:
        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config=config,
            )
            text = (response.text or "").strip()
            if not text:
                raise GeminiProviderError("Gemini returned an empty response.")
            return text
        except genai_errors.APIError as exc:
            last_error = exc
            status_code = getattr(exc, "code", None)
            logger.warning("Gemini API error (model=%s, code=%s): %s", model, status_code, exc)
            if status_code in (400, 401, 403):
                break
        except GeminiProviderError:
            raise
        except Exception as exc:
            last_error = exc
            logger.warning("Unexpected Gemini call failure (model=%s): %s", model, exc)

    raise GeminiProviderError("Gemini AI service is temporarily unavailable.") from last_error


def extract_intent(
    *,
    message: str,
    history: list[dict[str, str]],
    context: dict[str, Any],
    current_iso_time: str,
    user_memory: str = "",
) -> ExtractedIntent:
    """Stage 1: Extract validated structured intent from a natural-language user message."""
    system_prompt = (
        "You are the intent extraction component for WeatherGPT, a weather-aware navigation assistant.\n"
        "Classify the user's request into one intent and return ONLY a valid JSON object matching this schema:\n"
        "{\n"
        '  "intent": "WEATHER_QUERY" | "ROUTE_QUERY" | "ROUTE_WEATHER_ANALYSIS" | "TRAFFIC_QUERY" | "MAP_CONTROL" | "ALTERNATIVE_ROUTE" | "ALERT_CREATE" | "GENERAL_QUESTION",\n'
        '  "source": string or null,\n'
        '  "destination": string or null,\n'
        '  "location": string or null,\n'
        '  "departure_time": ISO 8601 string with timezone offset or null,\n'
        '  "forecast_days": integer (1-16) or null,\n'
        '  "requires_weather_analysis": boolean,\n'
        '  "requires_traffic": boolean,\n'
        '  "map_controls": {\n'
        '    "open_map": boolean or null,\n'
        '    "style": "standard" | "satellite" | "terrain" | null,\n'
        '    "activate_layers": array of "rainfall" | "temperature" | "wind" | "traffic" | "risk",\n'
        '    "deactivate_layers": array of "rainfall" | "temperature" | "wind" | "traffic" | "risk",\n'
        '    "fit_route": boolean,\n'
        '    "zoom_location": string or null,\n'
        '    "zoom_level": integer or null\n'
        "  },\n"
        '  "alert_config": {"name": string|null, "location": string|null, "alert_type": "RAIN"|"TEMPERATURE"|"WIND"|"WEATHER_RISK"|null, "threshold": number|null} or null,\n'
        '  "needs_clarification": boolean,\n'
        '  "clarification_question": string or null\n'
        "}\n"
        "Rules:\n"
        "- Never invent weather data, coordinates, or risk scores.\n"
        "- Resolve relative dates like 'today', 'tomorrow', '8 AM' against the provided current_local_time and preserve its timezone offset.\n"
        "- If the user asks about traveling between two places (e.g. 'Can I travel from A to B...'), use ROUTE_WEATHER_ANALYSIS and set requires_weather_analysis=true.\n"
        "- If the user asks to show/hide layers, switch map style, open/close map, zoom, or fit route, use MAP_CONTROL.\n"
        "- If the user says 'my location', 'current location', 'my area', or 'here', set location/source to null—never put 'current location' or 'my location' as a literal place string.\n"
        "- Recall saved user_memory (such as home city, preferred departure times, or travel notes) whenever the user omits them so you do not ask repeatedly.\n"
        "- If required source or destination for a route is missing and not inferable from context or user_memory, set needs_clarification=true with a short clarification_question."
    )

    prompt_payload = {
        "current_local_time": current_iso_time,
        "user_memory": user_memory,
        "ui_context": context,
        "recent_history": history[-6:],
        "user_message": message,
    }
    prompt_text = json.dumps(prompt_payload, ensure_ascii=False)

    for attempt in range(2):
        raw_text = _call_gemini(
            system_instruction=system_prompt,
            prompt=prompt_text,
            response_mime_type="application/json",
        )
        try:
            parsed = json.loads(_strip_json_fences(raw_text))
            return ExtractedIntent.model_validate(parsed)
        except (json.JSONDecodeError, ValidationError) as exc:
            logger.warning("Invalid Gemini intent JSON (attempt %s): %s", attempt + 1, exc)

    raise GeminiProviderError("Failed to interpret message intent from Gemini.")


def generate_reply(
    *,
    user_message: str,
    intent_name: str,
    verified_data: dict[str, Any],
    history: list[dict[str, str]],
    user_memory: str = "",
) -> str:
    """Stage 2: Generate a concise natural-language reply strictly grounded in verified Python data."""
    system_prompt = (
        "You are WeatherGPT, a helpful, concise weather-aware navigation assistant.\n"
        "Rules:\n"
        "- Base every temperature, wind speed, rain probability, distance, duration, ETA, traffic status, and risk score strictly on the provided verified_data JSON.\n"
        "- Never invent measurements, coordinates, or provider statuses.\n"
        "- Respect user_memory preferences when present without asking the user to repeat them.\n"
        "- If verified_data includes \"time_notice\", include that exact note (\"Showing current data, enter date and time for exact details\") in your response.\n"
        "- If verified_data includes \"forecast_for_target_time\", report the conditions specifically for that requested date and time.\n"
        "- Clearly mention if any provider (like traffic) is unavailable.\n"
        "- Note that risk scores are prototype travel estimates, not official weather warnings.\n"
        "- Keep the reply clear, practical, and concise (2-5 sentences)."
    )

    prompt_payload = {
        "intent": intent_name,
        "user_memory": user_memory,
        "recent_history": history[-6:],
        "user_message": user_message,
        "verified_data": verified_data,
    }
    return _call_gemini(
        system_instruction=system_prompt,
        prompt=json.dumps(prompt_payload, ensure_ascii=False),
    )
