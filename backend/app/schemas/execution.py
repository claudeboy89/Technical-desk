import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.models.enums import ExecutionLegStatus, ExecutionStatus


class ExecutionCreate(BaseModel):
    surebet_id: uuid.UUID
    capital: Decimal


class ExecutionLegRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    operator_id: uuid.UUID
    selection: str
    requested_odds: Decimal
    requested_stake: Decimal
    accepted_odds: Decimal | None
    accepted_stake: Decimal | None
    status: ExecutionLegStatus
    operator_bet_id: str | None
    error_message: str | None


class ExecutionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    surebet_id: uuid.UUID
    user_id: uuid.UUID
    status: ExecutionStatus
    requested_capital: Decimal
    revalidated_roi_percent: Decimal | None
    expected_profit: Decimal | None
    last_error: str | None
    authorized_at: datetime | None
    closed_at: datetime | None
    legs: list[ExecutionLegRead]
    created_at: datetime
    updated_at: datetime


class ExposureRead(BaseModel):
    accepted_selections: list[str]
    uncovered_selections: list[str]
    committed_capital: Decimal
    at_risk_amount: Decimal


class CoverageAlternativeRead(BaseModel):
    operator_slug: str
    selection: str
    odds: Decimal
    fetched_at: datetime


class ExecutionReconcileRead(BaseModel):
    execution: ExecutionRead
    exposure: ExposureRead | None = None
    coverage_alternatives: list[CoverageAlternativeRead] = []
