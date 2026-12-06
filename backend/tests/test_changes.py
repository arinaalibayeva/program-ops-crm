"""Saving changes: small replies, no silent overwrites, and several programs."""

import datetime as dt

import pytest
from fastapi.testclient import TestClient

from app import models as m
from app.auth import hash_password
from app.config import settings
from app.main import app
from tests.conftest import PASSWORD

V = "X-Cohort-Version"


@pytest.fixture
def colleague(session_factory, client):
    """A second admin in the same organization, in their own browser."""
    with session_factory() as session:
        session.add(m.User(id="user-2", organization_id=m.DEMO_ORG_ID, name="Sam Second", email="sam@example.edu",
                           role="admin", password_hash=hash_password(PASSWORD)))
        session.commit()
    other = TestClient(app)
    assert other.post("/api/auth/login", json={"email": "sam@example.edu", "password": PASSWORD}).status_code == 200
    return other


def version(client) -> int:
    return client.get("/api/cohort").json()["version"]


def rename(client, team_id: str, name: str, at: int | None):
    headers = {V: str(at)} if at is not None else {}
    return client.patch(f"/api/teams/{team_id}", json={"name": name}, headers=headers)


# ---- Small replies ----


def test_an_up_to_date_browser_gets_only_what_changed(client):
    full = client.get("/api/cohort")
    v = full.json()["version"]
    response = client.post("/api/attendance/toggle", json={"eventId": "ev-1", "enrollmentId": "enr-1"}, headers={V: str(v)})
    body = response.json()
    assert body["base"] == v and body["version"] == v + 1
    # The change, the statuses it moved, and the timeline line for any status that changed.
    assert set(body["patch"]) <= {"attendance", "statuses", "activities"}
    assert len(response.content) < len(full.content) / 10


def test_a_browser_that_is_behind_gets_everything(client):
    v = version(client)
    client.post("/api/attendance/toggle", json={"eventId": "ev-1", "enrollmentId": "enr-1"}, headers={V: str(v)})
    # Still on the old version: the reply is the whole cohort, which catches it up.
    body = client.post("/api/attendance/toggle", json={"eventId": "ev-2", "enrollmentId": "enr-1"}, headers={V: str(v)}).json()
    assert "patch" not in body and body["version"] == v + 2 and body["teams"]


def test_without_a_version_the_reply_is_everything(client):
    body = client.post("/api/attendance/toggle", json={"eventId": "ev-1", "enrollmentId": "enr-1"}).json()
    assert body["attendance"] and body["version"] >= 1


def test_a_patch_rebuilds_the_saved_cohort(client):
    """Applying the patch to what the browser had gives exactly what's saved."""
    before = client.get("/api/cohort").json()
    body = rename(client, "team-1", "Team Renamed", before["version"]).json()
    assert body["patch"]["teams"]["rows"]["upsert"][0]["name"] == "Team Renamed"
    after = client.get("/api/cohort").json()
    teams = {t["id"]: t for t in before["teams"]}
    for row in body["patch"]["teams"]["rows"]["upsert"]:
        teams[row["id"]] = row
    assert list(teams.values()) == after["teams"]


# ---- Conflicts ----


def test_saving_over_someone_elses_change_is_refused(client, colleague):
    v = version(client)
    assert rename(colleague, "team-1", "Sam's name", v).status_code == 200
    # This browser still shows version v, so it hasn't seen Sam's change.
    refused = rename(client, "team-1", "My name", v)
    assert refused.status_code == 409
    assert "Someone else changed this team" in refused.json()["detail"]
    assert next(t for t in client.get("/api/cohort").json()["teams"] if t["id"] == "team-1")["name"] == "Sam's name"


def test_changes_to_different_things_both_save(client, colleague):
    v = version(client)
    assert rename(colleague, "team-1", "One", v).status_code == 200
    response = rename(client, "team-2", "Two", v)
    assert response.status_code == 200
    names = {t["id"]: t["name"] for t in response.json()["teams"]}
    assert names["team-1"] == "One" and names["team-2"] == "Two"


def test_your_own_quick_changes_never_clash(client):
    v = version(client)
    assert rename(client, "team-1", "First", v).status_code == 200
    # A second change sent before the first reply arrived.
    assert rename(client, "team-1", "Second", v).status_code == 200


def test_after_catching_up_the_change_saves(client, colleague):
    v = version(client)
    rename(colleague, "team-1", "Sam's name", v)
    assert rename(client, "team-1", "Mine", version(client)).status_code == 200


def test_a_check_in_moves_the_version_on(client, anonymous):
    v = version(client)
    data = client.get("/api/cohort").json()
    event = next(e for e in data["events"] if e["date"] == data["today"] and e.get("checkinToken"))
    email = next(p["email"] for p in data["people"])
    anonymous.post(f"/api/checkin/{event['checkinToken']}", json={"email": email})
    assert version(client) == v + 1


# ---- Programs ----


def test_programs_can_be_added_and_switched(client):
    programs = client.get("/api/programs").json()
    assert len(programs) == 1 and programs[0]["current"]
    sample = programs[0]["id"]

    made = client.post("/api/programs", json={"name": "Summer Course", "template": "course"})
    assert made.status_code == 200, made.text
    data = made.json()
    assert data["program"]["name"] == "Summer Course"
    assert data["enrollments"] == [] and data["requirements"], "A fresh cohort with the course's requirements."
    # Every page now works in the new program.
    assert client.get("/api/cohort").json()["program"]["name"] == "Summer Course"
    assert [p["name"] for p in client.get("/api/programs").json()] == ["Summer Course", programs[0]["name"]]

    back = client.post(f"/api/programs/{sample}/open").json()
    assert back["program"]["id"] == sample and back["enrollments"]
    assert client.get("/api/cohort").json()["program"]["id"] == sample


def test_each_person_works_in_their_own_program(client, colleague):
    client.post("/api/programs", json={"name": "Summer Course"})
    assert client.get("/api/cohort").json()["program"]["name"] == "Summer Course"
    # Sam hasn't switched, so still sees the organization's most recent program.
    assert colleague.get("/api/cohort").json()["program"]["name"] == "Summer Course"
    sample = next(p for p in colleague.get("/api/programs").json() if p["name"] != "Summer Course")
    colleague.post(f"/api/programs/{sample['id']}/open")
    assert colleague.get("/api/cohort").json()["program"]["id"] == sample["id"]
    assert client.get("/api/cohort").json()["program"]["name"] == "Summer Course"


def test_program_names_are_checked(client):
    name = client.get("/api/programs").json()[0]["name"]
    assert client.post("/api/programs", json={"name": " "}).status_code == 400
    assert client.post("/api/programs", json={"name": name.upper()}).status_code == 400
    bad = {"name": "Later", "startDate": "2027-02-01", "endDate": "2027-01-01"}
    assert client.post("/api/programs", json=bad).status_code == 400


def test_other_organizations_programs_cant_be_opened(client):
    assert client.post("/api/programs/prog-someone-else/open").status_code == 404


def test_only_managers_add_programs(colleague):
    assert colleague.post("/api/programs", json={"name": "Not allowed"}).status_code == 403


def test_past_cohorts_are_listed_per_program(client):
    client.post("/api/programs", json={"name": "Summer Course"})
    cohorts = client.get("/api/cohorts").json()
    assert len(cohorts) == 1 and cohorts[0]["current"]


# ---- Health, sign-in clean-up, cookies ----


def test_health_checks_the_database(anonymous):
    assert anonymous.get("/api/health").json() == {"ok": True}


def test_signing_in_clears_expired_sessions(session_factory, anonymous):
    with session_factory() as session:
        session.add(m.UserSession(id="old", user_id="user-admin",
                                  expires_at=dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=1)))
        session.commit()
    anonymous.post("/api/auth/login", json={"email": "admin@example.edu", "password": PASSWORD})
    with session_factory() as session:
        assert session.get(m.UserSession, "old") is None


def test_cookies_are_secure_on_an_https_site(monkeypatch):
    monkeypatch.setattr(settings, "site_url", "https://ops.example.org")
    assert settings.secure_cookies
    monkeypatch.setattr(settings, "site_url", "http://localhost:3000")
    assert not settings.secure_cookies


def test_a_demo_reset_moves_the_version_on(client):
    v = version(client)
    assert client.post("/api/reset").json()["version"] > v


def _canonical(row) -> str:
    import json
    return json.dumps(row, sort_keys=True, separators=(",", ":"))


def apply(data: dict, reply: dict) -> dict:
    """The same steps as frontend/lib/patch.ts."""
    out = {**data, "version": reply["version"]}
    for key, part in reply["patch"].items():
        if "value" in part:
            out[key] = part["value"]
        elif "remove" in part:
            out.pop(key, None)
        elif "rows" in part:
            p = part["rows"]
            by_id = {r["id"]: r for r in data.get(key, [])}
            gone = set(p.get("remove", []))
            added = [r["id"] for r in p["upsert"] if r["id"] not in by_id]
            for i in gone:
                by_id.pop(i, None)
            by_id.update({r["id"]: r for r in p["upsert"]})
            ids = p.get("order") or [r["id"] for r in data.get(key, []) if r["id"] not in gone] + added
            out[key] = [by_id[i] for i in ids]
        elif "marks" in part:
            dropped = {_canonical(r) for r in part["marks"]["drop"]}
            out[key] = [r for r in data.get(key, []) if _canonical(r) not in dropped] + part["marks"]["add"]
        elif "statuses" in part:
            statuses = {k: dict(v) for k, v in data.get(key, {}).items()}
            for name, change in part["statuses"].items():
                statuses.setdefault(name, {}).update(change["set"])
                for i in change.get("remove", []):
                    statuses[name].pop(i, None)
            out[key] = statuses
    return out


def same(a: dict, b: dict) -> bool:
    """Equal, except that marks (rows without ids) may come in another order."""
    def norm(d):
        return {k: sorted(map(_canonical, v)) if isinstance(v, list) and v and "id" not in v[0] else v for k, v in d.items()}
    return norm(a) == norm(b)


def test_patches_rebuild_the_cohort_through_many_kinds_of_change(client):
    data = client.get("/api/cohort").json()
    steps = [
        lambda: client.post("/api/attendance/toggle", json={"eventId": "ev-1", "enrollmentId": "enr-1"}, headers={V: str(data["version"])}),
        lambda: client.post("/api/teams", json={"id": "team-new", "name": "Brand New"}, headers={V: str(data["version"])}),
        lambda: client.patch("/api/teams/team-2", json={"name": "Renamed"}, headers={V: str(data["version"])}),
        lambda: client.delete(
            "/api/teams/" + next(t["id"] for t in data["teams"] if t["name"] == "Brand New"), headers={V: str(data["version"])}
        ),
        lambda: client.post("/api/notes", json={"id": "note-new", "subjectType": "participant", "subjectId": "enr-2", "body": "Hi"}, headers={V: str(data["version"])}),
        lambda: client.post("/api/attendance/toggle", json={"eventId": "ev-1", "enrollmentId": "enr-1"}, headers={V: str(data["version"])}),
    ]
    patches = 0
    for step in steps:
        response = step()
        assert response.status_code == 200, response.text
        reply = response.json()
        if "patch" in reply:
            patches += 1
            data = apply(data, reply)
        else:
            data = reply
        assert same(data, client.get("/api/cohort").json())
    assert patches >= 4
