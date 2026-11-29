import os
import uuid

os.environ["DATABASE_URL"] = "postgresql+psycopg2://surebet:surebet@localhost:5432/surebet_scanner_test"
os.environ.setdefault("CREDENTIALS_ENCRYPTION_KEY", "zGUQ8nkyxqO24S0_UKbw1yl62kK6c-8_zX1vNNiYUxk=")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.session import get_db
from app.main import app

engine = create_engine(os.environ["DATABASE_URL"], future=True)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


@pytest.fixture(scope="session", autouse=True)
def _create_schema():
    import app.models  # noqa: F401 - register all models on Base.metadata

    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture()
def db_session():
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        for table in reversed(Base.metadata.sorted_tables):
            session.execute(table.delete())
        session.commit()
        session.close()


@pytest.fixture()
def anon_client(db_session):
    """An unauthenticated TestClient — no Authorization header. Use this
    directly to test the auth endpoints themselves or 401 behavior;
    everything else should use `client`, which is already logged in.
    """

    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def client(anon_client):
    """A TestClient already registered, logged in, and carrying a real
    JWT on every request — this is what almost every test should use.
    Each test gets its own freshly registered user (and therefore its
    own bankroll), since db_session wipes all tables between tests.
    """
    email = f"{uuid.uuid4()}@example.com"
    password = "test-password-123"
    register = anon_client.post(
        "/auth/register", json={"email": email, "password": password}
    )
    assert register.status_code == 201, register.text
    login = anon_client.post("/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    anon_client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
    return anon_client
