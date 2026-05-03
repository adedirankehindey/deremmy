# Web-Based Travel Risk System (Nigeria)

This repository now contains an MVP implementation for a real-time road travel risk intelligence platform.

## Implemented
- Postgres/PostGIS schema and migration SQL.
- Incident ingestion API.
- Incident clustering + confidence recalculation worker.
- `score_route(route_id, departure_time)` endpoint with 10-minute TTL cache.
- PWA MVP screens: A1 (Plan Trip), A2 (Route Options), B1 (Live Trip), C1 (Report Incident).
- Partner data model (portal/API expansion planned for Sprint 2).

## Project Structure
- `backend/migrations/001_init.sql` — core schema.
- `backend/app/main.py` — FastAPI service.
- `backend/app/services/incident_service.py` — ingest + cluster + confidence logic.
- `backend/app/services/risk_service.py` — route scoring + cache.
- `backend/app/workers/clustering_worker.py` — background clustering worker.
- `frontend/index.html` — clickable MVP wireframe.
- `frontend/sw.js` — basic offline cache service worker.

## Run Backend
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# Ensure DATABASE_URL points to Postgres with PostGIS enabled
psql "$DATABASE_URL" -f migrations/001_init.sql
uvicorn app.main:app --reload
```

## Run Worker
```bash
cd backend
python -m app.workers.clustering_worker
```

## Run Frontend (PWA demo)
Serve `frontend/` with any static server.
