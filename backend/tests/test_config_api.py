def test_config_defaults(client):
    response = client.get("/config")
    assert response.status_code == 200
    body = response.json()
    assert body["scanner_enabled"] is False
    assert body["real_execution_enabled"] is False


def test_config_update_persists(client):
    client.put("/config", json={"scanner_enabled": True, "min_roi_percent": 2.0})
    body = client.get("/config").json()
    assert body["scanner_enabled"] is True
    assert body["min_roi_percent"] == 2.0
