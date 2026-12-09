import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import models as m
from app.auth import hash_password
from app.config import settings
from app.db import Base, enforce_foreign_keys, get_session
from app.main import app
from app.seed import load_sample, seed


PASSWORD = "correct horse battery"


@pytest.fixture(autouse=True)
def sign_in_required(monkeypatch):
    # The tests cover the real sign-in rules, which the hosted demo turns off.
    monkeypatch.setattr(settings, "require_sign_in", True)
    # The defaults, whatever a local .env says, and no emails written to its mail file.
    monkeypatch.setattr(settings, "public_demo", False)
    monkeypatch.setattr(settings, "attempt_limit", 5)
    monkeypatch.setattr(settings, "public_failure_limit", 20)
    monkeypatch.setattr(settings, "hand_in_limit", 20)
    monkeypatch.setattr(settings, "form_limit", 40)
    monkeypatch.setattr(settings, "proxy_secret", None)
    monkeypatch.setattr(settings, "smtp_host", None)
    monkeypatch.setattr(settings, "mail_file", None)


@pytest.fixture
def session_factory():
    # A fresh in-memory database per test, loaded with the sample cohort.
    engine = enforce_foreign_keys(
        create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory() as session:
        session.add(m.Organization(id=m.DEMO_ORG_ID, name=m.DEMO_ORG_NAME))
        session.add(m.User(id="user-admin", organization_id=m.DEMO_ORG_ID, name="Test Admin",
                           email="admin@example.edu", role="manager", password_hash=hash_password(PASSWORD)))
        session.add(m.User(id="user-p", organization_id=m.DEMO_ORG_ID, name="Pat Participant",
                           email="pat@example.edu", role="participant", password_hash=hash_password(PASSWORD)))
        session.flush()
        seed(session, load_sample())
        session.commit()
    return factory


@pytest.fixture
def anonymous(session_factory):
    """A browser that hasn't signed in."""

    def override():
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def client(anonymous):
    """A browser signed in as an admin."""
    assert anonymous.post("/api/auth/login", json={"email": "admin@example.edu", "password": PASSWORD}).status_code == 200
    return anonymous
