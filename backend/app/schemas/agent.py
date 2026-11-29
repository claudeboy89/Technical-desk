import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import AgentStatus


class AgentConfigurationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    poll_interval_seconds: int
    active_days: list[int]
    active_from: str | None
    active_to: str | None
    sport_slugs: list[str]
    market_slugs: list[str]
    max_quote_age_seconds: int


class AgentConfigurationUpdate(BaseModel):
    poll_interval_seconds: int | None = None
    active_days: list[int] | None = None
    active_from: str | None = None
    active_to: str | None = None
    sport_slugs: list[str] | None = None
    market_slugs: list[str] | None = None
    max_quote_age_seconds: int | None = None


class AgentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    operator_id: uuid.UUID
    status: AgentStatus
    last_run_at: datetime | None
    last_success_at: datetime | None
    last_error: str | None
    consecutive_errors: int
    configuration: AgentConfigurationRead | None
    # Computed, not stored: the operator's own rate limit always wins over
    # a faster configured interval (section 4) — surfaced here so the UI
    # can tell the user when and why their setting was clamped.
    effective_poll_interval_seconds: int
    poll_interval_clamped: bool


class AgentStatusUpdate(BaseModel):
    status: AgentStatus
