"""Each organization's own date and time zone, program settings, and teams made by hand."""

import datetime as dt

import pytest
from fastapi.testclient import TestClient

from app.auth import clear_signup_limits
from app.clock import today_in
from app.config import settings
from app.main import app

PASSWORD = "a long new password"
# Far apart, so they're often on different dates.
EAST, WEST = "Pacific/Kiritimati", "Pacific/Pago_Pago"


@pytest.fixture(autouse=True)
def fresh_limits():
    clear_signup_limits()
    yield
    clear_signup_limits()


def new_org(browser: TestClient, email="boss@neworg.example", timezone: str | None = EAST) -> dict:
    body = {"organizationName": "New Org", "programName": "New Program", "name": "Bo Boss",
            "email": email, "password": PASSWORD, "timezone": timezone}
    assert browser.post("/api/auth/signup", json=body).status_code == 200
    return browser.get("/api/cohort").json()


# ---- Today ----


def test_the_demo_keeps_its_fixed_date(client):
    data = client.get("/api/cohort").json()
    assert data["today"] == settings.demo_today.isoformat()
    assert data["organization"]["id"] == "org-demo"


@pytest.mark.parametrize("timezone", [EAST, WEST, "UTC"])
def test_a_new_organization_uses_the_real_date_where_it_runs(anonymous, timezone):
    data = new_org(anonymous, timezone=timezone)
    assert data["organization"]["timezone"] == timezone
    assert data["today"] == today_in(timezone).isoformat()
    assert data["cohort"]["startDate"] == data["today"]  # the first cohort starts today


@pytest.mark.parametrize("timezone", [None, "", "Not/AZone", "../etc"])
def test_a_missing_or_unknown_time_zone_falls_back_to_utc(anonymous, timezone):
    assert new_org(anonymous, timezone=timezone)["organization"]["timezone"] == "UTC"


def test_check_in_opens_on_the_programs_own_date(anonymous):
    data = new_org(anonymous)
    added = anonymous.post("/api/participants", json={"rows": [{"name": "Cleo Check", "email": "cleo@x.example"}]})
    assert added.json()["added"] == 1
    today = dt.date.fromisoformat(data["today"])
    tomorrow = today + dt.timedelta(days=1)
    anonymous.post("/api/events", json={"title": "Today", "category": "workshop", "date": today.isoformat()})
    anonymous.post("/api/events", json={"title": "Tomorrow", "category": "workshop", "date": tomorrow.isoformat()})
    token = {e["title"]: e["checkinToken"] for e in anonymous.get("/api/cohort").json()["events"]}
    assert anonymous.get(f"/api/checkin/{token['Today']}").json()["today"] == data["today"]
    check_in = {"email": "cleo@x.example"}
    assert anonymous.post(f"/api/checkin/{token['Today']}", json=check_in).json()["status"] == "checked_in"
    assert anonymous.post(f"/api/checkin/{token['Tomorrow']}", json=check_in).json()["status"] == "not_open"


# ---- Program settings ----


def test_a_manager_can_change_names_dates_and_time_zone(anonymous):
    new_org(anonymous)
    response = anonymous.patch("/api/settings", json={
        "organizationName": " Renamed Org ", "programName": "Renamed Program", "cohortName": "Spring 2027",
        "startDate": "2027-01-11", "endDate": "2027-05-07", "timezone": WEST,
    })
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["organization"] == {**data["organization"], "name": "Renamed Org", "timezone": WEST}
    assert data["program"]["name"] == "Renamed Program"
    assert (data["cohort"]["name"], data["cohort"]["startDate"], data["cohort"]["endDate"]) == (
        "Spring 2027", "2027-01-11", "2027-05-07",
    )
    assert data["today"] == today_in(WEST).isoformat()


def test_only_the_fields_sent_change(anonymous):
    before = new_org(anonymous)
    data = anonymous.patch("/api/settings", json={"programName": "Just This"}).json()
    assert data["program"]["name"] == "Just This"
    assert data["cohort"] == before["cohort"] and data["organization"] == before["organization"]


@pytest.mark.parametrize(
    ("patch", "message"),
    [
        ({"organizationName": "  "}, "organization's name"),
        ({"programName": ""}, "program's name"),
        ({"cohortName": None}, "name for this cohort"),
        ({"startDate": "2027-05-07", "endDate": "2027-01-11"}, "end date must be after"),
        ({"endDate": None}, "start and an end date"),
        ({"timezone": "Mars/Olympus"}, "time zone"),
        ({"programName": "Good name", "timezone": "Nope"}, "time zone"),
    ],
)
def test_bad_settings_are_refused_and_nothing_changes(anonymous, patch, message):
    before = new_org(anonymous)
    response = anonymous.patch("/api/settings", json=patch)
    assert response.status_code == 400
    assert message in response.json()["detail"]
    after = anonymous.get("/api/cohort").json()
    assert (after["organization"], after["program"], after["cohort"]) == (
        before["organization"], before["program"], before["cohort"],
    )


def test_only_managers_can_change_settings(anonymous):
    new_org(anonymous)
    link = anonymous.post("/api/team/invites", json={"name": "Ada Admin", "email": "ada@neworg.example"}).json()
    admin = TestClient(app)
    assert admin.post(f"/api/invites/{link['token']}", json={"password": PASSWORD}).status_code == 200
    assert admin.patch("/api/settings", json={"programName": "Not allowed"}).status_code == 403
    assert admin.get("/api/cohort").json()["program"]["name"] == "New Program"


def test_settings_only_change_your_own_organization(client):
    other = TestClient(app)
    new_org(other)
    other.patch("/api/settings", json={"programName": "Theirs", "organizationName": "Theirs"})
    data = client.get("/api/cohort").json()
    assert data["program"]["name"] == "Civic Projects"
    assert data["organization"]["name"] != "Theirs"


# ---- Teams made by hand ----


def test_a_team_can_be_made_and_people_put_on_it(anonymous):
    new_org(anonymous)
    data = anonymous.post("/api/teams", json={"name": "  Team Otter "}).json()
    assert [t["name"] for t in data["teams"]] == ["Team Otter"]
    team_id = data["teams"][0]["id"]

    added = anonymous.post("/api/participants", json={"rows": [{"name": "Pia", "email": "pia@x.example"}]}).json()
    enrollment = added["data"]["enrollments"][0]
    draft = {"name": "Pia", "email": "pia@x.example", "fields": {}, "teamId": team_id,
             "attendedEventIds": [], "completions": {}, "exemptions": {}}
    data = anonymous.put(f"/api/participants/{enrollment['id']}", json=draft).json()
    assert [(m["enrollmentId"], m["teamId"]) for m in data["memberships"]] == [(enrollment["id"], team_id)]


def test_the_browsers_id_is_kept_so_it_can_link_straight_away(anonymous):
    new_org(anonymous)
    data = anonymous.post("/api/teams", json={"id": "team-abc12345", "name": "Heron"}).json()
    assert data["teams"][0]["id"] == "team-abc12345"


@pytest.mark.parametrize(("name", "message"), [("", "Enter a team name"), ("x" * 201, "under 200"),
                                                ("team otter", "already a team")])
def test_bad_team_names_are_refused(anonymous, name, message):
    new_org(anonymous)
    anonymous.post("/api/teams", json={"name": "Team Otter"})
    response = anonymous.post("/api/teams", json={"name": name})
    assert response.status_code == 400
    assert message in response.json()["detail"]


def test_the_same_team_name_is_fine_in_another_organization(client):
    other = TestClient(app)
    new_org(other)
    demo_teams = client.get("/api/cohort").json()["teams"]
    name = demo_teams[0]["name"]
    data = other.post("/api/teams", json={"name": name})
    assert data.status_code == 200
    assert [t["name"] for t in data.json()["teams"]] == [name]
    assert client.get("/api/cohort").json()["teams"] == demo_teams
