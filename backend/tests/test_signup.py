"""Signing up a new organization: its own empty space, its own manager, nothing from anyone else."""

import pytest
from fastapi.testclient import TestClient

from app import models as m
from app.auth import clear_signup_limits
from app.config import settings
from app.main import app

NEW_PASSWORD = "a long new password"


@pytest.fixture(autouse=True)
def fresh_limits():
    clear_signup_limits()
    yield
    clear_signup_limits()


def sign_up(browser, email="founder@neworg.example", organization="New Org", program="New Program", **changes):
    body = {
        "organizationName": organization, "programName": program, "name": "Fran Founder",
        "email": email, "password": NEW_PASSWORD, **changes,
    }
    return browser.post("/api/auth/signup", json=body)


def new_browser() -> TestClient:
    return TestClient(app)


def test_sign_up_makes_a_manager_of_a_new_organization(anonymous, session_factory):
    response = sign_up(anonymous)
    assert response.status_code == 200, response.text
    profile = response.json()
    assert (profile["name"], profile["email"], profile["role"]) == ("Fran Founder", "founder@neworg.example", "manager")
    assert anonymous.get("/api/me").json()["id"] == profile["id"]  # signed in by the cookie

    with session_factory() as s:
        user = s.get(m.User, profile["id"])
        assert user.organization_id != m.DEMO_ORG_ID
        assert user.password_hash and NEW_PASSWORD not in user.password_hash
        assert s.get(m.Organization, user.organization_id).name == "New Org"
        programs = s.query(m.Program).filter(m.Program.organization_id == user.organization_id).all()
        assert [p.name for p in programs] == ["New Program"]
        assert s.query(m.Cohort).filter(m.Cohort.program_id == programs[0].id).count() == 1

    # The same password signs in later.
    anonymous.post("/api/auth/logout")
    login = anonymous.post("/api/auth/login", json={"email": "founder@neworg.example", "password": NEW_PASSWORD})
    assert login.status_code == 200


def test_new_organization_starts_empty_with_no_demo_data(anonymous):
    sign_up(anonymous)
    response = anonymous.get("/api/cohort")
    assert response.status_code == 200
    data = response.json()
    assert data["program"]["name"] == "New Program"
    assert data["cohort"]["name"]  # a first cohort, so every page has something to hang off
    for key in ("people", "enrollments", "projects", "teams", "memberships", "events", "attendance",
                "requirements", "completions", "exemptions", "fields", "partners", "notes", "nudges",
                "recordTypes", "records", "calculations", "rules", "forms"):
        assert data[key] == [], key
    assert [x["name"] for x in data["staff"]] == ["Fran Founder"]
    assert "demo" not in data
    # Nothing from the sample cohort anywhere.
    assert "prog-civic" not in response.text and "Civic Projects" not in response.text
    assert anonymous.get("/api/statuses").json() == {"participants": {}, "teams": {}, "records": {}, "calculations": {}}
    assert [x["email"] for x in anonymous.get("/api/team").json()] == ["founder@neworg.example"]


def test_new_organization_sees_nothing_from_another_new_organization(anonymous):
    other = new_browser()
    sign_up(other, email="other@otherorg.example", organization="Other Org", program="Other Program")
    assert other.post("/api/partners", json={"name": "Other's Secret Partner"}).status_code == 200
    assert other.post("/api/participants", json={"rows": [{"name": "Other Person", "email": "op@x.example"}]}).status_code == 200
    other_data = other.get("/api/cohort").json()

    sign_up(anonymous)
    mine = anonymous.get("/api/cohort")
    assert "Other" not in mine.text
    assert mine.json()["partners"] == [] and mine.json()["enrollments"] == []
    # And their things can't be changed by id.
    partner_id = other_data["partners"][0]["id"]
    assert anonymous.patch(f"/api/partners/{partner_id}", json={"name": "Taken"}).status_code == 404


def test_new_organization_cannot_reset_the_demo(anonymous, session_factory):
    sign_up(anonymous)
    assert anonymous.post("/api/reset").status_code == 403


def test_signed_up_manager_sees_their_own_organization_even_with_sign_in_off(anonymous, monkeypatch):
    monkeypatch.setattr(settings, "require_sign_in", False)
    sign_up(anonymous)
    assert anonymous.get("/api/cohort").json()["program"]["name"] == "New Program"


@pytest.mark.parametrize("email", ["admin@example.edu", " ADMIN@example.edu "])
def test_an_email_that_already_has_an_account_is_refused(anonymous, session_factory, email):
    with session_factory() as s:
        organizations = s.query(m.Organization).count()
    response = sign_up(anonymous, email=email)
    assert response.status_code == 400
    assert "already an account" in response.json()["detail"]
    with session_factory() as s:
        assert s.query(m.Organization).count() == organizations  # nothing half-made
    assert anonymous.get("/api/cohort").status_code == 401  # and not signed in


def test_an_email_from_a_new_organization_is_refused_too(anonymous):
    assert sign_up(anonymous).status_code == 200
    again = sign_up(new_browser(), organization="Copycat")
    assert again.status_code == 400


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"organizationName": "  "}, "organization's name"),
        ({"programName": ""}, "program's name"),
        ({"name": " "}, "your name"),
        ({"email": "not-an-email"}, "valid email"),
        ({"password": "short"}, "at least 10 characters"),
        ({"organizationName": "x" * 201}, "under 200"),
    ],
)
def test_clear_messages_for_bad_input(anonymous, changes, message):
    response = sign_up(anonymous, **changes)
    assert response.status_code == 400
    assert message in response.json()["detail"]


def test_someone_they_invite_joins_their_organization(anonymous, session_factory):
    founder = sign_up(anonymous).json()
    link = anonymous.post("/api/team/invites", json={"name": "Ivy Invitee", "email": "ivy@neworg.example"}).json()
    with session_factory() as s:
        organization = s.get(m.User, founder["id"]).organization_id
        assert s.get(m.User, link["member"]["id"]).organization_id == organization

    invitee = new_browser()
    info = invitee.get(f"/api/invites/{link['token']}").json()
    assert info["programName"] == "New Program"
    assert invitee.post(f"/api/invites/{link['token']}", json={"password": NEW_PASSWORD}).status_code == 200
    data = invitee.get("/api/cohort").json()
    assert data["program"]["name"] == "New Program"
    assert {x["name"] for x in data["staff"]} == {"Fran Founder", "Ivy Invitee"}
    # The demo organization doesn't see the new person.
    demo_admin = new_browser()
    demo_admin.post("/api/auth/login", json={"email": "admin@example.edu", "password": "correct horse battery"})
    assert "ivy@neworg.example" not in demo_admin.get("/api/team").text


def test_too_many_attempts_are_slowed_down(anonymous):
    for i in range(5):
        assert sign_up(anonymous, email=f"try{i}@x.example").status_code == 200
    limited = sign_up(anonymous, email="try5@x.example")
    assert limited.status_code == 429
    assert "Too many sign-up attempts" in limited.json()["detail"]
    # Refused attempts count too, and other computers aren't affected.
    assert sign_up(anonymous, email="admin@example.edu").status_code == 429
    # A new browser from the same address is still limited; a different address isn't.
    assert sign_up(new_browser(), email="try6@x.example").status_code == 429
    other_address = new_browser().post(
        "/api/auth/signup",
        headers={"X-Forwarded-For": "203.0.113.7"},
        json={"organizationName": "O", "programName": "P", "name": "N", "email": "try7@x.example",
              "password": NEW_PASSWORD},
    )
    assert other_address.status_code == 200
