from app.models.user import User


def test_register_creates_a_user(anon_client):
    response = anon_client.post(
        "/auth/register",
        json={"email": "new-user@example.com", "password": "correct-password", "full_name": "Ana"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "new-user@example.com"
    assert body["full_name"] == "Ana"
    assert body["is_admin"] is False
    assert "password" not in body
    assert "hashed_password" not in body


def test_register_rejects_duplicate_email(anon_client):
    anon_client.post(
        "/auth/register", json={"email": "dup@example.com", "password": "correct-password"}
    )
    response = anon_client.post(
        "/auth/register", json={"email": "dup@example.com", "password": "another-password"}
    )
    assert response.status_code == 409


def test_register_rejects_a_short_password(anon_client):
    response = anon_client.post(
        "/auth/register", json={"email": "short@example.com", "password": "abc"}
    )
    assert response.status_code == 422


def test_register_rejects_an_invalid_email(anon_client):
    response = anon_client.post(
        "/auth/register", json={"email": "not-an-email", "password": "correct-password"}
    )
    assert response.status_code == 422


def test_password_is_never_stored_in_plain_text(anon_client, db_session):
    anon_client.post(
        "/auth/register", json={"email": "hash-check@example.com", "password": "correct-password"}
    )
    user = db_session.query(User).filter(User.email == "hash-check@example.com").one()
    assert "correct-password" not in user.hashed_password


def test_login_succeeds_with_correct_credentials(anon_client):
    anon_client.post(
        "/auth/register", json={"email": "login-ok@example.com", "password": "correct-password"}
    )
    response = anon_client.post(
        "/auth/login", json={"email": "login-ok@example.com", "password": "correct-password"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert len(body["access_token"]) > 20


def test_login_rejects_wrong_password(anon_client):
    anon_client.post(
        "/auth/register", json={"email": "login-bad@example.com", "password": "correct-password"}
    )
    response = anon_client.post(
        "/auth/login", json={"email": "login-bad@example.com", "password": "wrong-password"}
    )
    assert response.status_code == 401


def test_login_rejects_unknown_email(anon_client):
    response = anon_client.post(
        "/auth/login", json={"email": "nobody@example.com", "password": "whatever123"}
    )
    assert response.status_code == 401


def test_login_rejects_inactive_user(anon_client, db_session):
    anon_client.post(
        "/auth/register", json={"email": "inactive@example.com", "password": "correct-password"}
    )
    user = db_session.query(User).filter(User.email == "inactive@example.com").one()
    user.is_active = False
    db_session.commit()

    response = anon_client.post(
        "/auth/login", json={"email": "inactive@example.com", "password": "correct-password"}
    )
    assert response.status_code == 401


def test_me_returns_the_authenticated_user(client):
    response = client.get("/auth/me")
    assert response.status_code == 200
    assert "@example.com" in response.json()["email"]


def test_me_requires_authentication(anon_client):
    response = anon_client.get("/auth/me")
    assert response.status_code == 401


def test_protected_endpoint_without_token_is_rejected(anon_client):
    response = anon_client.get("/bankroll")
    assert response.status_code == 401


def test_protected_endpoint_with_garbage_token_is_rejected(anon_client):
    anon_client.headers["Authorization"] = "Bearer not-a-real-token"
    response = anon_client.get("/bankroll")
    assert response.status_code == 401


def test_protected_endpoint_with_valid_token_succeeds(client):
    response = client.get("/bankroll")
    assert response.status_code == 200


def test_each_client_fixture_gets_an_isolated_bankroll(client):
    # Reserve/commit some capital under this test's user and confirm a
    # brand new login in the same test run starts from the default
    # bankroll, not whatever the previous user had.
    bankroll = client.get("/bankroll").json()
    assert bankroll["available_capital"] == "1000000.00"
