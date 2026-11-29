from pydantic import BaseModel


class RuntimeConfigRead(BaseModel):
    scanner_enabled: bool
    prematch_scan_interval_seconds: int
    live_scan_interval_seconds: int
    min_roi_percent: float
    real_execution_enabled: bool


class RuntimeConfigUpdate(BaseModel):
    scanner_enabled: bool | None = None
    prematch_scan_interval_seconds: int | None = None
    live_scan_interval_seconds: int | None = None
    min_roi_percent: float | None = None
