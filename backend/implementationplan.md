# WeatherGPT
# Backend Implementation Plan

**Project:** WeatherGPT: Smart Weather & Navigation Assistant Agent  
**Backend:** Python + Flask  
**Database:** MySQL  
**AI Provider:** Google Gemini  
**Weather Provider:** Open-Meteo  
**Routing Provider:** OSRM  
**Traffic Provider:** TomTom  
**Development Environment:** Existing Python virtual environment named `hack`

---

# 1. PROJECT OVERVIEW

## 1.1 Product Understanding

WeatherGPT is an AI-powered weather and navigation assistant that helps users make informed travel decisions using weather forecasts, route information, and traffic conditions.

Users interact with the application through a conversational interface.

Example:

"Can I travel from Hyderabad to Vijayawada tomorrow at 8 AM?"

The application should:

1. Understand the user's request.
2. Identify the source and destination.
3. Extract the departure date and time.
4. Resolve place names into geographic coordinates.
5. Generate a driving route.
6. Retrieve weather forecasts along the route.
7. Estimate arrival times at sampled route locations.
8. Analyze weather conditions.
9. Retrieve traffic information when available.
10. Calculate a deterministic route risk score.
11. Generate a natural-language explanation.
12. Return structured map actions to the frontend.

The frontend displays the route, weather information, traffic information, and risk analysis on an interactive map.

The user can continue interacting with the assistant without losing the active map state.

## 1.2 Primary Backend Objectives

The backend must:

- Provide REST APIs to the React frontend.
- Process conversational requests.
- Integrate Google Gemini.
- Retrieve actual weather information.
- Generate actual routes.
- Analyze weather along routes.
- Calculate deterministic weather risk.
- Retrieve traffic information when available.
- Generate structured map actions.
- Persist chat history in MySQL.
- Manage weather alerts.
- Execute scheduled alert checks.
- Manage saved locations.
- Handle external service failures.
- Maintain API contract compatibility.

## 1.3 Development Philosophy

Prioritize:

1. Correctness.
2. Reliability.
3. Modularity.
4. API consistency.
5. Integration readiness.
6. Testability.
7. Performance.

Do not overengineer the application.

This is a hackathon prototype. Build a functional, maintainable system without introducing unnecessary infrastructure.

---

# 2. TECHNOLOGY STACK

Use the following stack throughout the implementation.

| Component | Technology |
|---|---|
| Programming language | Python |
| Backend framework | Flask |
| ORM | Flask-SQLAlchemy |
| Database | MySQL |
| Database driver | PyMySQL |
| AI integration | Google Gemini |
| Gemini SDK | google-genai |
| Weather API | Open-Meteo |
| Routing API | OSRM |
| Traffic API | TomTom |
| HTTP client | requests |
| Environment management | python-dotenv |
| Data validation | Pydantic |
| Background scheduling | APScheduler |
| Database migrations | Flask-Migrate |
| Testing | pytest |
| API testing | Flask test client |

## 2.1 Important Technology Rules

- Use Flask, not FastAPI.
- Use MySQL, not SQLite, for the application database.
- Use Flask-SQLAlchemy for database operations.
- Use the official Google Gemini SDK.
- Use Open-Meteo for actual weather information.
- Use OSRM for actual route generation.
- Use TomTom when traffic credentials are configured.
- Use APScheduler for periodic alert evaluation.
- Use pytest for automated tests.

### Critical distinction

OmniRoute is the development environment used to generate and modify code.

It is NOT part of the WeatherGPT runtime architecture.

Do not integrate:

- OmniRoute.
- OpenRouter.
- An additional AI gateway.

Google Gemini is the application's runtime AI provider.

---

# 3. PYTHON ENVIRONMENT MANAGEMENT

## 3.1 Existing Environment

The project already has a Python virtual environment named:

`hack`

Expected repository structure:

```text
WeatherGPT/
│
├── hack/
├── backend/
├── frontend/
├── docs/
└── implementationplan.md
```

## 3.2 Mandatory Environment Rules

Use the existing `hack` environment for all backend development.

Do not:

- Create another virtual environment.
- Create `.venv`.
- Install dependencies globally.
- Switch to another Python interpreter.
- Reinstall Python unnecessarily.
- Modify the environment without checking existing packages.

## 3.3 Activation

Windows PowerShell:

```powershell
.\hack\Scripts\Activate.ps1
```

If the current directory is `backend/`:

```powershell
..\hack\Scripts\Activate.ps1
```

Verify:

```powershell
python --version

python -c "import sys; print(sys.executable)"

python -m pip --version
```

All commands must use the interpreter inside `hack`.

## 3.4 Dependency Installation

From the repository root:

```powershell
python -m pip install -r backend/requirements.txt
```

From the backend directory:

```powershell
python -m pip install -r requirements.txt
```

If dependencies are missing, update `requirements.txt` and install them using the same environment.

Do not install packages globally.

---

# 4. REPOSITORY STRUCTURE

Implement the following backend architecture.

```text
WeatherGPT/
│
├── implementationplan.md
│
├── backend/
│   │
│   ├── implementationplan.md
│   ├── requirements.txt
│   ├── .env
│   ├── .env.example
│   ├── .gitignore
│   ├── run.py
│   ├── README.md
│   │
│   ├── app/
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── extensions.py
│   │   │
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── chat.py
│   │   │   ├── alert.py
│   │   │   └── saved_location.py
│   │   │
│   │   ├── routes/
│   │   │   ├── __init__.py
│   │   │   ├── health.py
│   │   │   ├── chat.py
│   │   │   ├── weather.py
│   │   │   ├── routing.py
│   │   │   ├── traffic.py
│   │   │   ├── alerts.py
│   │   │   └── locations.py
│   │   │
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── gemini_service.py
│   │   │   ├── chat_service.py
│   │   │   ├── weather_service.py
│   │   │   ├── geocoding_service.py
│   │   │   ├── routing_service.py
│   │   │   ├── traffic_service.py
│   │   │   ├── risk_service.py
│   │   │   └── map_action_service.py
│   │   │
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── chat_schema.py
│   │   │   ├── weather_schema.py
│   │   │   ├── route_schema.py
│   │   │   ├── alert_schema.py
│   │   │   └── location_schema.py
│   │   │
│   │   ├── utils/
│   │   │   ├── __init__.py
│   │   │   ├── response.py
│   │   │   ├── validators.py
│   │   │   ├── datetime_utils.py
│   │   │   ├── exceptions.py
│   │   │   └── logging_config.py
│   │   │
│   │   └── scheduler/
│   │       ├── __init__.py
│   │       └── alert_scheduler.py
│   │
│   ├── migrations/
│   │
│   └── tests/
│       ├── conftest.py
│       ├── test_health.py
│       ├── test_chat.py
│       ├── test_weather.py
│       ├── test_routing.py
│       ├── test_traffic.py
│       ├── test_risk.py
│       ├── test_alerts.py
│       └── test_locations.py
│
├── frontend/
│
└── docs/
    ├── API_CONTRACT.md
    ├── BACKEND_IMPLEMENTATION_PLAN.md
    ├── BACKEND_PROGRESS.md
    ├── FRONTEND_IMPLEMENTATION_PLAN.md
    └── FRONTEND_PROGRESS.md
```

The structure may be adjusted when necessary, but maintain separation between routes, services, models, schemas, and utilities.

Do not create unnecessary files merely to follow the tree literally.

---

# 5. ARCHITECTURAL DESIGN

## 5.1 High-Level Architecture

```text
                    REACT FRONTEND
                          |
                          |
                     HTTP Requests
                          |
                          v
                    FLASK API LAYER
                          |
                          v
                  REQUEST VALIDATION
                          |
                          v
                  APPLICATION SERVICES
                          |
          +---------------+----------------+
          |               |                |
          v               v                v
      GEMINI           WEATHER           ROUTING
      SERVICE          SERVICE           SERVICE
          |               |                |
          v               v                v
      Google API       Open-Meteo         OSRM
          |               |                |
          +---------------+----------------+
                          |
                          v
                    CHAT ORCHESTRATOR
                          |
             +------------+------------+
             |            |            |
             v            v            v
          TRAFFIC       RISK        MAP ACTION
          SERVICE       ENGINE       SERVICE
             |            |
             v            |
          TomTom         |
             |            |
             +------------+
                          |
                          v
                  RESPONSE GENERATION
                          |
                          v
                    FLASK API RESPONSE
                          |
                          v
                    REACT FRONTEND
```

## 5.2 Layer Responsibilities

### API Layer

Responsible for:

- Receiving HTTP requests.
- Validating request structure.
- Calling application services.
- Returning standardized responses.
- Handling expected errors.

Route handlers must remain lightweight.

Do not place large business-logic implementations inside Flask route functions.

### Service Layer

Responsible for:

- External API communication.
- Business logic.
- Data transformation.
- Weather calculations.
- Route analysis.
- AI orchestration.
- Map action generation.

Services should be reusable across different API endpoints.

### Model Layer

Responsible for:

- Database tables.
- Relationships.
- Constraints.
- Persistent data.

### Schema Layer

Responsible for:

- Input validation.
- Data type validation.
- Required fields.
- Range validation.
- Structured data conversion.

### Scheduler Layer

Responsible for:

- Periodic weather checks.
- Alert evaluation.
- Alert history persistence.
- Background execution.

---

# 6. APPLICATION CONFIGURATION

## 6.1 Environment Variables

Create:

`backend/.env.example`

```env
FLASK_ENV=development

SECRET_KEY=replace_with_secure_random_secret

DATABASE_URL=mysql+pymysql://user:password@localhost/weathergpt

GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=your_supported_gemini_model

TOMTOM_API_KEY=your_tomtom_api_key

FRONTEND_URL=http://localhost:5173

WEATHER_CACHE_TTL=600
TRAFFIC_CACHE_TTL=120

ALERT_CHECK_INTERVAL=300

REQUEST_TIMEOUT=15

LOG_LEVEL=INFO
```

Values are configurable examples, not guaranteed provider defaults.

## 6.2 Configuration Module

Implement centralized configuration.

Responsibilities:

- Load environment variables.
- Configure Flask.
- Configure MySQL.
- Configure Gemini.
- Configure provider credentials.
- Configure cache durations.
- Configure scheduler interval.
- Configure logging.

Never scatter environment-variable reads throughout the application.

## 6.3 Secrets Management

Never:

- Hardcode API keys.
- Commit `.env`.
- Return secrets through APIs.
- Log complete credentials.
- Place Gemini or TomTom credentials in frontend environment variables.

Track `.env.example`, not `.env`.

---

# 7. FLASK APPLICATION FOUNDATION

## 7.1 Application Factory

Implement:

`app/__init__.py`

Use the Flask application factory pattern.

Responsibilities:

1. Create Flask application.
2. Load configuration.
3. Initialize extensions.
4. Register blueprints.
5. Register error handlers.
6. Configure CORS.
7. Initialize application logging.
8. Return configured application.

Avoid circular imports.

## 7.2 Extensions

Create:

`app/extensions.py`

Centralize extension initialization.

Required extensions:

- SQLAlchemy.
- Flask-Migrate.
- Flask-CORS.

Initialize extensions with the application factory.

## 7.3 Blueprints

Use separate blueprints for:

- Health.
- Chat.
- Weather.
- Routing.
- Traffic.
- Alerts.
- Saved locations.

All endpoints must use the `/api` prefix specified in the API contract.

## 7.4 Application Entry Point

Create:

`run.py`

Responsibilities:

- Create the Flask application.
- Start the development server.
- Support local development.

Do not put business logic in `run.py`.

---

# 8. DATABASE ARCHITECTURE

Use MySQL and Flask-SQLAlchemy.

## 8.1 Database Name

`weathergpt`

## 8.2 Database Models

Implement these models:

1. ChatSession
2. ChatMessage
3. WeatherAlert
4. AlertHistory
5. SavedLocation

## 8.3 ChatSession Table

Table: `chat_sessions`

| Column | Type | Constraints |
|---|---|---|
| id | BIGINT | Primary key |
| session_id | VARCHAR(100) | Unique, not null |
| created_at | DATETIME | Not null |
| updated_at | DATETIME | Not null |

Purpose:

- Identify individual conversations.
- Group messages.
- Track session activity.

## 8.4 ChatMessage Table

Table: `chat_messages`

| Column | Type | Constraints |
|---|---|---|
| id | BIGINT | Primary key |
| session_id | BIGINT | Foreign key |
| role | VARCHAR(20) | Not null |
| content | TEXT | Not null |
| intent | VARCHAR(100) | Nullable |
| created_at | DATETIME | Not null |

Supported roles:

- user
- assistant

Requirements:

- Every message belongs to a session.
- Maintain chronological ordering.
- Support retrieving session history.
- Support deleting conversation history.
- Add an index on session ID and creation timestamp.

## 8.5 WeatherAlert Table

Table: `weather_alerts`

| Column | Type | Constraints |
|---|---|---|
| id | BIGINT | Primary key |
| name | VARCHAR(100) | Not null |
| latitude | FLOAT | Not null |
| longitude | FLOAT | Not null |
| alert_type | VARCHAR(30) | Not null |
| threshold | FLOAT | Not null |
| enabled | BOOLEAN | Default true |
| created_at | DATETIME | Not null |
| updated_at | DATETIME | Not null |

Supported types:

- RAIN
- TEMPERATURE
- WIND
- WEATHER_RISK

Validate thresholds according to the selected alert type.

## 8.6 AlertHistory Table

Table: `alert_history`

| Column | Type | Constraints |
|---|---|---|
| id | BIGINT | Primary key |
| alert_id | BIGINT | Foreign key |
| message | TEXT | Not null |
| observed_value | FLOAT | Nullable |
| triggered_at | DATETIME | Not null |

Requirements:

- Persist alert trigger events.
- Associate each event with its alert.
- Support retrieving alert history.
- Avoid repeatedly recording the same continuously active condition.
- Preserve historical records when an alert is disabled or deleted according to the chosen deletion strategy.

## 8.7 SavedLocation Table

Table: `saved_locations`

| Column | Type | Constraints |
|---|---|---|
| id | BIGINT | Primary key |
| name | VARCHAR(100) | Not null |
| latitude | FLOAT | Not null |
| longitude | FLOAT | Not null |
| created_at | DATETIME | Not null |

Requirements:

- Save locations.
- Retrieve locations.
- Delete locations.
- Validate coordinates.
- Prevent accidental duplicates.

## 8.8 Database Rules

- Use SQLAlchemy models.
- Use migrations.
- Define relationships.
- Define foreign keys.
- Add useful indexes.
- Use transactions for related database changes.
- Avoid SQL string concatenation.
- Handle database connection errors.
- Do not create tables on every application startup.

Do not introduce unnecessary user authentication or ownership tables unless approved as a separate feature.

---

# 9. API DESIGN STANDARDS

The complete endpoint contract is defined in:

`docs/API_CONTRACT.md`

This document is authoritative.

Do not independently redesign the API.

## 9.1 Base URL

```text
http://localhost:5000/api
```

## 9.2 Standard Success Response

```json
{
  "success": true,
  "data": {},
  "message": "Request completed successfully"
}
```

## 9.3 Standard Error Response

```json
{
  "success": false,
  "error": {
    "code": "INVALID_REQUEST",
    "message": "Invalid request parameters"
  }
}
```

## 9.4 HTTP Status Codes

| Status | Meaning |
|---|---|
| 200 | Successful request |
| 201 | Resource created |
| 400 | Invalid request |
| 404 | Resource not found |
| 422 | Validation error |
| 500 | Internal server error |
| 502 | External provider failure |
| 503 | Required service unavailable |

Use meaningful status codes consistently.

## 9.5 Standard Units

| Data | Unit |
|---|---|
| Temperature | Celsius |
| Wind speed | km/h |
| Precipitation | mm |
| Distance | km |
| Duration | Minutes |
| Coordinates | Decimal degrees |
| Risk score | 0–100 |

## 9.6 Date and Time

- Date: `YYYY-MM-DD`
- Time: `HH:MM`
- Timestamp: ISO 8601 with timezone.

Use timezone-aware datetime objects internally.

Do not silently interpret ambiguous dates or times.

---

# 10. COMPLETE API ENDPOINT MAPPING

Implement all endpoints in the shared API contract.

| Module | Method | Endpoint |
|---|---|---|
| Health | GET | `/api/health` |
| Chat | POST | `/api/chat` |
| Chat history | GET | `/api/chat/history/<session_id>` |
| Chat clear | DELETE | `/api/chat/history/<session_id>` |
| Current weather | GET | `/api/weather/current` |
| Forecast | GET | `/api/weather/forecast` |
| Hourly weather | GET | `/api/weather/hourly` |
| Point weather | GET | `/api/weather/point` |
| Generate route | POST | `/api/routes/generate` |
| Route weather analysis | POST | `/api/routes/weather-analysis` |
| Traffic flow | GET | `/api/traffic/flow` |
| Traffic incidents | GET | `/api/traffic/incidents` |
| Create alert | POST | `/api/alerts/create` |
| List alerts | GET | `/api/alerts` |
| Update alert | PATCH | `/api/alerts/<alert_id>` |
| Delete alert | DELETE | `/api/alerts/<alert_id>` |
| Alert history | GET | `/api/alerts/history` |
| List locations | GET | `/api/locations` |
| Create location | POST | `/api/locations` |
| Delete location | DELETE | `/api/locations/<location_id>` |

Every endpoint must:

- Validate input.
- Call the appropriate service.
- Return the contract response.
- Handle failures.
- Have appropriate automated tests.

A route returning HTTP 200 does not mean its functionality is complete.

---

# 11. GEMINI AI INTEGRATION

This is one of the most important backend components.

## 11.1 SDK

Use:

`google-genai`

Do not use the OpenAI SDK for this integration.

## 11.2 Gemini Service

Create:

`app/services/gemini_service.py`

Responsibilities:

- Initialize Gemini client.
- Load model configuration.
- Send prompts.
- Extract structured responses.
- Validate generated JSON.
- Handle API errors.
- Handle timeouts.
- Handle malformed output.
- Manage prompt construction.

Keep Gemini-specific logic inside this service.

## 11.3 Supported Intents

Implement intent classification for:

| Intent | Description |
|---|---|
| WEATHER_QUERY | Current weather or forecast |
| ROUTE_QUERY | Generate a route |
| ROUTE_WEATHER_ANALYSIS | Analyze weather along a route |
| TRAFFIC_QUERY | Retrieve traffic information |
| MAP_CONTROL | Control map settings or layers |
| ALTERNATIVE_ROUTE | Request another route |
| ALERT_CREATE | Create a weather alert |
| GENERAL_QUESTION | General weather or application question |

Intent names must remain consistent with the API contract.

## 11.4 Structured Intent Output

Gemini should return structured JSON.

Example:

```json
{
  "intent": "ROUTE_QUERY",
  "source": "Hyderabad",
  "destination": "Vijayawada",
  "departure_time": "2026-11-29T08:00:00+05:30",
  "requires_weather_analysis": true,
  "requires_traffic": true
}
```

Validate the output before executing any operation.

Do not blindly trust generated JSON.

If structured output is invalid:

1. Attempt controlled parsing or correction.
2. Retry within a configured limit if appropriate.
3. Return a controlled error or clarification request if validation still fails.

Never execute arbitrary instructions from Gemini.

## 11.5 System Prompt Requirements

Create a controlled system prompt that instructs Gemini to:

- Act as a weather and navigation assistant.
- Identify the user's intent.
- Extract locations and time references.
- Return structured data when requested.
- Avoid inventing measurements.
- Avoid inventing route geometry.
- Avoid inventing traffic conditions.
- Avoid generating risk scores.
- Ask for clarification when required information is ambiguous.
- Keep user-facing explanations concise and useful.

Do not put business logic inside the system prompt.

Python services must perform actual calculations.

## 11.6 Two-Stage AI Workflow

Use a two-stage workflow.

### Stage 1: Intent Extraction

User message goes to Gemini.

Gemini identifies:

- Intent.
- Source.
- Destination.
- Date.
- Time.
- Requested weather operation.
- Requested map action.

### Stage 2: Response Generation

Python retrieves actual data.

Gemini receives verified results and produces a natural-language explanation.

Example:

```text
User Request
     |
     v
Gemini Intent Extraction
     |
     v
Validated Structured Intent
     |
     v
Python Service Execution
     |
     v
Verified Weather / Route / Traffic Data
     |
     v
Python Risk Calculation
     |
     v
Gemini Response Generation
     |
     v
Final API Response
```

This separation prevents fabricated measurements.

## 11.7 Gemini Failure Handling

Handle:

- Invalid API key.
- Model unavailable.
- Request timeout.
- Rate limits.
- Malformed JSON.
- Empty response.
- Unexpected response format.

Do not crash the entire Flask application if Gemini is unavailable.

Independent weather, routing, traffic, and saved-location APIs should continue functioning.

---

# 12. CHAT ORCHESTRATION ENGINE

Create:

`app/services/chat_service.py`

This service coordinates the complete conversational workflow.

## 12.1 Responsibilities

- Accept user messages.
- Validate session information.
- Retrieve relevant conversation history.
- Call Gemini for intent extraction.
- Validate structured intent.
- Execute the relevant service.
- Retrieve actual provider data.
- Calculate route risk when required.
- Generate map actions.
- Generate the final explanation.
- Persist messages.
- Return the standardized response.

## 12.2 Route Query Workflow

Example request:

"Can I travel from Hyderabad to Vijayawada tomorrow at 8 AM?"

Processing:

1. Receive chat message.
2. Retrieve session context.
3. Ask Gemini to extract route intent.
4. Validate source, destination, and departure time.
5. Geocode source and destination.
6. Generate route using OSRM.
7. Sample route geometry.
8. Retrieve forecasts at sample points.
9. Estimate arrival time at each sample point.
10. Calculate route weather risk.
11. Retrieve traffic information if available.
12. Generate structured map actions.
13. Ask Gemini to explain verified results.
14. Store conversation messages.
15. Return the API response.

If required information is ambiguous, request clarification.

Do not guess a departure time or location.

## 12.3 Weather Query Workflow

Example:

"What is the weather like tomorrow?"

Processing:

1. Determine the location from explicit input or available context.
2. Identify the requested forecast period.
3. Retrieve actual weather data.
4. Normalize provider values.
5. Generate a concise explanation.
6. Return weather summary.

If location is missing and cannot be resolved from context, ask the user to provide it.

## 12.4 Map Control Workflow

Example requests:

- Show rainfall.
- Switch to satellite.
- Show traffic.
- Zoom into destination.
- Hide wind layer.
- Fit the route on the map.

Processing:

1. Identify MAP_CONTROL intent.
2. Extract action and parameters.
3. Validate action.
4. Generate supported map action.
5. Return it in `map_actions`.

Do not generate arbitrary JavaScript or frontend code.

## 12.5 Conversation Context

Use MySQL chat history.

Include only relevant recent messages when sending context to Gemini.

Implement:

- Message history limits.
- Context truncation.
- Session validation.
- Safe handling of empty sessions.

Do not send unlimited conversation history.

Do not assume the model automatically remembers prior requests.

## 12.6 Chat Persistence

Persist:

- User message.
- Assistant response.
- Session ID.
- Intent.
- Timestamp.

Use transactions where appropriate.

---

# 13. GEOCODING SERVICE

Create:

`app/services/geocoding_service.py`

## 13.1 Purpose

Convert place names into geographic coordinates.

Required output:

```json
{
  "name": "Example Location",
  "latitude": 17.385,
  "longitude": 78.4867
}
```

## 13.2 Requirements

- Use a suitable geocoding provider.
- Keep provider implementation separate.
- Validate coordinates.
- Handle ambiguous location results.
- Handle missing results.
- Normalize names.
- Support direct coordinates without unnecessary geocoding.

Do not assume OSRM is a general-purpose place-name geocoder.

## 13.3 Provider Selection

Select a geocoding provider based on:

- Availability.
- API usage limits.
- Attribution requirements.
- Reliability.
- Ease of integration.

Document the selected provider.

If credentials are required, add the appropriate environment variable to `.env.example`.

Do not fabricate coordinates when geocoding fails.

---

# 14. WEATHER SERVICE

Create:

`app/services/weather_service.py`

Provider: Open-Meteo.

## 14.1 Required Operations

Implement:

1. Current weather.
2. Daily forecast.
3. Hourly forecast.
4. Weather at a specific coordinate.
5. Weather retrieval for route analysis.

## 14.2 Current Weather

Endpoint:

`GET /api/weather/current`

Expected data may include:

- Location.
- Temperature.
- Feels-like temperature.
- Weather condition.
- Humidity.
- Wind speed.
- Precipitation.
- Visibility.
- Observation timestamp.

Map provider fields into the API contract.

## 14.3 Daily Forecast

Endpoint:

`GET /api/weather/forecast`

Support:

- Latitude.
- Longitude.
- Requested forecast duration.

Return normalized daily forecast information.

## 14.4 Hourly Forecast

Endpoint:

`GET /api/weather/hourly`

Support:

- Latitude.
- Longitude.
- Requested number of hours.

Return normalized hourly weather information.

## 14.5 Point Weather

Endpoint:

`GET /api/weather/point`

Purpose:

Allow the frontend to request weather for any clicked map coordinate.

Return actual weather data for that point.

## 14.6 Weather Normalization

Normalize provider output into consistent internal structures.

Maintain:

- Temperature in Celsius.
- Wind in km/h.
- Precipitation in mm.
- Humidity in percent.
- Precipitation probability in percent where provided.

Do not assume missing values are zero.

Use null for unavailable values.

## 14.7 Weather Condition Mapping

Map provider weather codes to readable descriptions.

Keep the mapping in a dedicated utility or service function.

Do not rely on Gemini to interpret raw numeric weather codes.

## 14.8 Weather Caching

Implement simple caching to avoid repeated provider requests.

Suggested initial TTL:

- Current weather: 5–10 minutes.
- Hourly forecast: 10 minutes.
- Daily forecast: 15–30 minutes.
- Point weather: 5–10 minutes.

Make TTL configurable.

Cache keys must include relevant request parameters such as coordinates and forecast duration.

Do not allow stale data to be represented as live observations.

## 14.9 Weather Overlay Data

Open-Meteo forecast responses are not automatically raster map tiles.

The backend should expose structured weather data suitable for frontend visualization.

Possible rendering data:

- GeoJSON.
- Sampled points.
- Grid cells.
- Weather values associated with route segments.

Do not fabricate decorative weather overlays.

Do not label forecast visualizations as live radar.

---

# 15. ROUTING SERVICE

Create:

`app/services/routing_service.py`

Provider: OSRM.

## 15.1 Route Generation

Endpoint:

`POST /api/routes/generate`

Accept:

- Source coordinates.
- Destination coordinates.
- Departure time.
- Alternative route preference.

## 15.2 Processing

1. Validate coordinates.
2. Build OSRM request.
3. Call routing provider.
4. Parse route response.
5. Extract route geometry.
6. Extract distance.
7. Extract duration.
8. Process alternatives.
9. Generate route identifiers.
10. Normalize response.

## 15.3 Route Output

Return:

- Route ID.
- Source.
- Destination.
- Distance in km.
- Duration in minutes.
- Estimated arrival time.
- GeoJSON geometry.
- Primary route indicator.

## 15.4 Alternative Routes

Support alternatives where the routing provider allows them.

Do not promise multiple routes when the provider returns only one.

Return the available alternatives.

## 15.5 Route Geometry

GeoJSON LineString coordinates must be:

```text
[longitude, latitude]
```

Do not convert them into Leaflet's coordinate order in the backend response.

The frontend handles Leaflet conversion.

## 15.6 Route Failures

Handle:

- No route found.
- Invalid coordinates.
- Provider timeout.
- Provider unavailable.
- Invalid provider response.

Do not fabricate route geometry.

---

# 16. ROUTE GEOMETRY PROCESSING

The risk engine must not request weather for every route coordinate.

Implement route sampling.

## 16.1 Sampling Objective

Reduce the number of weather requests while preserving meaningful route coverage.

## 16.2 Sampling Strategy

1. Receive route coordinates.
2. Calculate cumulative distance along the route.
3. Select sample locations at configurable distance intervals.
4. Preserve the starting point.
5. Preserve the destination.
6. Remove unnecessary duplicate samples.
7. Return ordered sample points.

Use a reasonable initial sampling interval, such as 20–30 km, and make it configurable.

Adapt sampling when the route is short.

Do not sample so densely that provider limits are unnecessarily consumed.

## 16.3 Distance Calculation

Use an appropriate geographic distance calculation such as the Haversine formula.

The implementation must be tested for:

- Identical coordinates.
- Short distances.
- Long distances.
- Invalid coordinates.

---

# 17. ARRIVAL TIME ESTIMATION

Weather analysis must consider when the vehicle is expected to reach each sampled route point.

## 17.1 Required Inputs

- Route geometry.
- Route distance.
- Estimated route duration.
- Departure timestamp.
- Sampled route coordinates.

## 17.2 Processing

For every sampled point:

1. Determine its cumulative distance from the route start.
2. Calculate its distance fraction.
3. Estimate travel time to that point.
4. Add travel time to the departure timestamp.
5. Retrieve the forecast for the estimated arrival time.

Initial approximation:

```text
distance_fraction =
    distance_from_start / total_route_distance

estimated_travel_time =
    total_route_duration * distance_fraction

estimated_arrival =
    departure_time + estimated_travel_time
```

This is an approximation, not a live vehicle trajectory.

If detailed route duration information is available, use it to improve estimation.

## 17.3 Timezone Handling

- Parse ISO 8601 timestamps.
- Preserve timezone information.
- Avoid naive datetime calculations.
- Match forecast timestamps carefully.
- Handle forecasts that do not cover the requested arrival time.

If the forecast is unavailable for an estimated arrival time, mark that sample as unavailable.

Do not silently substitute unrelated forecast data.

---

# 18. ROUTE WEATHER ANALYSIS

Create a dedicated route weather analysis workflow using:

- `routing_service.py`
- `weather_service.py`
- `risk_service.py`

Endpoint:

`POST /api/routes/weather-analysis`

## 18.1 Workflow

```text
Route Geometry
      |
      v
Route Sampling
      |
      v
Cumulative Distance
      |
      v
Estimated Arrival Times
      |
      v
Forecast Retrieval
      |
      v
Segment Weather Data
      |
      v
Risk Calculation
      |
      v
Overall Route Risk
      |
      v
API Response
```

## 18.2 Segment Data

Each analyzed segment should contain:

- Latitude.
- Longitude.
- Estimated arrival time.
- Temperature.
- Precipitation.
- Precipitation probability.
- Wind speed.
- Weather condition.
- Risk score.
- Risk level.
- Data availability.

## 18.3 API Response

Follow the exact structure in `docs/API_CONTRACT.md`.

Include:

- Route identifier.
- Overall risk score.
- Overall risk level.
- Summary.
- Risk factors.
- Segment-level analysis.

Do not add incompatible fields without coordinating with the frontend developer.

---

# 19. DETERMINISTIC WEATHER RISK ENGINE

Create:

`app/services/risk_service.py`

This is a critical backend component.

Gemini must never calculate or invent the numerical risk score.

All risk calculations must be implemented in Python.

## 19.1 Risk Factors

Consider:

1. Precipitation probability.
2. Precipitation intensity.
3. Wind speed.
4. Temperature extremes.
5. Severe weather indicators where reliable data is available.

## 19.2 Risk Scoring

Create a deterministic scoring model with a final score from 0 to 100.

Use configurable factor weights.

Initial proposed weights:

| Factor | Weight |
|---|---:|
| Precipitation | 35% |
| Wind | 25% |
| Temperature | 15% |
| Severe weather indicators | 25% |

These are prototype weights, not scientifically validated safety coefficients.

Normalize each factor to a score between 0 and 100.

Calculate:

```text
risk_score =
    precipitation_score * 0.35
    + wind_score * 0.25
    + temperature_score * 0.15
    + severe_weather_score * 0.25
```

If a factor is unavailable:

- Do not treat it as zero risk.
- Mark it unavailable.
- Recalculate using available factors with appropriately normalized weights.
- Return a data completeness indicator.
- If insufficient data exists, return an unavailable risk result rather than a misleading score.

Document all thresholds and formulas.

## 19.3 Risk Levels

Use the following bands:

| Score | Level |
|---|---|
| 0–20 | LOW |
| 21–40 | MODERATE |
| 41–70 | HIGH |
| 71–100 | SEVERE |

Use these thresholds consistently across segment and route-level calculations.

## 19.4 Route-Level Aggregation

Do not simply average all segment scores without considering route coverage.

Implement a documented aggregation method.

The route-level result should consider:

- Segment risk scores.
- Segment distance or coverage.
- High-risk sections.
- Data completeness.

A reasonable prototype approach is a distance-weighted mean combined with a capped contribution from the highest-risk segment.

Document the exact formula and test it.

Do not allow an isolated low-risk segment to hide a significant high-risk portion of the route.

## 19.5 Risk Explanations

Return meaningful factors, for example:

- High precipitation probability.
- Strong wind conditions.
- Extreme temperature.
- Severe weather indicator.

Explanations must be based on actual provider data.

## 19.6 Important Limitations

Every risk result must be treated as a prototype estimate.

Do not claim:

- Official road safety certification.
- Guaranteed travel safety.
- Official meteorological warnings.
- Perfect route prediction.

---

# 20. TRAFFIC SERVICE

Create:

`app/services/traffic_service.py`

Provider: TomTom.

## 20.1 Required Endpoints

- `GET /api/traffic/flow`
- `GET /api/traffic/incidents`

## 20.2 Traffic Flow

Retrieve available traffic flow information.

Normalize relevant values, including:

- Current speed.
- Free-flow speed.
- Travel time.
- Free-flow travel time.
- Congestion indication.

Only return fields supported by the actual provider response.

## 20.3 Traffic Incidents

Retrieve incidents within a requested radius.

Normalize:

- Incident type.
- Description.
- Severity.
- Location.
- Start time.
- End time, if available.

Do not invent missing incident information.

## 20.4 Traffic Availability

When TomTom credentials are missing or the provider is unavailable:

Return a controlled response indicating:

```json
{
  "available": false,
  "message": "Traffic service is currently unavailable"
}
```

The complete response must still follow the standard API envelope.

## 20.5 Failure Isolation

Traffic failure must not stop:

- Weather retrieval.
- Route generation.
- Route weather analysis.
- Chat history.
- Saved locations.

Traffic is optional.

---

# 21. MAP ACTION GENERATION

Create:

`app/services/map_action_service.py`

The backend returns structured map actions.

The frontend executes them.

The backend must never attempt to control the browser directly.

## 21.1 Supported Actions

Implement only the following action types from the API contract:

| Action | Purpose |
|---|---|
| OPEN_MAP | Open map interface |
| CLOSE_MAP | Close map interface |
| SET_MAP_STYLE | Change base map |
| ACTIVATE_LAYER | Enable map layer |
| DEACTIVATE_LAYER | Disable map layer |
| SHOW_ROUTE | Display route |
| SHOW_ALTERNATIVE_ROUTE | Display alternative route |
| ZOOM_TO_LOCATION | Zoom into location |
| SHOW_LOCATION_MARKER | Display marker |
| FIT_ROUTE_BOUNDS | Fit route within viewport |

## 21.2 Supported Map Styles

- standard
- satellite
- terrain
- dark

## 21.3 Supported Layers

- rainfall
- temperature
- wind
- traffic
- risk

## 21.4 Action Structure

```json
{
  "type": "ACTIVATE_LAYER",
  "payload": {
    "layer": "rainfall"
  }
}
```

## 21.5 Action Validation

Validate:

- Action type.
- Payload structure.
- Supported map style.
- Supported layer.
- Required coordinates.
- Route identifiers.

Reject or safely ignore unsupported actions.

Never return arbitrary executable instructions.

## 21.6 Multiple Actions

Support multiple actions in one response.

Example:

```json
[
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
    "type": "ACTIVATE_LAYER",
    "payload": {
      "layer": "rainfall"
    }
  },
  {
    "type": "FIT_ROUTE_BOUNDS",
    "payload": {
      "route_id": "route_001"
    }
  }
]
```

The frontend must execute these in order.

The backend must ensure that every action follows the contract.

---

# 22. WEATHER ALERT MANAGEMENT

Implement:

`app/routes/alerts.py`

Create:

`app/services/alert_service.py`

Add the service module if required by the existing project structure.

## 22.1 Supported Alert Types

- RAIN
- TEMPERATURE
- WIND
- WEATHER_RISK

## 22.2 Create Alert

Endpoint:

`POST /api/alerts/create`

Required fields:

- Name.
- Latitude.
- Longitude.
- Alert type.
- Threshold.
- Enabled status.

Validate each field.

## 22.3 List Alerts

Endpoint:

`GET /api/alerts`

Return saved alert configurations.

## 22.4 Update Alert

Endpoint:

`PATCH /api/alerts/<alert_id>`

Support updating enabled status and other contract-approved fields.

## 22.5 Delete Alert

Endpoint:

`DELETE /api/alerts/<alert_id>`

Handle nonexistent IDs.

Preserve alert history according to the chosen deletion strategy.

## 22.6 Alert History

Endpoint:

`GET /api/alerts/history`

Return previously triggered events.

Support sensible ordering and pagination if the contract permits it.

---

# 23. BACKGROUND ALERT SCHEDULER

Use APScheduler.

Create:

`app/scheduler/alert_scheduler.py`

## 23.1 Purpose

Periodically evaluate enabled weather alerts.

## 23.2 Execution Workflow

```text
Scheduler
    |
    v
Retrieve Enabled Alerts
    |
    v
Retrieve Weather Data
    |
    v
Evaluate Threshold
    |
    v
Check Previous Alert State
    |
    v
Detect New Trigger
    |
    v
Persist Alert History
    |
    v
Wait Until Next Run
```

## 23.3 Requirements

- Configurable polling interval.
- Retrieve only enabled alerts.
- Reuse weather service.
- Handle provider failures.
- Prevent duplicate trigger records.
- Log execution results.
- Avoid blocking API requests.

## 23.4 Duplicate Prevention

Do not create a new history entry every time the same condition is checked while it remains active.

Implement a simple state or deduplication mechanism.

A new trigger should be recorded when:

- A condition becomes active.
- A condition becomes active again after clearing, according to the configured reset logic.

## 23.5 Scheduler Lifecycle

Do not start multiple schedulers accidentally.

Account for:

- Flask development reloader.
- Multiple application workers.
- Repeated application factory calls.

For a multi-worker production deployment, use a dedicated scheduler process or another single-instance scheduling strategy.

## 23.6 Important Limitation

This system uses periodic polling.

Do not advertise it as continuous real-time monitoring.

---

# 24. SAVED LOCATIONS

Implement:

`app/routes/locations.py`

Use the `SavedLocation` model.

## 24.1 Create Location

`POST /api/locations`

Validate:

- Name.
- Latitude.
- Longitude.

## 24.2 List Locations

`GET /api/locations`

Return all saved locations.

## 24.3 Delete Location

`DELETE /api/locations/<location_id>`

Handle missing records.

## 24.4 Requirements

- Persist records in MySQL.
- Validate coordinates.
- Prevent accidental duplicates.
- Use consistent responses.
- Avoid unnecessary external API calls.

---

# 25. VALIDATION AND ERROR HANDLING

Create reusable utilities.

## 25.1 Coordinate Validation

Latitude:

```text
-90 <= latitude <= 90
```

Longitude:

```text
-180 <= longitude <= 180
```

Reject invalid coordinates.

## 25.2 Date and Time Validation

- Validate ISO 8601 timestamps.
- Preserve timezone offsets.
- Reject malformed timestamps.
- Reject unsupported forecast requests.
- Handle past and future times according to provider availability.

## 25.3 Request Validation

Validate:

- Required fields.
- Data types.
- String lengths.
- Numeric ranges.
- Enumerated values.
- Nested objects.
- Arrays.
- JSON structure.

## 25.4 Error Categories

Create reusable application exceptions for:

- Validation errors.
- Resource not found.
- Database errors.
- Gemini errors.
- Weather provider errors.
- Routing provider errors.
- Traffic provider errors.
- Internal application errors.

## 25.5 Error Response Rules

Every error must follow the API contract.

Never expose:

- Python stack traces.
- Database passwords.
- API keys.
- Internal filesystem paths.
- Raw sensitive configuration.

Log technical details internally.

Return useful messages externally.

---

# 26. EXTERNAL API COMMUNICATION

All external HTTP communication must be controlled.

## 26.1 General Requirements

- Set request timeouts.
- Handle connection failures.
- Handle HTTP error statuses.
- Validate provider response structure.
- Handle malformed JSON.
- Respect provider rate limits.
- Avoid unnecessary repeated requests.

## 26.2 Retry Strategy

Use limited retries for transient failures where appropriate.

Do not retry indefinitely.

Avoid retrying invalid requests or authentication failures.

Use backoff for rate limits and temporary provider failures.

## 26.3 Provider Isolation

Each provider must have its own service module.

Do not place all external HTTP requests inside one giant service.

Keep provider-specific response parsing separate from application-level response formatting.

---

# 27. HEALTH MONITORING

Implement:

`GET /api/health`

Report service status for:

- Database.
- Gemini.
- Weather.
- Routing.
- Traffic.

Possible states:

- available
- unavailable
- degraded
- configured
- not_configured

The exact response must follow the API contract.

Do not report a service as available merely because its API key exists.

Perform meaningful checks without creating expensive requests on every health call.

---

# 28. LOGGING AND MONITORING

Create:

`app/utils/logging_config.py`

Use Python's standard logging module.

Log:

- Application startup.
- API errors.
- Provider failures.
- Gemini failures.
- Database failures.
- Scheduler execution.
- Alert triggers.
- Unexpected exceptions.

Use appropriate log levels:

- DEBUG
- INFO
- WARNING
- ERROR
- CRITICAL

Do not log API keys or unnecessary sensitive user information.

Keep logs useful for debugging.

---

# 29. SECURITY REQUIREMENTS

Implement basic application security.

## 29.1 Input Security

- Validate all request inputs.
- Validate nested JSON.
- Enforce numeric boundaries.
- Limit request payload size.
- Handle malformed JSON.

## 29.2 Database Security

- Use SQLAlchemy parameterized operations.
- Avoid string-concatenated SQL.
- Use transactions.
- Validate database input.

## 29.3 Secret Security

- Store credentials in environment variables.
- Never expose keys to the frontend.
- Never commit `.env`.
- Never print credentials.

## 29.4 API Security

- Configure CORS for the intended frontend origin.
- Do not expose debug tracebacks in production.
- Validate all map action payloads.
- Do not execute arbitrary AI-generated instructions.

Do not introduce authentication unless it is explicitly approved as a separate feature or added to the API contract.

---

# 30. PERFORMANCE OPTIMIZATION

Optimize the backend without introducing unnecessary infrastructure.

## 30.1 Weather Requests

- Use caching.
- Avoid repeated requests for identical coordinates and forecast periods.
- Reuse weather results during route analysis.
- Limit route sampling density.

## 30.2 Gemini Requests

- Keep prompts focused.
- Limit conversation history.
- Use structured outputs.
- Avoid calling Gemini for deterministic calculations.
- Avoid unnecessary second-stage calls for simple operations.

## 30.3 Database

- Add indexes.
- Avoid unnecessary queries.
- Use transactions appropriately.
- Avoid N+1 queries.
- Retrieve only necessary records.

## 30.4 Route Analysis

- Sample route coordinates.
- Avoid weather requests for every geometry point.
- Reuse data when multiple sampled points are effectively identical.
- Keep response sizes reasonable.

Do not add Redis, Celery, or distributed infrastructure unless a genuine requirement emerges.

---

# 31. TESTING STRATEGY

Use pytest.

All tests must execute through the existing `hack` environment.

## 31.1 Test Structure

```text
backend/tests/
│
├── conftest.py
├── test_health.py
├── test_chat.py
├── test_weather.py
├── test_routing.py
├── test_traffic.py
├── test_risk.py
├── test_alerts.py
└── test_locations.py
```

## 31.2 Unit Tests

Test individual functions.

Examples:

- Coordinate validation.
- Datetime parsing.
- Haversine distance.
- Route sampling.
- Arrival time estimation.
- Risk scoring.
- Map action validation.
- Weather normalization.

## 31.3 Service Tests

Test:

- Gemini response parsing.
- Open-Meteo response parsing.
- OSRM response parsing.
- TomTom response parsing.
- Chat orchestration.

Mock external providers.

## 31.4 API Tests

Test every endpoint.

Verify:

- HTTP status.
- Response structure.
- Required fields.
- Error handling.
- Validation.
- Database persistence.

## 31.5 Database Tests

Test:

- Session creation.
- Message persistence.
- Alert creation.
- Alert updates.
- Alert deletion.
- Alert history.
- Saved locations.
- Foreign-key relationships.

Use a dedicated test database or isolated test configuration.

Do not run destructive tests against the development database.

## 31.6 Edge Cases

Test:

- Invalid coordinates.
- Missing parameters.
- Invalid date.
- Invalid time.
- Empty messages.
- Unknown sessions.
- Gemini timeout.
- Gemini malformed JSON.
- Weather provider unavailable.
- OSRM unavailable.
- TomTom credentials missing.
- Database unavailable.
- Missing forecast data.
- Invalid alert thresholds.
- Nonexistent alert IDs.
- Duplicate alert triggers.
- Unsupported map actions.

## 31.7 Testing Rules

- Tests must not require live external APIs.
- Mock external services.
- Do not skip failing tests silently.
- Do not weaken assertions merely to make tests pass.
- Report test results accurately.

---

# 32. FRONTEND INTEGRATION REQUIREMENTS

The backend and frontend developers work independently.

The frontend integration source of truth is:

`docs/API_CONTRACT.md`

## 32.1 Integration Rules

- Match request structures.
- Match response structures.
- Match field names.
- Match units.
- Match map action types.
- Match error formats.
- Preserve GeoJSON coordinate order.
- Support null optional fields.
- Return provider availability information.

## 32.2 Chat Integration

The frontend expects:

- Session ID.
- Message ID.
- Assistant reply.
- Intent.
- Route information where applicable.
- Weather summary where applicable.
- Risk information where applicable.
- Map actions.
- Provider status.

## 32.3 Map Integration

The frontend executes map actions.

The backend returns validated action descriptions.

Never return executable frontend code.

## 32.4 Independent Development

The backend developer must not modify frontend files.

The frontend developer must not modify backend files.

Both developers must coordinate changes to the API contract.

---

# 33. DEPLOYMENT PREPARATION

Prepare the backend for deployment without overcomplicating the hackathon implementation.

Requirements:

- Environment-based configuration.
- Production-safe Flask settings.
- Debug mode disabled in production.
- Proper secret management.
- Database migration instructions.
- External provider configuration.
- Logging configuration.
- Clear startup instructions.

Use an appropriate production WSGI server if deploying.

Do not rely on Flask's development server for production.

Document scheduler deployment separately so multiple web workers do not start duplicate schedulers.

---

# 34. BACKEND README

Create:

`backend/README.md`

Include:

1. Project description.
2. Backend architecture.
3. Prerequisites.
4. Existing Python environment instructions.
5. Dependency installation.
6. MySQL configuration.
7. Environment variables.
8. Database creation.
9. Migration commands.
10. Flask startup.
11. API endpoints.
12. External API requirements.
13. Running tests.
14. Scheduler configuration.
15. Known limitations.

## 34.1 Expected Setup

From repository root:

```powershell
.\hack\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install -r backend/requirements.txt
```

Change directory:

```powershell
cd backend
```

Configure `.env`.

Create the MySQL database.

Run the actual migration commands.

Start the Flask application.

Document the exact commands that work with the implemented project.

---

# 35. IMPLEMENTATION PHASES

Implement the backend in the following order.

Do not implement everything in one uncontrolled operation.

## PHASE 0: Repository Inspection and Planning

Tasks:

1. Inspect repository.
2. Read root implementation plan.
3. Read this backend implementation plan.
4. Read `docs/API_CONTRACT.md`.
5. Inspect requirements.
6. Verify `hack` environment.
7. Verify Python interpreter.
8. Inspect MySQL availability.
9. Inspect existing backend code.
10. Identify external API requirements.
11. Map endpoints to modules.
12. Identify implementation risks.

Create:

- `docs/BACKEND_IMPLEMENTATION_PLAN.md`
- `docs/BACKEND_PROGRESS.md`

Do not modify application code.

Present findings and wait for approval.

## PHASE 1: Flask Foundation

Implement:

- Application factory.
- Configuration.
- Extensions.
- Blueprints.
- Error handling.
- Response utilities.
- CORS.
- Health endpoint.
- Logging foundation.

Test Flask startup and health endpoint.

## PHASE 2: MySQL and Models

Implement:

- Database connection.
- SQLAlchemy models.
- Relationships.
- Constraints.
- Migrations.
- Database test setup.

Test all model operations.

## PHASE 3: Weather Integration

Implement:

- Open-Meteo client.
- Current weather.
- Daily forecast.
- Hourly forecast.
- Point weather.
- Normalization.
- Caching.
- Error handling.

Implement all weather endpoints.

## PHASE 4: Geocoding and Routing

Implement:

- Geocoding provider.
- Coordinate validation.
- OSRM integration.
- Route geometry parsing.
- Distance and duration.
- Alternative routes.
- Estimated arrival.

Implement route generation endpoint.

## PHASE 5: Route Sampling and Risk Engine

Implement:

- Route coordinate extraction.
- Distance calculation.
- Route sampling.
- Arrival time estimation.
- Forecast matching.
- Segment weather analysis.
- Deterministic risk calculation.
- Overall route risk aggregation.

Implement route weather analysis endpoint.

## PHASE 6: Traffic Integration

Implement:

- TomTom configuration.
- Traffic flow retrieval.
- Incident retrieval.
- Response normalization.
- Provider status.
- Failure fallback.

Implement both traffic endpoints.

## PHASE 7: Gemini and Chat Orchestration

Implement:

- Gemini client.
- System prompt.
- Structured intent extraction.
- Intent validation.
- Chat orchestration.
- Weather question handling.
- Route question handling.
- Map control handling.
- Response generation.
- Chat persistence.
- Chat history endpoints.

Implement all chat endpoints.

## PHASE 8: Map Actions

Implement:

- Supported action definitions.
- Action payload validation.
- Intent-to-action mapping.
- Multiple action responses.
- Route-related actions.
- Weather layer actions.

Verify every action against the API contract.

## PHASE 9: Alerts and Scheduler

Implement:

- Alert creation.
- Alert listing.
- Alert update.
- Alert deletion.
- Alert history.
- APScheduler integration.
- Threshold evaluation.
- Duplicate trigger prevention.
- Scheduler lifecycle handling.

Implement all alert endpoints.

## PHASE 10: Saved Locations

Implement:

- Location creation.
- Location listing.
- Location deletion.
- Validation.
- Duplicate prevention.

Implement all location endpoints.

## PHASE 11: Integration and Testing

Verify:

- Every API endpoint.
- Database persistence.
- Gemini.
- Weather.
- Geocoding.
- Routing.
- Risk engine.
- Traffic.
- Map actions.
- Alerts.
- Scheduler.
- Saved locations.
- Error handling.
- Frontend compatibility.

Run the complete test suite.

Fix all critical issues.

## PHASE 12: Documentation and Final Verification

Complete:

- Backend README.
- Environment example.
- Dependency verification.
- Migration instructions.
- API verification.
- Test report.
- Known limitations.
- Final progress report.

Do not claim completion until the definition-of-done checklist is satisfied.

---

# 36. PHASE COMPLETION REPORT

After every phase, update:

`docs/BACKEND_PROGRESS.md`

Use this structure:

```markdown
# Backend Progress

## Phase 0: Repository Inspection
Status: Completed / In Progress / Blocked

### Work Completed
- Item 1
- Item 2

### Files Created
- File paths

### Files Modified
- File paths

### Tests
- Tests executed
- Results

### Issues
- Known issues

### Remaining Work
- Remaining tasks

### Next Phase
- Phase number and name
```

Do not mark a phase complete if required tests are failing.

---

# 37. DEFINITION OF DONE

The backend is complete only when all applicable requirements below are satisfied.

## Application

- [ ] Flask application starts.
- [ ] Application factory works.
- [ ] Blueprints are registered.
- [ ] CORS is configured.
- [ ] Centralized error handling works.
- [ ] Health endpoint works.

## Environment

- [ ] Existing `hack` environment is used.
- [ ] No second virtual environment was created.
- [ ] Dependencies are installed in `hack`.
- [ ] `.env.example` exists.
- [ ] Secrets are excluded from Git.

## Database

- [ ] MySQL connection works.
- [ ] Models are implemented.
- [ ] Relationships work.
- [ ] Migrations work.
- [ ] CRUD operations work.

## AI

- [ ] Gemini integration works.
- [ ] Structured intent extraction works.
- [ ] Invalid AI output is handled.
- [ ] Chat orchestration works.
- [ ] Gemini does not invent measurements.
- [ ] Chat history persists.

## Weather

- [ ] Current weather works.
- [ ] Daily forecast works.
- [ ] Hourly forecast works.
- [ ] Point weather works.
- [ ] Weather normalization works.
- [ ] Weather caching works.
- [ ] Provider failures are handled.

## Routing

- [ ] Geocoding works.
- [ ] OSRM integration works.
- [ ] Route geometry is valid.
- [ ] Distance and duration are normalized.
- [ ] Alternative routes work where available.

## Risk Analysis

- [ ] Route sampling works.
- [ ] Arrival time estimation works.
- [ ] Forecast matching works.
- [ ] Segment risk calculation works.
- [ ] Overall risk aggregation works.
- [ ] Missing weather data is handled.
- [ ] Risk outputs are labelled as estimates.

## Traffic

- [ ] Traffic flow works when configured.
- [ ] Traffic incidents work when configured.
- [ ] Missing credentials are handled.
- [ ] Traffic failure does not break other features.

## Map Actions

- [ ] Supported action types are implemented.
- [ ] Payloads are validated.
- [ ] Multiple actions work.
- [ ] Responses follow the API contract.

## Alerts

- [ ] Alert creation works.
- [ ] Alert listing works.
- [ ] Alert updates work.
- [ ] Alert deletion works.
- [ ] Alert history works.
- [ ] Scheduler executes correctly.
- [ ] Duplicate trigger prevention works.

## Saved Locations

- [ ] Location creation works.
- [ ] Location listing works.
- [ ] Location deletion works.
- [ ] Validation works.

## Quality

- [ ] Unit tests pass.
- [ ] Service tests pass.
- [ ] API tests pass.
- [ ] Database tests pass.
- [ ] Integration tests pass.
- [ ] README is complete.
- [ ] Frontend integration is verified.
- [ ] No secrets are committed.

---

# 38. NON-NEGOTIABLE DEVELOPMENT RULES

1. Follow this document and the shared API contract.
2. Use the existing `hack` virtual environment.
3. Never create another environment without approval.
4. Never install dependencies globally.
5. Do not modify frontend files.
6. Do not modify the API contract without coordination.
7. Do not fabricate external data.
8. Do not use Gemini for deterministic calculations.
9. Do not place business logic inside route handlers.
10. Do not create giant monolithic Python files.
11. Do not introduce unnecessary dependencies.
12. Do not add authentication without approval.
13. Do not claim incomplete functionality is complete.
14. Do not silently skip tests.
15. Update progress after every phase.
16. Report blockers honestly.
17. Wait for approval before starting each subsequent phase.

---

# 39. FINAL INSTRUCTIONS TO THE IMPLEMENTATION AGENT

You are responsible for delivering a working backend, not merely generating files that look architecturally impressive.

Before implementation:

- Understand the product.
- Understand the API contract.
- Understand the database.
- Understand the service dependencies.
- Verify the existing Python environment.

During implementation:

- Work incrementally.
- Preserve existing working code.
- Write modular code.
- Validate external data.
- Test every major feature.
- Maintain frontend compatibility.

After implementation:

- Verify the complete API.
- Run the test suite.
- Document setup instructions.
- Update progress.
- Report known limitations.

**START WITH PHASE 0 ONLY.**

Do not write application code during Phase 0.

Inspect the repository, verify the existing `hack` environment, review the shared API contract, and produce the backend implementation plan.

Present the findings and wait for explicit approval before proceeding to Phase 1.

**Primary objective: Build a reliable, modular, testable Flask backend that integrates with the independently developed React frontend and delivers the complete WeatherGPT functionality.**