from fastapi import FastAPI, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.api.schemas import IncidentIn, ScoreRouteRequest
from app.services.incident_service import ingest_incident
from app.services.risk_service import score_route

app = FastAPI(title="Travel Risk API")


@app.get('/health')
def health():
    return {"ok": True}


@app.post('/incidents')
def create_incident(payload: IncidentIn, db: Session = Depends(get_db)):
    incident_id = ingest_incident(db, payload)
    return {"incident_report_id": incident_id}


@app.post('/routes/score')
def score(payload: ScoreRouteRequest, db: Session = Depends(get_db)):
    result = score_route(db, str(payload.route_id), payload.departure_time)
    return result
