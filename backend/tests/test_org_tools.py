"""Managing teams, starting the next cohort, starter templates, password resets,
email confirmation, the public demo, handing over, export and deleting an organization."""

import datetime as dt
import re

import pytest
from fastapi.testclient import TestClient

from app import mailer
from app import models as m
from app.config import settings
from app.main import app
from tests.conftest import PASSWORD

NEW_PASSWORD = "a long new password"


@pytest.fixture(autouse=True)
def empty_outbox():
    mailer.outbox.clear()
    yield
    mailer.outbox.clear()


def sign_up(browser: TestClient, email="boss@neworg.example", template="blank", organization="New Org") -> dict:
    body = {"organizationName": organization, "programName": "New Program", "name": "Bo Boss",
            "email": email, "password": NEW_PASSWORD, "timezone": "UTC", "template": template}
    response = browser.post("/api/auth/signup", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def last_link(prefix: str) -> str:
    """The token from the newest email's link, like /invite/<token>."""
    found = re.search(rf"{prefix}/(\S+)", mailer.outbox[-1].body)
    assert found, mailer.outbox[-1].body
    return found.group(1)


def active_team(data: dict, enrollment_id: str) -> str | None:
    return next(
        (x["teamId"] for x in data["memberships"] if x["enrollmentId"] == enrollment_id and not x.get("endDate")),
        None,
    )


# ---- Templates ----


def test_templates_give_fields_and_requirements(anonymous):
    sign_up(anonymous, template="fellowship")
    data = anonymous.get("/api/cohort").json()
    assert [f["label"] for f in data["fields"]] == ["Organization", "Pronouns", "Phone", "LinkedIn"]
    names = [r["name"] for r in data["requirements"]]
    assert "Attend 3 workshops" in names and "Final presentation" in names
    final = next(r for r in data["requirements"] if r["name"] == "Final presentation")
    assert final["params"]["dueDate"] == (dt.date.fromisoformat(data["cohort"]["endDate"]) - dt.timedelta(weeks=1)).isoformat()
    # The statuses work out with them.
    assert anonymous.get("/api/statuses").status_code == 200


@pytest.mark.parametrize("template", ["hackathon", "course"])
def test_other_templates(anonymous, template):
    sign_up(anonymous, template=template)
    data = anonymous.get("/api/cohort").json()
    assert data["fields"] and data["requirements"]


def test_blank_and_unknown_templates(anonymous):
    sign_up(anonymous)
    assert anonymous.get("/api/cohort").json()["requirements"] == []
    body = {"organizationName": "O", "programName": "P", "name": "N", "email": "x@y.example",
            "password": NEW_PASSWORD, "template": "rocket"}
    assert TestClient(app).post("/api/auth/signup", json=body).status_code == 422


# ---- Password reset by email ----


def test_reset_password_by_email(anonymous):
    response = anonymous.post("/api/auth/forgot", json={"email": " ADMIN@example.edu "})
    assert response.status_code == 204
    assert mailer.outbox[-1].to == "admin@example.edu"
    token = last_link("/invite")
    assert anonymous.get(f"/api/invites/{token}").json()["isReset"] is True
    assert anonymous.post(f"/api/invites/{token}", json={"password": NEW_PASSWORD}).status_code == 200
    anonymous.post("/api/auth/logout")
    assert anonymous.post("/api/auth/login", json={"email": "admin@example.edu", "password": PASSWORD}).status_code == 401
    assert anonymous.post("/api/auth/login", json={"email": "admin@example.edu", "password": NEW_PASSWORD}).status_code == 200


def test_reset_says_nothing_about_unknown_emails(anonymous):
    assert anonymous.post("/api/auth/forgot", json={"email": "nobody@example.edu"}).status_code == 204
    assert mailer.outbox == []


def test_reset_links_expire_within_the_hour(anonymous, session_factory):
    anonymous.post("/api/auth/forgot", json={"email": "admin@example.edu"})
    with session_factory() as s:
        invite = s.query(m.Invite).filter(m.Invite.user_id == "user-admin").one()
        expires = invite.expires_at.replace(tzinfo=dt.timezone.utc)
        assert expires - m.now() <= dt.timedelta(hours=1)


def test_reset_emails_are_limited(anonymous, session_factory):
    for _ in range(5):
        assert anonymous.post("/api/auth/forgot", json={"email": "admin@example.edu"}).status_code == 204
    assert anonymous.post("/api/auth/forgot", json={"email": "admin@example.edu"}).status_code == 429
    # Kept in the database, so a restart doesn't clear it.
    with session_factory() as s:
        assert s.query(m.RateLimitHit).count() == 5


# ---- Email confirmation ----


def test_sign_up_asks_to_confirm_the_email(anonymous):
    profile = sign_up(anonymous)
    assert profile["emailVerified"] is False
    assert mailer.outbox[-1].to == "boss@neworg.example"
    token = last_link("/verify")
    member = next(x for x in anonymous.get("/api/team").json() if x["email"] == "boss@neworg.example")
    assert member["emailVerified"] is False

    confirmed = TestClient(app).post(f"/api/auth/confirm/{token}")  # works in any browser
    assert confirmed.status_code == 200 and confirmed.json()["emailVerified"] is True
    assert anonymous.get("/api/me").json()["emailVerified"] is True
    assert TestClient(app).post(f"/api/auth/confirm/{token}").status_code == 404  # one use only


def test_resend_replaces_the_old_link(anonymous):
    sign_up(anonymous)
    first = last_link("/verify")
    assert anonymous.post("/api/me/confirm-email").status_code == 204
    second = last_link("/verify")
    assert first != second
    assert anonymous.post(f"/api/auth/confirm/{first}").status_code == 404
    assert anonymous.post(f"/api/auth/confirm/{second}").status_code == 200


def test_changing_your_email_needs_confirming_again(client):
    assert client.get("/api/me").json()["emailVerified"] is True
    me = client.get("/api/me").json()
    updated = client.put("/api/me", json={**me, "email": "new.admin@example.edu"}).json()
    assert updated["emailVerified"] is False
    assert mailer.outbox[-1].to == "new.admin@example.edu"
    # Changing only the name doesn't.
    mailer.outbox.clear()
    client.put("/api/me", json={**updated, "name": "Renamed"})
    assert mailer.outbox == []


def test_accepting_an_invite_confirms_the_email(client):
    token = client.post("/api/team/invites", json={"name": "Ivy", "email": "ivy@example.edu"}).json()["token"]
    browser = TestClient(app)
    assert browser.post(f"/api/invites/{token}", json={"password": NEW_PASSWORD}).json()["emailVerified"] is True


# ---- Public demo ----


def test_public_demo_is_off_by_default(anonymous):
    assert anonymous.get("/api/auth/options").json() == {"publicDemo": False}
    assert anonymous.post("/api/auth/demo").status_code == 404


def test_public_demo_signs_in_as_an_admin_visitor(anonymous, monkeypatch):
    monkeypatch.setattr(settings, "public_demo", True)
    profile = anonymous.post("/api/auth/demo").json()
    assert (profile["name"], profile["role"]) == ("Demo visitor", "admin")
    assert anonymous.get("/api/cohort").json()["organization"]["id"] == m.DEMO_ORG_ID
    # Visitors can't invite people or change settings.
    assert anonymous.post("/api/team/invites", json={"name": "X", "email": "x@x.example"}).status_code == 403
    assert anonymous.patch("/api/settings", json={"programName": "Mine"}).status_code == 403
    # A second visitor reuses the same account.
    assert TestClient(app).post("/api/auth/demo").json()["id"] == profile["id"]
