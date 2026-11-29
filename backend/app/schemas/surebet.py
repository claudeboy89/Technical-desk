import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import MatchPhase, SurebetStatus


class SurebetLeg(BaseModel):
    operator_id: uuid.UUID
    operator_name: str
    selection: str
    odds: float
    quote_id: uuid.UUID
    fetched_at: datetime


class SurebetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_id: uuid.UUID
    sport_slug: str
    market_slug: str
    match_phase: MatchPhase
    legs: list[dict]
    implied_probability_sum: float
    roi_percent: float
    status: SurebetStatus
    detected_at: datetime
    max_quote_age_seconds: int
