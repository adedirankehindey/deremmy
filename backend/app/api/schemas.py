from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class IncidentIn(BaseModel):
    reported_by: Optional[UUID] = None
    source_type: str = Field(default="user")
    partner_org_id: Optional[UUID] = None
    incident_type: str
    severity: int = Field(ge=1, le=5)
    direction: Optional[str] = None
    description: Optional[str] = None
    event_time: datetime
    latitude: float
    longitude: float
    gps_accuracy_m: Optional[float] = None


class ScoreRouteRequest(BaseModel):
    route_id: UUID
    departure_time: datetime
