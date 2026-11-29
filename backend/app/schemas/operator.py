import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import ConnectorType, OperatorStatus


class OperatorBase(BaseModel):
    name: str
    country: str | None = None
    jurisdiction: str | None = None
    connector_type: ConnectorType = ConnectorType.SIMULATED
    available_sports: list[str] = []
    available_markets: list[str] = []
    max_poll_frequency_seconds: int = 60
    rate_limit_notes: str | None = None
    config: dict = {}


class OperatorCreate(OperatorBase):
    slug: str | None = None


class OperatorUpdate(BaseModel):
    name: str | None = None
    country: str | None = None
    jurisdiction: str | None = None
    status: OperatorStatus | None = None
    connector_type: ConnectorType | None = None
    connector_verified: bool | None = None
    available_sports: list[str] | None = None
    available_markets: list[str] | None = None
    max_poll_frequency_seconds: int | None = None
    rate_limit_notes: str | None = None
    config: dict | None = None


class OperatorRead(OperatorBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    status: OperatorStatus
    connector_verified: bool
    error_count: int
    created_at: datetime
    updated_at: datetime
