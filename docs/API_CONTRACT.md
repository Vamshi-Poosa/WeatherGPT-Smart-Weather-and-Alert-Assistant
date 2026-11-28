# WeatherGPT API Contract

**Project:** WeatherGPT: Smart Weather & Navigation Assistant  
**Version:** 1.0.0  
**Backend:** Python + Flask  
**Frontend:** React 19 + Vite  
**AI Provider:** Google Gemini API  
**Database:** MySQL  
**Maps:** Leaflet + OpenStreetMap  
**Weather Provider:** Open-Meteo  
**Routing Provider:** OSRM  
**Traffic Provider:** TomTom  

**Backend Base URL:** `http://localhost:5000/api`

---

# 1. PROJECT ARCHITECTURE

WeatherGPT is a conversational weather-aware navigation assistant.

Users interact with the application through natural language.

Example:

"Can I travel from Hyderabad to Vijayawada tomorrow at 8 AM?"

The application must:

1. Understand the user's request.
2. Identify source, destination, and departure time.
3. Generate a route.
4. Retrieve weather forecasts along the route.
5. Retrieve traffic information when available.
6. Calculate weather-related travel risks.
7. Generate a conversational response.
8. Display the route and relevant information on the map.
9. Execute structured map actions returned by the backend.

### Component responsibilities

| Component | Responsibility |
|---|---|
| React | UI, chat, map, charts, user interactions |
| Flask | API endpoints and business logic |
| Gemini | Natural-language understanding and response generation |
| Open-Meteo | Weather information |
| OSRM | Route generation |
| TomTom | Traffic information |
| MySQL | Persistent application data |
| APScheduler | Periodic weather-alert checks |

**Important:** Gemini must only be integrated into the Flask backend. The frontend must never communicate directly with Gemini.

---

# 2. GENERAL API CONVENTIONS

## 2.1 Base URL

```text
http://localhost:5000/api
```

Frontend `.env`:

```env
VITE_API_BASE_URL=http://localhost:5000/api
```

## 2.2 Request format

All requests containing JSON must use:

```http
Content-Type: application/json
```

## 2.3 Standard success response

```json
{
  "success": true,
  "data": {},
  "message": "Request completed successfully"
}
```

## 2.4 Standard error response

```json
{
  "success": false,
  "error": {
    "code": "INVALID_REQUEST",
    "message": "Invalid request parameters"
  }
}
```

## 2.5 HTTP status codes

| Status | Description |
|---|---|
| 200 | Successful request |
| 201 | Resource created |
| 400 | Invalid request |
| 401 | Authentication required |
| 404 | Resource not found |
| 422 | Validation error |
| 429 | Rate limit exceeded |
| 500 | Internal server error |
| 502 | External provider error |
| 503 | External service unavailable |

## 2.6 Data conventions

| Data | Format |
|---|---|
| Date | YYYY-MM-DD |
| Time | HH:MM |
| Timestamp | ISO 8601 with timezone |
| Temperature | Celsius |
| Wind speed | km/h |
| Precipitation | mm |
| Distance | km |
| Duration | minutes |
| Coordinates | Decimal degrees |

All departure timestamps must include a timezone or be interpreted using an explicitly supplied IANA timezone.

Example:

```text
2026-11-29T08:00:00+05:30
```

**Coordinate convention:**

- GeoJSON: `[longitude, latitude]`
- Leaflet: `[latitude, longitude]`

The frontend must convert coordinates when rendering GeoJSON geometries.

---

# 3. API ENDPOINT OVERVIEW

| Module | Method | Endpoint | Description |
|---|---|---|---|
| Health | GET | `/api/health` | Backend health |
| Chat | POST | `/api/chat` | Send conversational message |
| Chat | GET | `/api/chat/history/<session_id>` | Retrieve history |
| Chat | DELETE | `/api/chat/history/<session_id>` | Clear history |
| Weather | GET | `/api/weather/current` | Current weather |
| Weather | GET | `/api/weather/forecast` | Daily forecast |
| Weather | GET | `/api/weather/hourly` | Hourly forecast |
| Weather | GET | `/api/weather/point` | Weather at coordinates |
| Routes | POST | `/api/routes/generate` | Generate route |
| Routes | POST | `/api/routes/weather-analysis` | Route weather analysis |
| Traffic | GET | `/api/traffic/flow` | Traffic flow |
| Traffic | GET | `/api/traffic/incidents` | Traffic incidents |
| Alerts | POST | `/api/alerts/create` | Create alert |
| Alerts | GET | `/api/alerts` | Retrieve alerts |
| Alerts | PATCH | `/api/alerts/<alert_id>` | Update alert |
| Alerts | DELETE | `/api/alerts/<alert_id>` | Delete alert |
| Alerts | GET | `/api/alerts/history` | Alert history |
| Locations | GET | `/api/locations` | Retrieve saved locations |
| Locations | POST | `/api/locations` | Save location |
| Locations | DELETE | `/api/locations/<location_id>` | Delete location |
| Auth | POST | `/api/auth/register` | Register user & send 6-digit email OTP |
| Auth | POST | `/api/auth/verify-otp` | Verify registration OTP & set HTTP-only session cookie |
| Auth | POST | `/api/auth/resend-otp` | Resend verification OTP |
| Auth | POST | `/api/auth/login` | Log in verified user & set HTTP-only session cookie |
| Auth | POST | `/api/auth/logout` | Revoke session & clear cookie |
| Auth | GET | `/api/auth/me` | Get authenticated user profile |
| Auth | POST | `/api/auth/forgot-password` | Issue password reset code |
| Auth | POST | `/api/auth/reset-password` | Reset password with code |

---

# 3A. AUTHENTICATION API

All service endpoints (`/api/chat*`, `/api/weather/*`, `/api/routes/*`, `/api/traffic/*`, `/api/alerts*`, `/api/locations*`) require an authenticated, OTP-verified user checked against the `users` and `auth_tokens` tables via either an HTTP-only cookie (`weathergpt_session`, with `withCredentials: true`) or `Authorization: Bearer <token>`.

- `POST /api/auth/register` — `{ "name", "email", "password" }` → `201` with `data.requires_otp: true`, `data.email_sent`.
- `POST /api/auth/verify-otp` — `{ "email", "code" }` → `200` with `data.user`, `data.access_token`, `data.token_type`, `data.expires_at` + sets HTTP-only cookie + sends welcome email.
- `POST /api/auth/resend-otp` — `{ "email" }` → `200` with `data.email_sent`.
- `POST /api/auth/login` — `{ "email", "password" }` → `200` with `data.user`, `data.access_token`, `data.token_type`, `data.expires_at` + sets HTTP-only cookie (`403 EMAIL_NOT_VERIFIED` if OTP not yet verified).
- `POST /api/auth/logout` — revokes active session token in DB and clears cookie → `200`.
- `GET /api/auth/me` — returns `{ "user": { "user_id", "name", "email", "is_verified", "created_at" } }` or `401 AUTHENTICATION_REQUIRED`.
- `POST /api/auth/forgot-password` — `{ "email" }` → `200`.
- `POST /api/auth/reset-password` — `{ "email", "code", "new_password" }` → `200`.

---

# 4. CHAT API

## 4.1 Send a message

**Endpoint:**

```http
POST /api/chat
```

The backend must process natural-language messages using Gemini.

### Request

```json
{
  "session_id": "session_001",
  "message": "Can I travel from Hyderabad to Vijayawada tomorrow at 8 AM?",
  "context": {
    "active_route_id": null,
    "selected_map_style": "standard",
    "active_layers": [],
    "selected_location": null
  }
}
```

### Response

```json
{
  "success": true,
  "data": {
    "session_id": "session_001",
    "message_id": "msg_001",
    "reply": "Your journey is approximately 275 km. Here is your weather-aware travel analysis.",
    "intent": "ROUTE_WEATHER_ANALYSIS",
    "route": {
      "route_id": "route_001",
      "source": "Hyderabad",
      "destination": "Vijayawada",
      "distance_km": 275.4,
      "duration_minutes": 285,
      "estimated_arrival": "2026-11-29T12:45:00+05:30",
      "geometry": {
        "type": "LineString",
        "coordinates": [
          [78.4867, 17.3850],
          [80.6480, 16.5062]
        ]
      }
    },
    "weather_summary": {
      "condition": "Partly cloudy",
      "temperature_c": 28,
      "precipitation_probability": 15,
      "wind_speed_kmh": 12
    },
    "risk": {
      "score": 20,
      "level": "LOW",
      "summary": "No major weather-related travel risks detected.",
      "factors": [
        {
          "type": "RAIN",
          "level": "LOW",
          "description": "Low precipitation probability."
        }
      ]
    },
    "map_actions": [
      {
        "type": "OPEN_MAP",
        "payload": {}
      },
      {
        "type": "SHOW_ROUTE",
        "payload": {
          "route_id": "route_001"
        }
      },
      {
        "type": "FIT_ROUTE_BOUNDS",
        "payload": {
          "route_id": "route_001"
        }
      },
      {
        "type": "ACTIVATE_LAYER",
        "payload": {
          "layer": "risk"
        }
      }
    ],
    "provider_status": {
      "weather": "available",
      "routing": "available",
      "traffic": "unavailable"
    }
  },
  "message": "Chat response generated successfully"
}
```

### Chat implementation rules

1. Maintain a consistent session ID.
2. Preserve relevant conversation context.
3. Retrieve previous messages when necessary.
4. Use Gemini for intent interpretation and response generation.
5. Use Python services for weather, routing, traffic, and risk calculations.
6. Return structured map actions.
7. Never allow Gemini to invent weather measurements or route geometry.
8. If a provider fails, return its actual unavailable status.
9. Optional fields such as `route`, `weather_summary`, and `risk` may be `null`.
10. `map_actions` must always be an array.

## 4.2 Retrieve conversation history

```http
GET /api/chat/history/<session_id>
```

Response:

```json
{
  "success": true,
  "data": {
    "session_id": "session_001",
    "messages": [
      {
        "message_id": "msg_001",
        "role": "user",
        "content": "Check weather in Hyderabad",
        "created_at": "2026-11-28T10:00:00+05:30"
      },
      {
        "message_id": "msg_002",
        "role": "assistant",
        "content": "The current weather is...",
        "created_at": "2026-11-28T10:00:03+05:30"
      }
    ]
  }
}
```

## 4.3 Clear conversation history

```http
DELETE /api/chat/history/<session_id>
```

Response:

```json
{
  "success": true,
  "message": "Conversation history cleared"
}
```

---

# 5. WEATHER API

## 5.1 Current weather

```http
GET /api/weather/current?lat=17.3850&lon=78.4867
```

Response:

```json
{
  "success": true,
  "data": {
    "location": {
      "name": "Hyderabad",
      "latitude": 17.3850,
      "longitude": 78.4867
    },
    "temperature_c": 29,
    "feels_like_c": 31,
    "condition": "Partly cloudy",
    "humidity_percent": 65,
    "wind_speed_kmh": 12,
    "precipitation_mm": 0,
    "visibility_km": 10,
    "observed_at": "2026-11-28T10:00:00+05:30"
  }
}
```

Unavailable measurements must be `null`, not fabricated.

## 5.2 Daily forecast

```http
GET /api/weather/forecast?lat=17.3850&lon=78.4867&days=7
```

Response:

```json
{
  "success": true,
  "data": {
    "location": "Hyderabad",
    "forecast": [
      {
        "date": "2026-11-29",
        "min_temperature_c": 22,
        "max_temperature_c": 30,
        "condition": "Partly cloudy",
        "precipitation_probability": 20,
        "wind_speed_kmh": 14
      }
    ]
  }
}
```

## 5.3 Hourly forecast

```http
GET /api/weather/hourly?lat=17.3850&lon=78.4867&hours=24
```

Response:

```json
{
  "success": true,
  "data": {
    "hourly": [
      {
        "time": "2026-11-28T11:00:00+05:30",
        "temperature_c": 29,
        "precipitation_probability": 10,
        "precipitation_mm": 0,
        "wind_speed_kmh": 12
      }
    ]
  }
}
```

## 5.4 Weather at a selected map location

```http
GET /api/weather/point?lat=17.3850&lon=78.4867
```

Response:

```json
{
  "success": true,
  "data": {
    "latitude": 17.3850,
    "longitude": 78.4867,
    "temperature_c": 29,
    "condition": "Partly cloudy",
    "precipitation_probability": 10,
    "wind_speed_kmh": 12,
    "humidity_percent": 65
  }
}
```

This endpoint is called when the user clicks anywhere on the map.

---

# 6. ROUTE API

## 6.1 Generate route

```http
POST /api/routes/generate
```

Request:

```json
{
  "source": {
    "name": "Hyderabad",
    "latitude": 17.3850,
    "longitude": 78.4867
  },
  "destination": {
    "name": "Vijayawada",
    "latitude": 16.5062,
    "longitude": 80.6480
  },
  "departure_time": "2026-11-29T08:00:00+05:30",
  "alternatives": true
}
```

Response:

```json
{
  "success": true,
  "data": {
    "routes": [
      {
        "route_id": "route_001",
        "distance_km": 275.4,
        "duration_minutes": 285,
        "estimated_arrival": "2026-11-29T12:45:00+05:30",
        "geometry": {
          "type": "LineString",
          "coordinates": [
            [78.4867, 17.3850],
            [79.0, 17.0],
            [80.6480, 16.5062]
          ]
        },
        "is_primary": true
      }
    ]
  }
}
```

### Route requirements

- Use OSRM for route generation.
- Return GeoJSON geometry.
- Include route distance and duration.
- Support alternatives if the routing provider supplies them.
- Generate unique route IDs.
- Never fabricate route geometry.

## 6.2 Weather analysis along a route

```http
POST /api/routes/weather-analysis
```

Request:

```json
{
  "route_id": "route_001",
  "departure_time": "2026-11-29T08:00:00+05:30",
  "coordinates": [
    [78.4867, 17.3850],
    [79.0, 17.0],
    [80.6480, 16.5062]
  ]
}
```

Response:

```json
{
  "success": true,
  "data": {
    "route_id": "route_001",
    "overall_risk": {
      "score": 20,
      "level": "LOW",
      "summary": "Generally favorable weather conditions."
    },
    "segments": [
      {
        "latitude": 17.3850,
        "longitude": 78.4867,
        "estimated_arrival": "2026-11-29T08:00:00+05:30",
        "temperature_c": 28,
        "precipitation_probability": 10,
        "wind_speed_kmh": 12,
        "risk_score": 10,
        "risk_level": "LOW"
      },
      {
        "latitude": 17.0,
        "longitude": 79.0,
        "estimated_arrival": "2026-11-29T10:00:00+05:30",
        "temperature_c": 30,
        "precipitation_probability": 20,
        "wind_speed_kmh": 15,
        "risk_score": 25,
        "risk_level": "MODERATE"
      }
    ]
  }
}
```

### Route analysis requirements

The backend must:

1. Sample coordinates along the route.
2. Estimate arrival time at each sample.
3. Retrieve forecast data for the relevant times.
4. Calculate risk for each segment.
5. Calculate an overall route risk.
6. Return structured results.

Suggested risk classification:

| Score | Level |
|---|---|
| 0–20 | LOW |
| 21–40 | MODERATE |
| 41–70 | HIGH |
| 71–100 | SEVERE |

These are application-level heuristic indicators, not officially validated meteorological warnings.

---

# 7. TRAFFIC API

Traffic is independent of weather.

## 7.1 Traffic flow

```http
GET /api/traffic/flow?lat=17.3850&lon=78.4867
```

Response:

```json
{
  "success": true,
  "data": {
    "available": true,
    "traffic": [
      {
        "latitude": 17.3850,
        "longitude": 78.4867,
        "current_speed_kmh": 35,
        "free_flow_speed_kmh": 60,
        "congestion_level": "MODERATE"
      }
    ]
  }
}
```

## 7.2 Traffic incidents

```http
GET /api/traffic/incidents?lat=17.3850&lon=78.4867&radius_km=10
```

Response:

```json
{
  "success": true,
  "data": {
    "available": true,
    "incidents": [
      {
        "incident_id": "incident_001",
        "type": "ACCIDENT",
        "description": "Reported traffic incident",
        "latitude": 17.3850,
        "longitude": 78.4867,
        "severity": "MODERATE"
      }
    ]
  }
}
```

### Traffic requirements

- Use TomTom where configured.
- If traffic is unavailable, return `available: false`.
- Never fabricate traffic speeds or incidents.
- Traffic failure must not break weather or route functionality.

---

# 8. MAP ACTION PROTOCOL

This is a critical part of WeatherGPT.

The backend returns structured map actions inside chat responses.

The frontend executes them.

Gemini interprets natural-language commands. React executes the structured actions.

## 8.1 Standard structure

```json
{
  "type": "SET_MAP_STYLE",
  "payload": {
    "style": "satellite"
  }
}
```

Every action must contain:

- `type`
- `payload`

## 8.2 Supported actions

### OPEN_MAP

```json
{
  "type": "OPEN_MAP",
  "payload": {}
}
```

### CLOSE_MAP

```json
{
  "type": "CLOSE_MAP",
  "payload": {}
}
```

### SET_MAP_STYLE

```json
{
  "type": "SET_MAP_STYLE",
  "payload": {
    "style": "satellite"
  }
}
```

Allowed styles:

- standard
- satellite
- terrain
- dark

### ACTIVATE_LAYER

```json
{
  "type": "ACTIVATE_LAYER",
  "payload": {
    "layer": "rainfall"
  }
}
```

Allowed layers:

- rainfall
- temperature
- wind
- traffic
- risk

### DEACTIVATE_LAYER

```json
{
  "type": "DEACTIVATE_LAYER",
  "payload": {
    "layer": "rainfall"
  }
}
```

### SHOW_ROUTE

```json
{
  "type": "SHOW_ROUTE",
  "payload": {
    "route_id": "route_001"
  }
}
```

### SHOW_ALTERNATIVE_ROUTE

```json
{
  "type": "SHOW_ALTERNATIVE_ROUTE",
  "payload": {
    "route_id": "route_002"
  }
}
```

### ZOOM_TO_LOCATION

```json
{
  "type": "ZOOM_TO_LOCATION",
  "payload": {
    "latitude": 17.3850,
    "longitude": 78.4867,
    "zoom": 14
  }
}
```

### SHOW_LOCATION_MARKER

```json
{
  "type": "SHOW_LOCATION_MARKER",
  "payload": {
    "latitude": 17.3850,
    "longitude": 78.4867,
    "label": "Selected location"
  }
}
```

### FIT_ROUTE_BOUNDS

```json
{
  "type": "FIT_ROUTE_BOUNDS",
  "payload": {
    "route_id": "route_001"
  }
}
```

## 8.3 Multiple actions

A single chat response may contain multiple actions.

```json
{
  "map_actions": [
    {
      "type": "SET_MAP_STYLE",
      "payload": {
        "style": "dark"
      }
    },
    {
      "type": "ACTIVATE_LAYER",
      "payload": {
        "layer": "rainfall"
      }
    },
    {
      "type": "SHOW_ROUTE",
      "payload": {
        "route_id": "route_001"
      }
    }
  ]
}
```

### Frontend requirements

- Execute actions in received order.
- Validate action types.
- Validate payload fields.
- Ignore unsupported actions safely.
- Handle missing route data.
- Validate coordinates.
- Preserve existing map state unless explicitly changed.
- Do not crash when an action fails.

---

# 9. ALERTS API

## 9.1 Create alert

```http
POST /api/alerts/create
```

Request:

```json
{
  "name": "Heavy Rain Alert",
  "latitude": 17.3850,
  "longitude": 78.4867,
  "alert_type": "RAIN",
  "threshold": 60,
  "enabled": true
}
```

Here, the threshold represents precipitation probability in percent.

Response:

```json
{
  "success": true,
  "data": {
    "alert_id": 1,
    "name": "Heavy Rain Alert",
    "alert_type": "RAIN",
    "threshold": 60,
    "enabled": true
  }
}
```

Supported alert types:

- RAIN
- TEMPERATURE
- WIND
- WEATHER_RISK

Threshold validation must depend on the alert type.

## 9.2 Retrieve alerts

```http
GET /api/alerts
```

Response:

```json
{
  "success": true,
  "data": {
    "alerts": [
      {
        "alert_id": 1,
        "name": "Heavy Rain Alert",
        "alert_type": "RAIN",
        "threshold": 60,
        "enabled": true
      }
    ]
  }
}
```

## 9.3 Update alert

```http
PATCH /api/alerts/1
```

Request:

```json
{
  "enabled": false
}
```

## 9.4 Delete alert

```http
DELETE /api/alerts/1
```

## 9.5 Alert history

```http
GET /api/alerts/history
```

Response:

```json
{
  "success": true,
  "data": {
    "history": [
      {
        "history_id": 1,
        "alert_id": 1,
        "message": "Rainfall threshold exceeded",
        "triggered_at": "2026-11-28T10:00:00+05:30",
        "severity": "HIGH"
      }
    ]
  }
}
```

---

# 10. SAVED LOCATIONS API

## 10.1 Retrieve locations

```http
GET /api/locations
```

## 10.2 Save location

```http
POST /api/locations
```

Request:

```json
{
  "name": "Home",
  "latitude": 17.3850,
  "longitude": 78.4867
}
```

Response:

```json
{
  "success": true,
  "data": {
    "location_id": 1,
    "name": "Home",
    "latitude": 17.3850,
    "longitude": 78.4867
  }
}
```

## 10.3 Delete location

```http
DELETE /api/locations/1
```

Saved locations must persist in MySQL.

---

# 11. HEALTH CHECK API

```http
GET /api/health
```

Response:

```json
{
  "success": true,
  "data": {
    "status": "healthy",
    "database": "connected",
    "gemini": "configured",
    "weather_provider": "available",
    "routing_provider": "available",
    "traffic_provider": "unavailable"
  }
}
```

Provider statuses must reflect actual checks or configuration state.

An API key being present does not prove the provider is operational.

---

# 12. ENVIRONMENT CONFIGURATION

## Backend `.env.example`

```env
FLASK_ENV=development
SECRET_KEY=change-this-secret

DATABASE_URL=mysql+pymysql://user:password@localhost/weathergpt

GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=your_supported_gemini_model

TOMTOM_API_KEY=your_tomtom_api_key

FRONTEND_URL=http://localhost:5173
```

## Frontend `.env.example`

```env
VITE_API_BASE_URL=http://localhost:5000/api
```

Never expose backend secrets in frontend environment variables.

---

# 13. FRONTEND-BACKEND INTEGRATION RULES

## 13.1 Axios client

Create a centralized Axios instance.

```javascript
import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL,
  headers: {
    "Content-Type": "application/json"
  },
  timeout: 15000
});

export default api;
```

## 13.2 API service structure

```text
services/
    api.js
    chatService.js
    weatherService.js
    routeService.js
    trafficService.js
    alertService.js
    locationService.js
```

## 13.3 Shared map state

Recommended structure:

```javascript
{
  isMapVisible: true,
  mapStyle: "standard",
  activeLayers: [],
  selectedLocation: null,
  activeRoute: null,
  alternativeRoutes: [],
  selectedRoute: null
}
```

The map must persist while the user continues chatting.

## 13.4 Conversation state

```javascript
{
  sessionId: "session_001",
  messages: [],
  isLoading: false,
  error: null
}
```

The frontend should generate a session ID when a conversation begins and reuse it for subsequent messages.

---

# 14. ERROR HANDLING

Suggested error codes:

| Code | Description |
|---|---|
| INVALID_REQUEST | Invalid input |
| VALIDATION_ERROR | Validation failed |
| LOCATION_NOT_FOUND | Location not found |
| WEATHER_PROVIDER_UNAVAILABLE | Weather unavailable |
| ROUTING_PROVIDER_UNAVAILABLE | Routing unavailable |
| TRAFFIC_PROVIDER_UNAVAILABLE | Traffic unavailable |
| GEMINI_UNAVAILABLE | Gemini unavailable |
| ROUTE_NOT_FOUND | Route unavailable |
| SESSION_NOT_FOUND | Session not found |
| DATABASE_ERROR | Database error |
| INTERNAL_SERVER_ERROR | Unexpected error |

Example:

```json
{
  "success": false,
  "error": {
    "code": "WEATHER_PROVIDER_UNAVAILABLE",
    "message": "Weather information is temporarily unavailable."
  }
}
```

The frontend must display understandable error messages rather than raw stack traces.

---

# 15. DATA INTEGRITY RULES

These rules are mandatory:

1. Weather data must originate from the configured weather provider.
2. Route geometry must originate from the routing provider.
3. Traffic information must originate from the traffic provider.
4. Gemini must not invent provider measurements.
5. Risk scores must be calculated using deterministic Python logic.
6. Missing information must be represented explicitly.
7. External API failures must not crash the entire application.
8. Coordinates must be validated.
9. Date and time inputs must be validated.
10. API responses must follow documented structures.
11. Map actions must be validated before execution.
12. Provider data should include timestamps or forecast validity information.

Risk scores are application estimates, not official safety warnings.

---

# 16. DEVELOPMENT OWNERSHIP

## Backend developer

Responsible for:

- Flask application.
- Flask Blueprints.
- Gemini integration.
- Weather service.
- Routing service.
- Traffic service.
- Risk calculation.
- MySQL database.
- Alert scheduling.
- API responses.
- Validation.
- Backend tests.

## Frontend developer

Responsible for:

- React application.
- UI/UX.
- Leaflet map.
- Chat interface.
- Map state.
- Map action execution.
- Weather visualizations.
- Route visualization.
- API integration.
- Error handling.
- Responsive design.

## Shared responsibility

Both developers must:

- Follow this API contract.
- Communicate changes.
- Test integration together.
- Avoid modifying each other's assigned directories.

---

# 17. DEVELOPMENT PRIORITIES

### Phase 1: Core integration

- Flask health endpoint.
- React application.
- Axios configuration.
- Chat endpoint.
- Gemini integration.
- Leaflet map initialization.

### Phase 2: Navigation

- Route generation.
- Source and destination markers.
- Route geometry.
- Route visualization.
- Route weather analysis.

### Phase 3: Conversational map controls

- Structured map actions.
- Map style switching.
- Weather layer controls.
- Route zooming.
- Alternative route selection.

### Phase 4: Weather and traffic

- Current weather.
- Daily forecast.
- Hourly forecast.
- Weather visualizations.
- Traffic information.

### Phase 5: Secondary features

- Weather alerts.
- Saved locations.
- Alert history.
- Settings.

Prioritize a working end-to-end route planning experience over unfinished secondary features.

---

# 18. ACCEPTANCE CRITERIA

The application is integration-ready when this complete workflow succeeds:

1. User opens WeatherGPT.
2. Frontend connects to Flask.
3. User requests a route through chat.
4. Frontend sends the request to `/api/chat`.
5. Backend processes it using Gemini.
6. Backend generates a route using OSRM.
7. Backend retrieves weather information.
8. Backend calculates route risk.
9. Backend returns a structured response.
10. Frontend displays the AI response.
11. Frontend draws the route on Leaflet.
12. Frontend displays weather and risk information.
13. User asks to show rainfall.
14. Backend returns an `ACTIVATE_LAYER` action.
15. Frontend activates the rainfall layer.
16. User asks to switch to satellite.
17. Backend returns a `SET_MAP_STYLE` action.
18. Frontend switches the map style.
19. Route and conversation remain intact.

Traffic provider unavailability must not break this workflow.

---

# FINAL RULE

This document is the single shared API contract for WeatherGPT.

Neither developer should independently change:

- Endpoint names.
- HTTP methods.
- Request fields.
- Response structures.
- Coordinate conventions.
- Map action names.
- Map action payloads.

Any changes must be communicated and reflected in this document.

Build the backend and frontend independently, but integrate them against this contract.

The primary objective is a functional conversational weather-aware navigation application, not a collection of disconnected dashboard screens.