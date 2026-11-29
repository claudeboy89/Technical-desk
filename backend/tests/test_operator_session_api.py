def test_put_session_never_returns_the_secret(client):
    operator_id = client.post("/operators", json={"name": "Sess API Op", "slug": "sess-api-op"}).json()[
        "id"
    ]

    response = client.put(
        f"/operators/{operator_id}/session", json={"credentials": {"password": "s3cret-value"}}
    )
    assert response.status_code == 200
    body = response.json()
    assert "s3cret-value" not in response.text
    assert "credentials" not in body
    assert "encrypted_payload" not in body
    assert body["is_valid"] is True


def test_get_session_returns_404_when_none_stored(client):
    operator_id = client.post("/operators", json={"name": "No Sess Op", "slug": "no-sess-op"}).json()[
        "id"
    ]
    response = client.get(f"/operators/{operator_id}/session")
    assert response.status_code == 404


def test_get_session_after_put_reports_metadata_only(client):
    operator_id = client.post("/operators", json={"name": "Meta Sess Op", "slug": "meta-sess-op"}).json()[
        "id"
    ]
    client.put(f"/operators/{operator_id}/session", json={"credentials": {"token": "abc"}})

    response = client.get(f"/operators/{operator_id}/session")
    assert response.status_code == 200
    assert "abc" not in response.text


def test_delete_session_then_get_is_404(client):
    operator_id = client.post("/operators", json={"name": "Del Sess Op", "slug": "del-sess-op"}).json()[
        "id"
    ]
    client.put(f"/operators/{operator_id}/session", json={"credentials": {"token": "abc"}})

    delete_response = client.delete(f"/operators/{operator_id}/session")
    assert delete_response.status_code == 204

    assert client.get(f"/operators/{operator_id}/session").status_code == 404


def test_session_endpoints_404_for_unknown_operator(client):
    import uuid

    fake_id = uuid.uuid4()
    assert client.get(f"/operators/{fake_id}/session").status_code == 404
    assert (
        client.put(f"/operators/{fake_id}/session", json={"credentials": {"a": "b"}}).status_code
        == 404
    )
