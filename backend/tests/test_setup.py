"""The sign-up questions shape an organization's words and features."""

from fastapi.testclient import TestClient

from app.main import app

PASSWORD = "a long enough password"

SETUP = {
    "kind": "course",
    "terms": {
        "participant": {"one": "Student", "many": "Students"},
        "team": {"one": "Group", "many": "Groups"},
        "staff": {"one": "TA", "many": "TAs"},
        "partner": {"one": "Client", "many": "Clients"},
    },
    "features": {"teams": False, "partners": False, "forms": True},
    "timeFormat": "24h",
}


def sign_up(anonymous, email: str, **extra) -> TestClient:
    body = {
        "organizationName": "Riverside University", "programName": "CS 101", "name": "Dr. Lee",
        "email": email, "password": PASSWORD, "template": "course", **extra,
    }
    response = anonymous.post("/api/auth/signup", json=body)
    assert response.status_code == 200, response.text
    return anonymous


def test_answers_are_saved_and_sent_with_the_cohort(anonymous):
    client = sign_up(anonymous, "lee@riverside.edu", setup=SETUP)
    data = client.get("/api/cohort").json()
    assert data["organization"]["setup"] == SETUP


def test_without_teams_the_template_has_no_team_rules(anonymous):
    client = sign_up(anonymous, "lee@riverside.edu", setup=SETUP)
    requirements = client.get("/api/cohort").json()["requirements"]
    assert requirements, "The course template still adds requirements."
    assert all(r["scope"] == "participant" for r in requirements)
    assert "Team of at least 3" not in {r["name"] for r in requirements}
    # The team's final project became an individual one.
    assert "Final project" in {r["name"] for r in requirements}


def test_older_organizations_get_the_defaults(client):
    setup = client.get("/api/cohort").json()["organization"]["setup"]
    assert setup["terms"]["participant"] == {"one": "Participant", "many": "Participants"}
    assert setup["features"] == {"teams": True, "partners": True, "forms": True}
    assert setup["timeFormat"] == "12h"


def test_settings_can_change_the_answers(client):
    response = client.patch("/api/settings", json={"setup": SETUP})
    assert response.status_code == 200, response.text
    assert client.get("/api/cohort").json()["organization"]["setup"] == SETUP


def test_words_cant_be_blank(anonymous):
    blank = {**SETUP, "terms": {**SETUP["terms"], "team": {"one": " ", "many": "Groups"}}}
    body = {
        "organizationName": "Riverside", "programName": "CS", "name": "Lee",
        "email": "lee@riverside.edu", "password": PASSWORD, "setup": blank,
    }
    assert anonymous.post("/api/auth/signup", json=body).status_code == 422
