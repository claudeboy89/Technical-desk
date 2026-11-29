import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RadarScanRequest(BaseModel):
    # The Odds API's own sport keys, e.g. "soccer_epl", "basketball_nba".
    sport_key: str
    # The Odds API's own bookmaker slugs. Defaults to the international
    # books the user identified as running the same platform vendors
    # (Kambi/Playtech/etc.) as some Colombian operators — see the project
    # conversation, not a claim this code verifies on its own.
    bookmakers: list[str] = Field(
        default_factory=lambda: ["betsson", "unibet_uk", "coral", "ladbrokes_uk"]
    )


class RadarAlertRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sport_key: str
    competition: str
    home_team: str
    away_team: str
    starts_at: datetime
    legs: list[dict]
    implied_probability_sum: float
    roi_percent: float
    detected_at: datetime


class RadarScanResult(BaseModel):
    events_checked: int
    alerts_found: list[RadarAlertRead]
