from pydantic import BaseModel, Field


class RuntimeConfigRead(BaseModel):
    scanner_enabled: bool
    prematch_scan_interval_seconds: int
    live_scan_interval_seconds: int
    min_roi_percent: float
    default_stake_cop: float
    real_execution_enabled: bool


class RuntimeConfigUpdate(BaseModel):
    scanner_enabled: bool | None = None
    prematch_scan_interval_seconds: int | None = None
    live_scan_interval_seconds: int | None = None
    # Bounded to what runtime_config.min_roi_percent (NUMERIC(6,3)) can
    # actually store — an out-of-range value otherwise reaches Postgres as
    # an unhandled DataError (500), not a clean validation error.
    min_roi_percent: float | None = Field(default=None, ge=0, le=999.999)
    default_stake_cop: float | None = Field(default=None, gt=0)
