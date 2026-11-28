# Backend Implementation Plan — WeatherGPT

**Project:** WeatherGPT: Smart Weather & Navigation Assistant  
**Source of Truth:** [`docs/API_CONTRACT.md`](./API_CONTRACT.md) and [`backend/implementationplan.md`](../backend/implementationplan.md)  
**Target Stack:** Python 3.14 + Flask 3.1 + Flask-SQLAlchemy + MySQL (PyMySQL) + Google Gemini (`google-genai`) + Open-Meteo + OSRM + TomTom + APScheduler + pytest

---

## 1. Phase 0 Inspection Findings

### 1.1 Environment & Installed Packages
- **Virtual Environment:** `backend/hack/` (Python `3.14.6`)
- **Installed Packages Verified in `hack`:**
  - `Flask 3.1.3`, `flask-cors 5.0.1`, `Flask-SQLAlchemy 3.1.1`, `SQLAlchemy 2.1.9`, `PyMySQL 1.2.4`, `cryptography 50.0.2`
  - `google-genai 3.6.1`, `pydantic 2.14.4`, `python-dotenv 1.2.4`
  - `requests 2.34.2`, `httpx 0.29.0`, `APScheduler 3.11.3`
  - `pytest 9.2.0`, `pytest-mock 3.17.0`
- **Gap Identified:** `Flask-Migrate` (and `alembic`) is specified in [`backend/implementationplan.md`](../backend/implementationplan.md) for database migrations, and is not currently installed in `backend/hack/` or listed in `backend/reqs.txt`.
- **Dependency File Name:** Currently `backend/reqs.txt` exists; we will align with `backend/requirements.txt` (or keep `backend/reqs.txt` synchronized) before Phase 2 migrations.

### 1.2 Database Availability
- TCP connectivity check to `localhost:3306` succeeded (`TcpTestSucceeded: True`), confirming a MySQL-compatible server is listening locally.
- Database credentials, `weathergpt` schema creation, and `DATABASE_URL` in `backend/.env` need confirmation/setup in Phase 1–2.

### 1.3 Existing Backend & Frontend State
- **Existing `backend/` files:** `backend/reqs.txt`, `backend/test.py` (empty), `backend/implementationplan.md`, `backend/hack/` (venv). No Flask app files exist yet.
- **Completed `frontend/` integration points verified:**
  - Base URL: `http://localhost:5000/api` with 15,000 ms client timeout (`frontend/src/config/environment.js`).
  - Frontend expects `{ success: true, data: ... }` and `{ success: false, error: { code, message } }`.
  - `useChat.js` reads `data.route`, `data.alternative_routes` (optional, enables `SHOW_ALTERNATIVE_ROUTE`), `data.weather_summary`, `data.risk`, `data.map_actions`, `data.reply`, and `data.message_id`.
  - `AlertsPage.jsx` validates thresholds as: `RAIN` / `WEATHER_RISK` in `[0, 100]`, `WIND >= 0`, `TEMPERATURE` in `[-100, 100]`.
  - `MapView.jsx` uses `lat`/`lon` for `/api/weather/point`, `/api/traffic/flow`, and `/api/traffic/incidents`, and GeoJSON `[lon, lat]` for routes.

### 1.4 External Providers & Risks
| Provider | Purpose | Auth Required | Failure / Latency Risk | Mitigation |
|---|---|---|---|---|
| Google Gemini (`google-genai`) | Intent extraction & natural-language reply | `GEMINI_API_KEY`, `GEMINI_MODEL` | Slow responses (>15s frontend timeout) or invalid JSON | Strict JSON schema output, bounded timeouts, safe fallback error `GEMINI_UNAVAILABLE` |
| Open-Meteo (+ Geocoding) | Current, hourly, daily weather & geocoding | None (public API) | Rate limits / transient timeouts | TTL cache (`WEATHER_CACHE_TTL`), explicit unavailable errors, never fabricate values |
| OSRM | Driving routes & GeoJSON geometry | None (public demo server or configured URL) | Public demo latency / availability | Bounded timeout, explicit `ROUTING_PROVIDER_UNAVAILABLE` |
| TomTom | Traffic flow & incidents | `TOMTOM_API_KEY` (optional) | Missing key or quota exceeded | Graceful `available: false`; never block chat, weather, or routing |

---

## 2. Planned Backend Architecture (`backend/`)

```text
backend/
├── .env.example
├── requirements.txt
├── run.py
├── README.md
├── app/
│   ├── __init__.py            # Application factory, CORS, error handlers, logging
│   ├── config.py              # Centralized config & env loading
│   ├── extensions.py          # SQLAlchemy, Migrate, CORS, APScheduler handles
│   ├── models/
│   │   ├── chat.py            # ChatSession, ChatMessage
│   │   ├── alert.py           # WeatherAlert, AlertHistory
│   │   └── saved_location.py  # SavedLocation
│   ├── routes/
│   │   ├── health.py          # GET /api/health
│   │   ├── chat.py            # POST /api/chat, GET/DELETE /api/chat/history/<session_id>
│   │   ├── weather.py         # GET /api/weather/{current,forecast,hourly,point}
│   │   ├── routing.py         # POST /api/routes/{generate,weather-analysis}
│   │   ├── traffic.py         # GET /api/traffic/{flow,incidents}
│   │   ├── alerts.py          # CRUD /api/alerts*, GET /api/alerts/history
│   │   └── locations.py       # GET/POST /api/locations, DELETE /api/locations/<id>
│   ├── services/
│   │   ├── gemini_service.py
│   │   ├── chat_service.py
│   │   ├── geocoding_service.py
│   │   ├── weather_service.py
│   │   ├── routing_service.py
│   │   ├── risk_service.py
│   │   ├── traffic_service.py
│   │   └── map_action_service.py
│   ├── schemas/
│   │   └── ...                # Pydantic request/response validation
│   ├── utils/
│   │   ├── response.py
│   │   ├── validators.py
│   │   ├── datetime_utils.py
│   │   ├── exceptions.py
│   │   └── logging_config.py
│   └── scheduler/
│       └── alert_scheduler.py
├── migrations/
└── tests/
```

---

## 3. Endpoint-to-Module Mapping

| Endpoint | Method | Blueprint / Route Module | Primary Services |
|---|---|---|---|
| `/api/health` | GET | `routes/health.py` | DB ping + Gemini config + provider checks |
| `/api/chat` | POST | `routes/chat.py` | `chat_service`, `gemini_service`, `geocoding_service`, `routing_service`, `weather_service`, `risk_service`, `traffic_service`, `map_action_service` |
| `/api/chat/history/<session_id>` | GET, DELETE | `routes/chat.py` | `chat_service`, `ChatSession`, `ChatMessage` |
| `/api/weather/current` | GET | `routes/weather.py` | `weather_service`, `geocoding_service` (reverse/name) |
| `/api/weather/forecast` | GET | `routes/weather.py` | `weather_service` |
| `/api/weather/hourly` | GET | `routes/weather.py` | `weather_service` |
| `/api/weather/point` | GET | `routes/weather.py` | `weather_service` |
| `/api/routes/generate` | POST | `routes/routing.py` | `routing_service` |
| `/api/routes/weather-analysis` | POST | `routes/routing.py` | `weather_service`, `risk_service` |
| `/api/traffic/flow` | GET | `routes/traffic.py` | `traffic_service` |
| `/api/traffic/incidents` | GET | `routes/traffic.py` | `traffic_service` |
| `/api/alerts/create` | POST | `routes/alerts.py` | `WeatherAlert` |
| `/api/alerts` | GET | `routes/alerts.py` | `WeatherAlert` |
| `/api/alerts/<alert_id>` | PATCH, DELETE | `routes/alerts.py` | `WeatherAlert` |
| `/api/alerts/history` | GET | `routes/alerts.py` | `AlertHistory` |
| `/api/locations` | GET, POST | `routes/locations.py` | `SavedLocation` |
| `/api/locations/<location_id>` | DELETE | `routes/locations.py` | `SavedLocation` |

---

## 4. Phased Delivery Plan

- **Phase 0:** Repository inspection & planning (current phase)
- **Phase 1:** Flask foundation (`config.py`, `extensions.py`, app factory, error handlers, CORS, logging, `/api/health`, `.env.example`, startup tests)
- **Phase 2:** MySQL connection, SQLAlchemy models, Flask-Migrate migrations, model & DB tests
- **Phase 3:** Open-Meteo weather client, caching, normalization, and all 4 weather endpoints
- **Phase 4:** Geocoding + OSRM routing service + `/api/routes/generate`
- **Phase 5:** Route geometry sampling, arrival time estimation, deterministic risk engine, `/api/routes/weather-analysis`
- **Phase 6:** TomTom traffic flow & incidents with graceful unavailable fallback
- **Phase 7:** Google Gemini client (`google-genai`), structured intent extraction, chat orchestrator, chat persistence & history endpoints
- **Phase 8:** Map Action Protocol generation & validation
- **Phase 9:** Weather alerts CRUD + APScheduler periodic evaluator + alert history & deduplication
- **Phase 10:** Saved locations CRUD + duplicate/coordinate validation
- **Phase 11–12:** Full integration verification against frontend & API contract, README, and final test suite
