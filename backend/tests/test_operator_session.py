from datetime import datetime, timedelta, timezone

import pytest

from app.models.enums import ConnectorType
from app.models.operator import Operator
from app.models.operator_session import OperatorSession
from app.models.user import User
from app.services import operator_session_service

NOW = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)


def _setup(db_session):
    user = User(email="session-test@example.com", hashed_password="x")
    operator = Operator(slug="session-op", name="Session Op", connector_type=ConnectorType.SIMULATED)
    db_session.add_all([user, operator])
    db_session.commit()
    db_session.refresh(user)
    db_session.refresh(operator)
    return user, operator


def test_store_and_retrieve_round_trips_credentials(db_session):
    user, operator = _setup(db_session)
    operator_session_service.store_session(
        db_session, operator.id, user.id, {"username": "bettor", "password": "s3cret"}
    )
    db_session.commit()

    decrypted = operator_session_service.get_decrypted_session(db_session, operator.id, user.id)
    assert decrypted == {"username": "bettor", "password": "s3cret"}


def test_stored_payload_is_encrypted_at_rest(db_session):
    user, operator = _setup(db_session)
    operator_session_service.store_session(db_session, operator.id, user.id, {"password": "s3cret"})
    db_session.commit()

    row = db_session.query(OperatorSession).filter(OperatorSession.operator_id == operator.id).one()
    assert "s3cret" not in row.encrypted_payload


def test_storing_again_replaces_the_previous_session(db_session):
    user, operator = _setup(db_session)
    operator_session_service.store_session(db_session, operator.id, user.id, {"token": "old"})
    db_session.commit()
    operator_session_service.store_session(db_session, operator.id, user.id, {"token": "new"})
    db_session.commit()

    assert db_session.query(OperatorSession).count() == 1
    assert operator_session_service.get_decrypted_session(db_session, operator.id, user.id) == {
        "token": "new"
    }


def test_get_decrypted_session_returns_none_when_missing(db_session):
    user, operator = _setup(db_session)
    assert operator_session_service.get_decrypted_session(db_session, operator.id, user.id) is None


def test_get_decrypted_session_returns_none_after_invalidate(db_session):
    user, operator = _setup(db_session)
    operator_session_service.store_session(db_session, operator.id, user.id, {"token": "x"})
    db_session.commit()

    assert operator_session_service.invalidate_session(db_session, operator.id, user.id) is True
    db_session.commit()
    assert operator_session_service.get_decrypted_session(db_session, operator.id, user.id) is None


def test_get_decrypted_session_returns_none_once_expired(db_session):
    user, operator = _setup(db_session)
    operator_session_service.store_session(
        db_session, operator.id, user.id, {"token": "x"}, expires_at=NOW - timedelta(hours=1)
    )
    db_session.commit()
    assert operator_session_service.get_decrypted_session(db_session, operator.id, user.id) is None


def test_delete_session_removes_the_row(db_session):
    user, operator = _setup(db_session)
    operator_session_service.store_session(db_session, operator.id, user.id, {"token": "x"})
    db_session.commit()

    assert operator_session_service.delete_session(db_session, operator.id, user.id) is True
    db_session.commit()
    assert db_session.query(OperatorSession).count() == 0


def test_delete_session_returns_false_when_nothing_to_delete(db_session):
    user, operator = _setup(db_session)
    assert operator_session_service.delete_session(db_session, operator.id, user.id) is False
