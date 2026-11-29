"""Fase 8 "pruebas integrales": a single test exercising the whole stack
end-to-end through the real HTTP API — operators -> agents -> scanner
collection with the real (deterministic) quote simulator -> arbitrage
detection -> the full execution lifecycle -> bankroll -- with no
monkeypatching of the execution connector (the shared simulator a real
deployment would also use) or the quote connector. Every other test file
in this suite isolates one module; this one proves they're wired
together correctly.
"""

from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal

from app.connectors.quotes.simulator import SimulatedQuoteConnector
from app.models.market import Market


def _find_real_arbitrage_combo(now: datetime) -> tuple[str, dict[str, tuple[str, Decimal]]]:
    """Uses the actual SimulatedQuoteConnector (no mocking) to find three
    operator slugs whose best-per-selection odds for some demo fixture
    are, right now, a genuine arbitrage. With 20 candidates this finds
    one reliably (operators differ enough in their hash-derived bias),
    without ever hardcoding a combination tied to a fixed clock time.
    """
    candidates = [f"integration-cand-{i}" for i in range(20)]
    best: dict[tuple[str, str], tuple[str, Decimal]] = {}
    for slug in candidates:
        for snap in SimulatedQuoteConnector(slug).fetch_quotes([], [], now):
            key = (snap.event_external_ref, snap.selection)
            current = best.get(key)
            if current is None or snap.odds > current[1]:
                best[key] = (slug, snap.odds)

    by_fixture: dict[str, dict[str, tuple[str, Decimal]]] = defaultdict(dict)
    for (ref, selection), (slug, odds) in best.items():
        by_fixture[ref][selection] = (slug, odds)

    for ref, selections in by_fixture.items():
        if len(selections) == 3 and sum(Decimal(1) / o for _, o in selections.values()) < 1:
            return ref, selections

    raise AssertionError("no arbitrage combination found among 20 candidate operators")


def test_full_pipeline_from_collection_to_completed_execution(client, db_session):
    db_session.add(Market(slug="1x2", name="1X2", sport_slug="football", selections=["1", "X", "2"]))
    db_session.commit()

    now = datetime.now(timezone.utc)
    event_ref, selections = _find_real_arbitrage_combo(now)
    is_live = "live" in event_ref

    operator_ids: dict[str, str] = {}
    for selection, (slug, _odds) in selections.items():
        created = client.post("/operators", json={"name": slug, "slug": slug})
        assert created.status_code == 201
        operator_ids[selection] = created.json()["id"]

    agents = client.get("/agents").json()
    for operator_id in operator_ids.values():
        agent = next(a for a in agents if a["operator_id"] == operator_id)
        status_resp = client.patch(f"/agents/{agent['id']}/status", json={"status": "running"})
        assert status_resp.status_code == 200
        assert status_resp.json()["status"] == "running"

    config_resp = client.put("/config", json={"scanner_enabled": True, "min_roi_percent": 0})
    assert config_resp.json()["scanner_enabled"] is True

    tick = client.post("/scanner/tick")
    assert tick.status_code == 200
    tick_body = tick.json()
    assert tick_body["scanner_enabled"] is True
    assert tick_body["agents_run"] == 3
    assert tick_body["agents_failed"] == 0
    assert tick_body["quotes_collected"] > 0
    assert tick_body["surebets_active"] >= 1

    phase_path = "/opportunities/live" if is_live else "/opportunities/prematch"
    opportunities = client.get(phase_path).json()
    matching = [
        o
        for o in opportunities
        if o["sport_slug"] == "football"
        and o["market_slug"] == "1x2"
        and {leg["operator_id"] for leg in o["legs"]} == set(operator_ids.values())
    ]
    assert len(matching) == 1
    surebet = matching[0]
    assert Decimal(surebet["roi_percent"]) > 0

    capital = "1000000.00"
    created_execution = client.post(
        "/executions", json={"surebet_id": surebet["id"], "capital": capital}
    )
    assert created_execution.status_code == 201
    execution_id = created_execution.json()["id"]
    assert created_execution.json()["status"] == "selected"

    validated = client.post(f"/executions/{execution_id}/validate")
    assert validated.status_code == 200
    assert validated.json()["status"] == "validating"
    assert validated.json()["revalidated_roi_percent"] is not None

    prepared = client.post(f"/executions/{execution_id}/prepare")
    assert prepared.status_code == 200
    assert prepared.json()["status"] == "prepared"
    assert len(prepared.json()["legs"]) == 3
    assert {leg["operator_id"] for leg in prepared.json()["legs"]} == set(operator_ids.values())

    bankroll_before = client.get("/bankroll").json()
    assert Decimal(bankroll_before["available_capital"]) >= Decimal(capital)

    authorized = client.post(f"/executions/{execution_id}/authorize")
    assert authorized.status_code == 200
    assert authorized.json()["status"] == "authorized"

    bankroll_after_auth = client.get("/bankroll").json()
    assert Decimal(bankroll_after_auth["reserved_capital"]) == Decimal(capital)

    submitted = client.post(f"/executions/{execution_id}/submit")
    assert submitted.status_code == 200
    submitted_body = submitted.json()
    assert submitted_body["status"] == "completed"
    assert all(leg["status"] == "accepted" for leg in submitted_body["legs"])
    assert all(leg["operator_bet_id"] for leg in submitted_body["legs"])

    bankroll_final = client.get("/bankroll").json()
    assert Decimal(bankroll_final["committed_capital"]) == Decimal(capital)
    assert Decimal(bankroll_final["reserved_capital"]) == Decimal("0.00")

    history = client.get("/executions").json()
    assert any(e["id"] == execution_id and e["status"] == "completed" for e in history)
