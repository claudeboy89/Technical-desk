"""Fase 8 "pruebas integrales": a single test exercising the whole stack
end-to-end through the real HTTP API — operators -> agents -> scanner
collection with the real (deterministic) quote simulator -> arbitrage
detection -> the full execution lifecycle -> bankroll -- with no
monkeypatching of the execution connector (the shared simulator a real
deployment would also use) or the quote connector. Every other test file
in this suite isolates one module; this one proves they're wired
together correctly.

The winning operator combination is read back from whatever the one real
POST /scanner/tick call actually detected, rather than predicted by a
separate call to the simulator beforehand — two real-time reads of
`datetime.now()` a few seconds apart (one to precompute an expected
combo, one inside the tick itself) could straddle the simulator's 30s
bias bucket under load and disagree. There is only one real-time read
here, so that race can't happen.
"""

from decimal import Decimal

from app.models.market import Market

CANDIDATE_OPERATOR_COUNT = 20


def test_full_pipeline_from_collection_to_completed_execution(client, db_session):
    db_session.add(Market(slug="1x2", name="1X2", sport_slug="football", selections=["1", "X", "2"]))
    db_session.commit()

    operator_ids: list[str] = []
    for i in range(CANDIDATE_OPERATOR_COUNT):
        slug = f"integration-cand-{i}"
        created = client.post("/operators", json={"name": slug, "slug": slug})
        assert created.status_code == 201
        operator_ids.append(created.json()["id"])

    agents = client.get("/agents").json()
    for agent in agents:
        if agent["operator_id"] in operator_ids:
            status_resp = client.patch(f"/agents/{agent['id']}/status", json={"status": "running"})
            assert status_resp.status_code == 200

    config_resp = client.put("/config", json={"scanner_enabled": True, "min_roi_percent": 0})
    assert config_resp.json()["scanner_enabled"] is True

    tick = client.post("/scanner/tick")
    assert tick.status_code == 200
    tick_body = tick.json()
    assert tick_body["scanner_enabled"] is True
    assert tick_body["agents_run"] == CANDIDATE_OPERATOR_COUNT
    assert tick_body["agents_failed"] == 0
    assert tick_body["quotes_collected"] > 0
    assert tick_body["surebets_active"] >= 1

    opportunities = client.get("/opportunities").json()
    matching = [
        o for o in opportunities if o["sport_slug"] == "football" and o["market_slug"] == "1x2"
    ]
    assert len(matching) >= 1
    surebet = matching[0]
    assert Decimal(surebet["roi_percent"]) > 0
    assert len(surebet["legs"]) == 3
    leg_operator_ids = {leg["operator_id"] for leg in surebet["legs"]}
    assert leg_operator_ids.issubset(set(operator_ids))
    # Not asserting exactly 3 distinct operators: with 20 candidates it's
    # entirely possible (and valid) for the same operator to offer the
    # best odds on two of the three selections at once.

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
    assert {leg["operator_id"] for leg in prepared.json()["legs"]} == leg_operator_ids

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
