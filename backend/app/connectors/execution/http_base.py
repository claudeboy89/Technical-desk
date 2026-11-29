"""Reusable scaffolding for a *real* operator execution connector talking
to an official API or authorized feed (section 4 priority 1/2). This is
infrastructure only — it has no endpoint paths, payload shapes, or
authentication flow for any specific operator, because none of this
project's seeded operators (BetPlay, Wplay, 1xBet, Stake, Betsson,
Codere) has a verified, authorized trading/execution API integration.

To add a real connector once one is authorized:
  1. Subclass HttpExecutionConnectorBase.
  2. Implement `_build_place_bet_request` / `_parse_place_bet_response`
     (and the status-check equivalents) using that operator's actual,
     documented API — never a reverse-engineered or hidden endpoint.
  3. Register the class in app.connectors.execution.registry.REAL_CONNECTORS.
  4. Get operator.connector_verified set to true (a deliberate, audited
     sign-off — see app/api/routes/operators.py) and
     REAL_EXECUTION_ENABLED turned on. All three gates must hold before
     this class is ever actually used (see registry.py).

Never bypass CAPTCHAs, anti-bot protections, geoblocking, authentication,
or rate limits, and never call an undocumented/private endpoint without
the operator's explicit authorization (section 4).
"""

from __future__ import annotations

import uuid
from abc import abstractmethod

import httpx

from app.connectors.execution.base import (
    BetStatusResult,
    OperatorExecutionConnector,
    PlaceBetRequest,
    PlaceBetResult,
)
from app.services import operator_session_service


class OperatorSessionMissingError(Exception):
    """Raised when a real connector is asked to act for an operator the
    current user has no stored, valid session for (see
    app.services.operator_session_service / PUT /operators/{id}/session).
    """


class HttpExecutionConnectorBase(OperatorExecutionConnector):
    """Shared HTTP plumbing: a short-timeout client, the operator's own
    stored session credentials, and no built-in retry loop — retrying a
    bet placement automatically risks a duplicate real-money bet, which
    is exactly what idempotency_key exists to prevent (section 9). A
    subclass that needs to retry a transient network error must do so
    deliberately and must still send the same idempotency_key.
    """

    #: Per-operator HTTP base URL, e.g. "https://api.example-operator.com".
    #: Must be set by the subclass.
    base_url: str = ""
    #: Conservative default; override only with evidence from the
    #: operator's own documented rate limits (section 4).
    request_timeout_seconds: float = 10.0
    #: Override with a httpx.MockTransport in tests; left as None,
    #: httpx uses real networking.
    transport: httpx.BaseTransport | None = None

    def __init__(self, db_session, operator_id: uuid.UUID, user_id: uuid.UUID):
        self._db = db_session
        self._operator_id = operator_id
        self._user_id = user_id

    def _session_credentials(self) -> dict[str, str]:
        credentials = operator_session_service.get_decrypted_session(
            self._db, self._operator_id, self._user_id
        )
        if credentials is None:
            raise OperatorSessionMissingError(
                f"no valid session stored for operator {self._operator_id}; "
                "store one via PUT /operators/{operator_id}/session first"
            )
        return credentials

    def _client(self) -> httpx.Client:
        return httpx.Client(
            base_url=self.base_url, timeout=self.request_timeout_seconds, transport=self.transport
        )

    @abstractmethod
    def _build_place_bet_request(self, request: PlaceBetRequest, credentials: dict[str, str]) -> dict:
        """Return this operator's actual documented request payload for
        placing a bet. Must include `request.idempotency_key` in whatever
        field that operator's API uses for client-side deduplication.
        """

    @abstractmethod
    def _parse_place_bet_response(self, response: httpx.Response) -> PlaceBetResult:
        """Translate this operator's actual documented response into our
        PlaceBetResult — never guess at a shape that hasn't been verified
        against real API documentation.
        """

    @abstractmethod
    def _build_status_request(self, idempotency_key: str, credentials: dict[str, str]) -> dict:
        """Return this operator's documented request for looking up a
        previously placed bet's status by our idempotency_key (or
        whatever reference that operator's API accepts for this)."""

    @abstractmethod
    def _parse_status_response(self, response: httpx.Response) -> BetStatusResult:
        """Translate this operator's actual documented status response."""

    def place_bet(self, request: PlaceBetRequest) -> PlaceBetResult:
        credentials = self._session_credentials()
        payload = self._build_place_bet_request(request, credentials)
        with self._client() as client:
            response = client.post("/bets", json=payload)
        return self._parse_place_bet_response(response)

    def check_bet_status(self, idempotency_key: str) -> BetStatusResult:
        credentials = self._session_credentials()
        payload = self._build_status_request(idempotency_key, credentials)
        with self._client() as client:
            response = client.get("/bets/status", params=payload)
        return self._parse_status_response(response)
