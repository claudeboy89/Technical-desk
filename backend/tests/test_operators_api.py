def test_create_operator_also_creates_agent_and_configuration(client):
    response = client.post(
        "/operators",
        json={"name": "Test Operator", "slug": "test-operator"},
    )
    assert response.status_code == 201
    operator = response.json()
    assert operator["slug"] == "test-operator"
    assert operator["status"] == "paused"

    agents = client.get("/agents").json()
    matching = [a for a in agents if a["operator_id"] == operator["id"]]
    assert len(matching) == 1
    assert matching[0]["status"] == "stopped"
    assert matching[0]["configuration"]["poll_interval_seconds"] == 60


def test_duplicate_slug_is_rejected(client):
    client.post("/operators", json={"name": "Dup", "slug": "dup-op"})
    response = client.post("/operators", json={"name": "Dup Again", "slug": "dup-op"})
    assert response.status_code == 409


def test_update_operator_status(client):
    created = client.post("/operators", json={"name": "Codere", "slug": "codere"}).json()
    response = client.patch(f"/operators/{created['id']}", json={"status": "active"})
    assert response.status_code == 200
    assert response.json()["status"] == "active"


def test_delete_operator(client):
    created = client.post("/operators", json={"name": "Temp", "slug": "temp-op"}).json()
    response = client.delete(f"/operators/{created['id']}")
    assert response.status_code == 204
    assert client.get("/operators").json() == [] or all(
        o["id"] != created["id"] for o in client.get("/operators").json()
    )


def test_agent_status_can_be_paused_independently(client):
    op_a = client.post("/operators", json={"name": "A", "slug": "op-a"}).json()
    op_b = client.post("/operators", json={"name": "B", "slug": "op-b"}).json()

    agents = {a["operator_id"]: a for a in client.get("/agents").json()}
    agent_a_id = agents[op_a["id"]]["id"]
    agent_b_id = agents[op_b["id"]]["id"]

    paused = client.patch(f"/agents/{agent_a_id}/status", json={"status": "paused"})
    assert paused.status_code == 200
    assert paused.json()["status"] == "paused"

    agent_b = client.get(f"/agents/{agent_b_id}").json()
    assert agent_b["status"] == "stopped"
