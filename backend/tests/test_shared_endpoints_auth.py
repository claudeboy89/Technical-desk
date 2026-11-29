"""Operators, agents, opportunities, scanner and config are shared
infrastructure, not per-user resources — but they still must not be
reachable by an anonymous caller (section 12: cualquier endpoint que
pueda leer o cambiar estado del sistema exige sesión).
"""

import uuid

import pytest


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/operators"),
        ("post", "/operators"),
        ("patch", f"/operators/{uuid.uuid4()}"),
        ("delete", f"/operators/{uuid.uuid4()}"),
        ("get", "/agents"),
        ("get", f"/agents/{uuid.uuid4()}"),
        ("patch", f"/agents/{uuid.uuid4()}/status"),
        ("post", f"/agents/{uuid.uuid4()}/run"),
        ("patch", f"/agents/{uuid.uuid4()}/configuration"),
        ("get", "/opportunities"),
        ("get", "/opportunities/prematch"),
        ("get", "/opportunities/live"),
        ("post", "/scanner/tick"),
        ("get", "/config"),
        ("put", "/config"),
    ],
)
def test_shared_endpoint_requires_auth(anon_client, method, path):
    response = anon_client.request(method.upper(), path, json={})
    assert response.status_code == 401, f"{method.upper()} {path} is reachable without a token"


def test_authenticated_user_can_still_list_operators(client):
    response = client.get("/operators")
    assert response.status_code == 200
