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


# ---- Teams ----


def test_rename_a_team(client):
    data = client.patch("/api/teams/team-1", json={"name": "  Lighthouse "}).json()
    assert next(t for t in data["teams"] if t["id"] == "team-1")["name"] == "Lighthouse"
    other = data["teams"][1]["name"]
    refused = client.patch("/api/teams/team-1", json={"name": other.upper()})
    assert refused.status_code == 400 and "already a team" in refused.json()["detail"]
    assert client.patch("/api/teams/team-1", json={"name": " "}).status_code == 400
    # Keeping its own name in other capitals is fine.
    assert client.patch("/api/teams/team-1", json={"name": "LIGHTHOUSE"}).status_code == 200


def test_set_team_members_keeps_history(client):
    before = client.get("/api/cohort").json()
    other_team = before["teams"][1]["id"]
    mover = next(x["enrollmentId"] for x in before["memberships"] if x["teamId"] == other_team and not x.get("endDate"))
    current = [x["enrollmentId"] for x in before["memberships"] if x["teamId"] == "team-1" and not x.get("endDate")]
    leaving = current[0]

    data = client.put("/api/teams/team-1/members", json={"enrollmentIds": [*current[1:], mover]}).json()
    assert active_team(data, mover) == "team-1"
    assert active_team(data, leaving) is None
    # The old memberships are ended, not deleted.
    today = data["today"]
    ended = [x for x in data["memberships"] if x["enrollmentId"] in (mover, leaving) and x.get("endDate")]
    assert {x["endDate"] for x in ended} == {today}
    assert {x["teamId"] for x in ended} == {"team-1", other_team}


def test_set_team_members_refuses_unknown_people(client):
    assert client.put("/api/teams/team-1/members", json={"enrollmentIds": ["enr-nope"]}).status_code == 404


def test_delete_a_team(client, session_factory):
    client.post("/api/notes", json={"subjectType": "team", "subjectId": "team-1", "body": "About Harbor"})
    data = client.delete("/api/teams/team-1").json()
    assert "team-1" not in {t["id"] for t in data["teams"]}
    assert not [x for x in data["memberships"] if x["teamId"] == "team-1"]
    assert not [n for n in data["notes"] if n["subjectId"] == "team-1"]
    # Its members are still in the cohort, now without a team.
    assert "enr-1" in {e["id"] for e in data["enrollments"]}
    assert active_team(data, "enr-1") is None
    assert client.delete("/api/teams/team-1").status_code == 404


def test_teams_of_another_organization_are_out_of_reach(client):
    other = TestClient(app)
    sign_up(other)
    team_id = other.post("/api/teams", json={"name": "Otters"}).json()["teams"][0]["id"]
    assert client.patch(f"/api/teams/{team_id}", json={"name": "Mine"}).status_code == 404
    assert client.put(f"/api/teams/{team_id}/members", json={"enrollmentIds": []}).status_code == 404
    assert client.delete(f"/api/teams/{team_id}").status_code == 404
    # And the other way round: they can't put the demo's people on their team.
    assert other.put(f"/api/teams/{team_id}/members", json={"enrollmentIds": ["enr-1"]}).status_code == 404


# ---- Next cohort ----


def next_cohort(client, **changes):
    body = {"name": "Spring 2027", "startDate": "2027-01-11", "endDate": "2027-05-07", **changes}
    return client.post("/api/cohorts", json=body)


def test_start_next_cohort_with_copies(client):
    before = client.get("/api/cohort").json()
    response = next_cohort(client, copyRequirements=True, copyEvents=True, carryParticipants=True)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["cohort"]["name"] == "Spring 2027"
    assert client.get("/api/cohort").json()["cohort"]["id"] == data["cohort"]["id"]  # it's current now

    gap = dt.date(2027, 1, 11) - dt.date.fromisoformat(before["cohort"]["startDate"])
    assert [r["name"] for r in data["requirements"]] == [r["name"] for r in before["requirements"]]
    old_due = next(r for r in before["requirements"] if r["id"] == "req-6")["params"]["dueDate"]
    new_due = next(r for r in data["requirements"] if r["name"] == "User research plan")["params"]["dueDate"]
    assert dt.date.fromisoformat(new_due) == dt.date.fromisoformat(old_due) + gap

    assert len(data["events"]) == len(before["events"])
    assert not {e["checkinToken"] for e in data["events"]} & {e["checkinToken"] for e in before["events"]}
    assert data["events"][0]["date"] == (dt.date.fromisoformat(before["events"][0]["date"]) + gap).isoformat()

    active = [e for e in before["enrollments"] if e["status"] == "active"]
    assert len(data["enrollments"]) == len(active)
    assert {e["personId"] for e in data["enrollments"]} == {e["personId"] for e in active}
    # Teams, attendance and ticked requirements start fresh; partners and fields carry over.
    assert data["teams"] == [] and data["attendance"] == [] and data["completions"] == []
    assert len(data["partners"]) == len(before["partners"]) and len(data["fields"]) == len(before["fields"])


def test_start_next_cohort_empty(client):
    data = next_cohort(client, copyRequirements=False).json()
    assert data["requirements"] == [] and data["events"] == [] and data["enrollments"] == []


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"name": " "}, "Enter a name"),
        ({"name": "fall 2026"}, "already has a cohort"),
        ({"endDate": "2027-01-01"}, "end date must be after"),
        ({"startDate": "2026-08-01", "endDate": "2026-12-01"}, "must start after"),
    ],
)
def test_next_cohort_checks(client, changes, message):
    response = next_cohort(client, **changes)
    assert response.status_code == 400 and message in response.json()["detail"]


def test_only_managers_start_cohorts(client, session_factory):
    with session_factory() as s:
        s.get(m.User, "user-admin").role = "admin"
        s.commit()
    assert next_cohort(client).status_code == 403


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


# ---- Handing over ----


def test_hand_over_the_manager_role(client):
    token = client.post("/api/team/invites", json={"name": "Ivy", "email": "ivy@example.edu"}).json()
    refused = client.post("/api/team/handover", json={"userId": token["member"]["id"]})
    assert refused.status_code == 400 and "accept their invite" in refused.json()["detail"]
    TestClient(app).post(f"/api/invites/{token['token']}", json={"password": NEW_PASSWORD})

    members = client.post("/api/team/handover", json={"userId": token["member"]["id"]}).json()
    roles = {x["email"]: x["role"] for x in members}
    assert roles["ivy@example.edu"] == "manager" and roles["admin@example.edu"] == "admin"
    # The old manager can't manage access any more.
    assert client.post("/api/team/handover", json={"userId": token["member"]["id"]}).status_code == 403


# ---- Export and delete ----


def test_export_has_everything_but_secrets(client):
    next_cohort(client)
    response = client.get("/api/organization/export")
    assert response.status_code == 200
    assert "attachment" in response.headers["content-disposition"]
    data = response.json()
    assert data["organization"]["id"] == m.DEMO_ORG_ID
    assert [c["cohort"]["name"] for c in data["cohorts"]] == ["Fall 2026", "Spring 2027"]
    assert len(data["cohorts"][0]["enrollments"]) == 120
    assert "scrypt" not in response.text and "passwordHash" not in response.text


def test_only_managers_export(client, session_factory):
    with session_factory() as s:
        s.get(m.User, "user-admin").role = "admin"
        s.commit()
    assert client.get("/api/organization/export").status_code == 403


def test_delete_an_organization(anonymous, client, session_factory):
    browser = TestClient(app)
    sign_up(browser, organization="Gone Soon")
    org_id = browser.get("/api/cohort").json()["organization"]["id"]
    browser.post("/api/teams", json={"name": "Otters"})
    browser.post("/api/participants", json={"rows": [{"name": "Pat", "email": "pat@x.example", "team": "Otters"}]})
    browser.post("/api/team/invites", json={"name": "Ivy", "email": "ivy@gone.example"})

    wrong_name = browser.post("/api/organization/delete", json={"organizationName": "Gone", "password": NEW_PASSWORD})
    assert wrong_name.status_code == 400
    wrong_password = browser.post("/api/organization/delete", json={"organizationName": "gone soon", "password": "nope"})
    assert wrong_password.status_code == 400

    response = browser.post("/api/organization/delete", json={"organizationName": "gone soon", "password": NEW_PASSWORD})
    assert response.status_code == 204
    assert browser.get("/api/cohort").status_code == 401  # signed out
    with session_factory() as s:
        assert s.get(m.Organization, org_id) is None
        assert s.query(m.User).filter(m.User.organization_id == org_id).count() == 0
        assert s.query(m.Person).filter(m.Person.organization_id == org_id).count() == 0
        assert s.query(m.Program).filter(m.Program.organization_id == org_id).count() == 0
    # The email is free again, and the demo is untouched.
    sign_up(TestClient(app), organization="Back Again")
    assert len(client.get("/api/cohort").json()["enrollments"]) == 120


def test_the_demo_cannot_be_deleted(client):
    response = client.post("/api/organization/delete", json={"organizationName": m.DEMO_ORG_NAME, "password": PASSWORD})
    assert response.status_code == 400 and "demo" in response.json()["detail"]


# ---- Team size while a team is being put together ----


def test_new_teams_are_not_failing_their_size_rule(anonymous):
    sign_up(anonymous, template="fellowship")  # needs teams of at least 3
    for name, email in [("Ada", "ada@x.example"), ("Grace", "grace@x.example")]:
        anonymous.post("/api/participants", json={"rows": [{"name": name, "email": email}]})
    data = anonymous.post("/api/teams", json={"name": "Otters"}).json()
    team = data["teams"][0]["id"]
    people = [e["id"] for e in data["enrollments"]]

    def size_result():
        status = anonymous.get("/api/statuses").json()["teams"][team]
        return next(r for r in status["results"] if r["reason"].count("member"))

    empty = size_result()
    assert (empty["status"], empty["reason"]) == ("on_track", "No members yet (needs 3)")

    anonymous.put(f"/api/teams/{team}/members", json={"enrollmentIds": people})
    growing = size_result()
    assert (growing["status"], growing["reason"]) == ("at_risk", "2 of 3 members so far")

    # Someone who joined today and leaves today never really joined, so it's still growing.
    anonymous.put(f"/api/teams/{team}/members", json={"enrollmentIds": people[:1]})
    assert size_result()["status"] == "at_risk"


def test_teams_that_lose_members_cannot_meet_their_size_rule(client, session_factory):
    client.post("/api/requirements", json={"name": "Team of 6", "scope": "team", "type": "team_min_size",
                                           "params": {"minActive": 6}})
    data = client.get("/api/cohort").json()
    members = [x["enrollmentId"] for x in data["memberships"] if x["teamId"] == "team-1" and not x.get("endDate")]
    client.put("/api/teams/team-1/members", json={"enrollmentIds": members[1:]})
    status = client.get("/api/statuses").json()["teams"]["team-1"]
    result = next(r for r in status["results"] if r["reason"].startswith("Down to"))
    # Late, not lost: adding someone fixes it.
    assert result["status"] == "late" and result["nextStep"]


# ---- Importing participant fields ----


def test_import_keeps_field_values(anonymous):
    sign_up(anonymous, template="hackathon")
    fields = {f["label"]: f["id"] for f in anonymous.get("/api/cohort").json()["fields"]}
    row = {"name": "Ada", "email": "ada@x.example", "fields": {
        fields["Skills"]: ["Design", "Data"], fields["T-shirt size"]: "M", fields["Dietary needs"]: "Vegan",
        "field-from-elsewhere": "dropped",
    }}
    data = anonymous.post("/api/participants", json={"rows": [row]}).json()["data"]
    saved = data["enrollments"][0]["fields"]
    assert saved == {fields["Skills"]: ["Design", "Data"], fields["T-shirt size"]: "M", fields["Dietary needs"]: "Vegan"}


@pytest.mark.parametrize(
    ("label", "value"),
    [("T-shirt size", "Huge"), ("Skills", ["Juggling"]), ("T-shirt size", 3)],
)
def test_import_refuses_values_that_dont_fit(anonymous, label, value):
    sign_up(anonymous, template="hackathon")
    fields = {f["label"]: f["id"] for f in anonymous.get("/api/cohort").json()["fields"]}
    row = {"name": "Ada", "email": "ada@x.example", "fields": {fields[label]: value}}
    response = anonymous.post("/api/participants", json={"rows": [row]})
    assert response.status_code == 400 and label in response.json()["detail"]
    assert anonymous.get("/api/cohort").json()["enrollments"] == []  # nothing half-imported


def test_import_needs_required_fields(client):
    field = client.post("/api/fields", json={"label": "Student ID", "type": "text", "required": True}).json()["fields"]
    field_id = next(f["id"] for f in field if f["label"] == "Student ID")
    missing = client.post("/api/participants", json={"rows": [{"name": "Ada", "email": "ada@x.example"}]})
    assert missing.status_code == 400 and "Student ID" in missing.json()["detail"]
    ok = client.post("/api/participants", json={"rows": [{"name": "Ada", "email": "ada@x.example",
                                                          "fields": {field_id: "S123"}}]})
    assert ok.json()["added"] == 1


# ---- Excusing from a status card ----


def test_excuse_a_team_and_take_it_back(client):
    body = {"requirementId": "req-6", "subjectId": "team-1", "excused": True, "reason": " Partner paused "}
    data = client.put("/api/exemptions", json=body).json()
    assert {"requirementId": "req-6", "subjectId": "team-1", "reason": "Partner paused"} in data["exemptions"]
    status = client.get("/api/statuses").json()["teams"]["team-1"]
    assert next(r for r in status["results"] if r["requirementId"] == "req-6")["excused"] is True

    data = client.put("/api/exemptions", json={**body, "excused": False}).json()
    assert not [x for x in data["exemptions"] if x["subjectId"] == "team-1" and x["requirementId"] == "req-6"]


def test_excuses_must_fit_the_requirement(client):
    # req-6 is for teams, so a participant can't be excused from it.
    assert client.put("/api/exemptions", json={"requirementId": "req-6", "subjectId": "enr-1", "excused": True}).status_code == 404
    assert client.put("/api/exemptions", json={"requirementId": "req-nope", "subjectId": "team-1", "excused": True}).status_code == 404


# ---- Looking at past cohorts ----


def test_list_and_view_past_cohorts(client):
    old = client.get("/api/cohort").json()
    new = next_cohort(client).json()
    listed = client.get("/api/cohorts").json()
    assert [(c["name"], c["current"]) for c in listed] == [("Spring 2027", True), ("Fall 2026", False)]

    past = client.get(f"/api/cohorts/{old['cohort']['id']}").json()
    assert past["cohort"]["name"] == "Fall 2026" and len(past["enrollments"]) == 120
    # Changes still go to the current cohort.
    assert client.get("/api/cohort").json()["cohort"]["id"] == new["cohort"]["id"]


def test_other_organizations_cohorts_are_out_of_reach(client):
    other = TestClient(app)
    sign_up(other)
    demo_cohort = client.get("/api/cohort").json()["cohort"]["id"]
    assert other.get(f"/api/cohorts/{demo_cohort}").status_code == 404
    assert other.get(f"/api/cohorts/{demo_cohort}/history").status_code == 404
    # The demo's own admin can look at its history.
    assert client.get(f"/api/cohorts/{demo_cohort}/history").json() == client.get("/api/history").json()
    assert demo_cohort not in {c["id"] for c in other.get("/api/cohorts").json()}
    assert other.get("/api/cohorts/cohort-nope").status_code == 404
