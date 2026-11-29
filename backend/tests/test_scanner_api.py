from app.models.enums import ConnectorType
from app.models.market import Market
from app.models.operator import Operator


def _seed_market(db_session):
    db_session.add(Market(slug="1x2", name="1X2", sport_slug="football", selections=["1", "X", "2"]))
    db_session.commit()


def test_scanner_tick_endpoint_runs_when_enabled(client, db_session):
    _seed_market(db_session)
    client.put("/config", json={"scanner_enabled": True})

    response = client.post("/scanner/tick")
    assert response.status_code == 200
    body = response.json()
    assert body["scanner_enabled"] is True


def test_scanner_tick_endpoint_reports_disabled(client, db_session):
    client.put("/config", json={"scanner_enabled": False})
    response = client.post("/scanner/tick")
    assert response.status_code == 200
    assert response.json()["scanner_enabled"] is False


def test_agent_run_endpoint_collects_regardless_of_status(client, db_session):
    _seed_market(db_session)
    created = client.post("/operators", json={"name": "Scanner API Op", "slug": "scanner-api-op"})
    operator_id = created.json()["id"]
    agent = next(a for a in client.get("/agents").json() if a["operator_id"] == operator_id)

    # Agent starts STOPPED (default) — manual run must still work.
    response = client.post(f"/agents/{agent['id']}/run")
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["quotes_collected"] > 0
