import json

import httpx
import pytest

from app.connectors.execution.base import (
    BetStatusResult,
    ConnectorOutcome,
    PlaceBetRequest,
    PlaceBetResult,
)
from app.connectors.execution.http_base import HttpExecutionConnectorBase, OperatorSessionMissingError
from app.models.enums import ConnectorType
from app.models.operator import Operator
from app.models.user import User
from app.services import operator_session_service
from decimal import Decimal


class _StubConnector(HttpExecutionConnectorBase):
    base_url = "https://stub.example-operator.test"

    def _build_place_bet_request(self, request, credentials):
        return {"idempotency_key": request.idempotency_key, "token": credentials["token"]}

    def _parse_place_bet_response(self, response):
        data = response.json()
        return PlaceBetResult(outcome=ConnectorOutcome.ACCEPTED, operator_bet_id=data["bet_id"])

    def _build_status_request(self, idempotency_key, credentials):
        return {"idempotency_key": idempotency_key, "token": credentials["token"]}

    def _parse_status_response(self, response):
        data = response.json()
        return BetStatusResult(outcome=ConnectorOutcome[data["status"].upper()])


def _setup(db_session):
    user = User(email="http-conn@example.com", hashed_password="x")
    operator = Operator(slug="http-conn-op", name="HTTP Conn Op", connector_type=ConnectorType.OFFICIAL_API)
    db_session.add_all([user, operator])
    db_session.commit()
    db_session.refresh(user)
    db_session.refresh(operator)
    return user, operator


def test_place_bet_raises_when_no_session_stored(db_session):
    user, operator = _setup(db_session)
    connector = _StubConnector(db_session, operator.id, user.id)
    request = PlaceBetRequest(
        idempotency_key="k1",
        operator_id=operator.slug,
        event_reference="evt",
        market_slug="1x2",
        selection="1",
        odds=Decimal("2.0"),
        stake=Decimal("1000"),
    )
    with pytest.raises(OperatorSessionMissingError):
        connector.place_bet(request)


def test_place_bet_round_trips_through_a_mocked_http_call(db_session):
    user, operator = _setup(db_session)
    operator_session_service.store_session(db_session, operator.id, user.id, {"token": "abc123"})
    db_session.commit()

    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.path == "/bets"
        body = json.loads(req.content)
        assert body == {"idempotency_key": "k1", "token": "abc123"}
        return httpx.Response(200, json={"bet_id": "real-op-bet-1"})

    _StubConnector.transport = httpx.MockTransport(handler)
    try:
        connector = _StubConnector(db_session, operator.id, user.id)
        request = PlaceBetRequest(
            idempotency_key="k1",
            operator_id=operator.slug,
            event_reference="evt",
            market_slug="1x2",
            selection="1",
            odds=Decimal("2.0"),
            stake=Decimal("1000"),
        )
        result = connector.place_bet(request)
    finally:
        _StubConnector.transport = None

    assert result.outcome == ConnectorOutcome.ACCEPTED
    assert result.operator_bet_id == "real-op-bet-1"


def test_check_bet_status_round_trips_through_a_mocked_http_call(db_session):
    user, operator = _setup(db_session)
    operator_session_service.store_session(db_session, operator.id, user.id, {"token": "abc123"})
    db_session.commit()

    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.path == "/bets/status"
        assert req.url.params["idempotency_key"] == "k1"
        return httpx.Response(200, json={"status": "rejected"})

    _StubConnector.transport = httpx.MockTransport(handler)
    try:
        connector = _StubConnector(db_session, operator.id, user.id)
        result = connector.check_bet_status("k1")
    finally:
        _StubConnector.transport = None

    assert result.outcome == ConnectorOutcome.REJECTED
