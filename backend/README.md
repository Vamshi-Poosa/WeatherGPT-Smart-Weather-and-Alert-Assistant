# WeatherGPT Backend

Flask + MySQL + Google Gemini backend for **WeatherGPT: Smart Weather & Navigation Assistant**, implementing [`docs/API_CONTRACT.md`](../docs/API_CONTRACT.md).

## Architecture Overview

- **Flask App Factory:** `app/__init__.py`
- **Configuration & Extensions:** `app/config.py`, `app/extensions.py`
- **Database Models (MySQL / Flask-SQLAlchemy / Flask-Migrate):**
  - `app/models/chat.py` (`ChatSession`, `ChatMessage`)
  - `app/models/alert.py` (`WeatherAlert`, `AlertHistory`)
  - `app/models/saved_location.py` (`SavedLocation`)
- **API Blueprints (`/api`):**
  - `app/routes/health.py` — `GET /api/health`
  - `app/routes/auth.py` — `POST /api/auth/{register,login,logout}`, `GET /api/auth/me`
  - `app/routes/chat.py` — `POST /api/chat`, `GET/DELETE /api/chat/history/<session_id>`
  - `app/routes/weather.py` — `GET /api/weather/{current,forecast,hourly,point}`
  - `app/routes/routing.py` — `POST /api/routes/{generate,weather-analysis}`
  - `app/routes/traffic.py` — `GET /api/traffic/{flow,incidents}`
  - `app/routes/alerts.py` — `POST /api/alerts/create`, `GET/PATCH/DELETE /api/alerts*`, `GET /api/alerts/history`
  - `app/routes/locations.py` — `GET/POST /api/locations`, `DELETE /api/locations/<location_id>`
- **Services & Scheduler:**
  - `app/services/gemini_service.py` (Google `google-genai` two-stage intent + grounded response)
  - `app/services/chat_service.py` (Conversation orchestration & MySQL persistence)
  - `app/services/geocoding_service.py` (Open-Meteo Geocoding + Nominatim reverse lookup)
  - `app/services/weather_service.py` (Open-Meteo weather + WMO mapping + TTL cache)
  - `app/services/routing_service.py` (OSRM GeoJSON routing + alternatives)
  - `app/services/risk_service.py` (Haversine route sampling, ETA estimation, deterministic 0–100 risk engine)
  - `app/services/traffic_service.py` (TomTom integration with graceful `available: false` fallback)
  - `app/services/map_action_service.py` (Validated Map Action Protocol builder)
  - `app/scheduler/alert_scheduler.py` (APScheduler periodic evaluator with deduplication)

## Setup Instructions

1. **Activate the existing `hack` virtual environment** (from `backend/`):
   ```powershell
   .\hack\Scripts\Activate.ps1
   ```
2. **Install dependencies (if needed):**
   ```powershell
   python -m pip install -r requirements.txt
   ```
3. **Configure environment variables:**
   Copy `.env.example` to `.env` and set your MySQL `DATABASE_URL`, `GEMINI_API_KEY`, `GEMINI_MODEL`, and optional `TOMTOM_API_KEY`.
4. **Apply MySQL database migrations:**
   ```powershell
   $env:FLASK_APP = "run:app"
   flask db upgrade
   ```
5. **Run the development server:**
   ```powershell
   python run.py
   ```
   The API listens on `http://localhost:5000/api`.

## Running Tests

From the repository root or `backend/`:
```powershell
.\hack\Scripts\python.exe -m pytest -v
```
