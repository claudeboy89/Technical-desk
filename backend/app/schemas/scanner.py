from pydantic import BaseModel


class CollectionResultRead(BaseModel):
    agent_id: str
    success: bool
    quotes_collected: int = 0
    error: str | None = None


class AgentRunResult(BaseModel):
    agent_id: str
    success: bool
    quotes_collected: int
    error: str | None


class ScannerTickResult(BaseModel):
    scanner_enabled: bool
    agents_considered: int = 0
    agents_run: int = 0
    quotes_collected: int = 0
    agents_failed: int = 0
    surebets_active: int = 0
    surebets_expired: int = 0
