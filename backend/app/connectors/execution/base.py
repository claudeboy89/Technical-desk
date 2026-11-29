"""Common interface every operator execution connector implements
(section 8 Etapa 4/6). A connector places a single bet and can later be
asked for that bet's current status — it never retries or resubmits on
its own; that policy lives in the ExecutionManager (section 9).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum


class ConnectorOutcome(str, Enum):
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    PENDING = "pending"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class PlaceBetRequest:
    idempotency_key: str
    operator_id: str
    event_reference: str
    market_slug: str
    selection: str
    odds: Decimal
    stake: Decimal


@dataclass(frozen=True)
class PlaceBetResult:
    outcome: ConnectorOutcome
    operator_bet_id: str | None = None
    accepted_odds: Decimal | None = None
    accepted_stake: Decimal | None = None
    error_message: str | None = None


@dataclass(frozen=True)
class BetStatusResult:
    outcome: ConnectorOutcome
    operator_bet_id: str | None = None
    accepted_odds: Decimal | None = None
    accepted_stake: Decimal | None = None
    error_message: str | None = None


class OperatorExecutionConnector(ABC):
    """One implementation per operator (section 3/18): adding an operator's
    real execution integration means adding a class here, not changing the
    ExecutionManager.
    """

    @abstractmethod
    def place_bet(self, request: PlaceBetRequest) -> PlaceBetResult:
        """Submit a bet. Must be safe to call at most once per
        idempotency_key — the connector (or the operator's own API) is
        responsible for not double-placing if this is retried with the
        same key.
        """

    @abstractmethod
    def check_bet_status(self, idempotency_key: str) -> BetStatusResult:
        """Look up a previously placed bet's current status without
        placing a new one. Used by reconcile() for PENDING/UNKNOWN legs.
        """
