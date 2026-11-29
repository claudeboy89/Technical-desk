def test_config_defaults(client):
    response = client.get("/config")
    assert response.status_code == 200
    body = response.json()
    assert body["scanner_enabled"] is False
    assert body["real_execution_enabled"] is False
    assert body["default_stake_cop"] == 1_000_000.0


def test_config_update_persists(client):
    client.put("/config", json={"scanner_enabled": True, "min_roi_percent": 2.0})
    body = client.get("/config").json()
    assert body["scanner_enabled"] is True
    assert body["min_roi_percent"] == 2.0


def test_default_stake_is_adjustable(client):
    response = client.put("/config", json={"default_stake_cop": 500000})
    assert response.status_code == 200
    assert response.json()["default_stake_cop"] == 500000.0
    assert client.get("/config").json()["default_stake_cop"] == 500000.0


def test_default_stake_must_be_positive(client):
    response = client.put("/config", json={"default_stake_cop": 0})
    assert response.status_code == 422


def test_min_roi_percent_out_of_range_is_rejected(client):
    """min_roi_percent is NUMERIC(6,3) in Postgres — a value that overflows
    it must fail validation (422), not reach the database as an unhandled
    DataError (500).
    """
    response = client.put("/config", json={"min_roi_percent": 750000})
    assert response.status_code == 422
    # The runtime config is untouched after the rejected update.
    assert client.get("/config").json()["min_roi_percent"] == 0.5
