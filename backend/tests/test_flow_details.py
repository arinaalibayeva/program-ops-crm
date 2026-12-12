"""The program flow's loose ends: public saves carrying the day forward right
away, deadlines taking no check-ins, a replaced cohort's pages for looking
back only, partner contact counted by the program's own day, and team
hand-ins by a member of the team."""

import datetime as dt

from sqlalchemy import select

from app import models as m
from app.clock import day_of
from app.config import settings
from app.services import google_calendar

TODAY_EVENT = "chk-ev-9-today"  # the sample event on the demo's "today"


def cohort(client) -> dict:
    return client.get("/api/cohort").json()


def a_flagged_team_deadline(data: dict) -> tuple[str, str]:
    for team_id, status in data["statuses"]["teams"].items():
        for r in status["results"]:
            req = next(x for x in data["requirements"] if x["id"] == r["requirementId"])
            if req["type"] == "complete_by" and r["status"] in ("at_risk", "late"):
                return team_id, req["id"]
    raise AssertionError("No team has a flagged deadline in the sample.")


def team_token(data: dict, team_id: str) -> str:
    return next(t["accessToken"] for t in data["teams"] if t["id"] == team_id)


# ---- Public saves carry the day forward ----


def test_a_hand_in_closes_the_nudge_and_logs_the_change_at_once(client, anonymous, session_factory):
    data = cohort(client)
    team_id, req_id = a_flagged_team_deadline(data)
    client.post("/api/nudges", json={"subjectId": team_id, "requirementId": req_id})
    token = team_token(data, team_id)
    member = anonymous.get(f"/api/p/{token}").json()["members"][0]
    response = anonymous.post(f"/api/p/{token}/submit", json={"requirementId": req_id, "text": "Done", "name": member})
    assert response.status_code == 200

    # Straight from the database: no staff member has opened the program since.
    with session_factory() as session:
        nudge = session.scalars(
            select(m.Nudge).where(m.Nudge.subject_id == team_id, m.Nudge.requirement_id == req_id)
        ).first()
        assert nudge.outcome == "resolved"
        assert nudge.resolved_on == dt.date.fromisoformat(data["today"])
        kinds = set(session.scalars(select(m.Activity.kind).where(m.Activity.subject_id == team_id)))
    assert {"submission", "nudge_resolved"} <= kinds


def test_every_public_save_carries_the_day_forward(client, anonymous, monkeypatch):
    data = cohort(client)
    calls = []
    monkeypatch.setattr(google_calendar, "sync_quietly", lambda session, program_id: calls.append(program_id))

    # Checking in with an email.
    anonymous.post(f"/api/checkin/{TODAY_EVENT}", json={"email": "andrei.farouk@example.edu"})
    assert len(calls) == 1
    # Checking in from a personal page.
    event = next(e for e in data["events"] if e["checkinToken"] == TODAY_EVENT)
    token = next(e["accessToken"] for e in data["enrollments"] if e["status"] == "active" and e["id"] != "enr-1")
    anonymous.post(f"/api/p/{token}/checkin", json={"eventId": event["id"]})
    assert len(calls) == 2


def test_a_wrong_email_saves_nothing_and_carries_nothing(client, anonymous, monkeypatch):
    calls = []
    monkeypatch.setattr(google_calendar, "sync_quietly", lambda session, program_id: calls.append(program_id))
    anonymous.post(f"/api/checkin/{TODAY_EVENT}", json={"email": "nobody@example.edu"})
    assert calls == []


# ---- Deadlines take no check-ins ----


def a_deadline(client, session_factory, code: bool = False) -> dict:
    """A deadline on the demo's today; with `code`, an old one given a code before codes were left off."""
    client.post("/api/events", json={"title": "Report due", "category": "deadline", "date": cohort(client)["today"]})
    event = next(e for e in cohort(client)["events"] if e["title"] == "Report due")
    if code:
        with session_factory() as session:
            session.get(m.Event, event["id"]).checkin_code = "DEADLN"
            session.commit()
        event["checkinCode"] = "DEADLN"
    return event


def test_a_deadline_gets_no_code(client, session_factory):
    event = a_deadline(client, session_factory)
    assert not event.get("checkinCode")
    assert client.post(f"/api/events/{event['id']}/new-code").status_code == 400


def test_a_deadline_cannot_be_checked_in_to(client, anonymous, session_factory):
    event = a_deadline(client, session_factory, code=True)
    email = {"email": "andrei.farouk@example.edu"}
    assert anonymous.get(f"/api/checkin/{event['checkinToken']}").status_code == 404
    assert anonymous.post(f"/api/checkin/{event['checkinToken']}", json=email).status_code == 404
    assert anonymous.get("/api/checkin/code/DEADLN").status_code == 404
    token = next(e["accessToken"] for e in cohort(client)["enrollments"] if e["status"] == "active")
    refused = anonymous.post(f"/api/p/{token}/checkin", json={"eventId": event["id"]})
    assert refused.status_code == 400
    assert not any(a["eventId"] == event["id"] for a in cohort(client)["attendance"])


# ---- A replaced cohort is for looking back ----


def start_a_newer_cohort(session_factory) -> None:
    with session_factory() as session:
        old = session.scalars(select(m.Cohort)).first()
        session.add(m.Cohort(id="cohort-next", program_id=old.program_id, name="Next term",
                             start_date=old.end_date + dt.timedelta(days=30),
                             end_date=old.end_date + dt.timedelta(days=150)))
        session.commit()


def test_a_replaced_cohorts_page_still_opens_but_takes_nothing(client, anonymous, session_factory):
    data = cohort(client)
    team_id, req_id = a_flagged_team_deadline(data)
    token = team_token(data, team_id)
    member = anonymous.get(f"/api/p/{token}").json()["members"][0]
    enrollment = next(e for e in data["enrollments"] if e["status"] == "active")
    event = next(e for e in data["events"] if e["checkinToken"] == TODAY_EVENT)

    start_a_newer_cohort(session_factory)

    page = anonymous.get(f"/api/p/{token}").json()
    assert page["ended"] is True
    assert not any(d["canSubmit"] for d in page["deadlines"])
    refused = anonymous.post(f"/api/p/{token}/submit", json={"requirementId": req_id, "text": "Late", "name": member})
    assert refused.status_code == 400 and "ended" in refused.json()["detail"]

    own = anonymous.get(f"/api/p/{enrollment['accessToken']}").json()
    assert not any(e["canCheckIn"] for e in own["events"])
    checkin = anonymous.post(f"/api/p/{enrollment['accessToken']}/checkin", json={"eventId": event["id"]})
    assert checkin.status_code == 400


def test_the_current_cohorts_page_is_not_ended(client, anonymous):
    enrollment = next(e for e in cohort(client)["enrollments"] if e["status"] == "active")
    assert anonymous.get(f"/api/p/{enrollment['accessToken']}").json()["ended"] is False


# ---- Partner contact by the program's day ----


def test_a_note_counts_by_its_day_where_the_program_runs(session_factory, monkeypatch):
    monkeypatch.setattr(settings, "demo_today", None)
    with session_factory() as session:
        c = session.scalars(select(m.Cohort)).first()
        session.get(m.Organization, m.DEMO_ORG_ID).timezone = "America/Los_Angeles"
        session.flush()
        # 3am in London's winter is still the evening before in California.
        late = dt.datetime(2026, 11, 20, 3, 0, tzinfo=dt.timezone.utc)
        assert day_of(session, c, late) == dt.date(2026, 11, 19)
        # Stored without a zone, as SQLite does: read as UTC.
        assert day_of(session, c, late.replace(tzinfo=None)) == dt.date(2026, 11, 19)


def test_nothing_counts_as_later_than_the_programs_today(session_factory):
    with session_factory() as session:
        c = session.scalars(select(m.Cohort)).first()
        written_now = dt.datetime.now(dt.timezone.utc)
        assert day_of(session, c, written_now) == settings.demo_today


def test_a_note_on_the_day_of_the_nudge_does_not_close_it(client):
    data = cohort(client)
    partner = data["partners"][2]["id"]
    client.post("/api/nudges", json={"subjectId": partner})
    client.post("/api/notes", json={"subjectType": "partner", "subjectId": partner, "body": "Emailed them the nudge."})
    nudge = next(n for n in cohort(client)["nudges"] if n["subjectId"] == partner and n["sentOn"] == data["today"])
    assert not nudge.get("resolvedOn")


# ---- A team hands in as one of its members ----


def test_a_team_hand_in_names_a_member(client, anonymous):
    data = cohort(client)
    team_id, req_id = a_flagged_team_deadline(data)
    token = team_token(data, team_id)
    page = anonymous.get(f"/api/p/{token}").json()
    first = page["members"][0]

    nobody = anonymous.post(f"/api/p/{token}/submit", json={"requirementId": req_id, "text": "Here"})
    assert nobody.status_code == 400 and "Choose" in nobody.json()["detail"]
    stranger = anonymous.post(f"/api/p/{token}/submit", json={"requirementId": req_id, "text": "Here", "name": "Mallory"})
    assert stranger.status_code == 400

    assert anonymous.post(f"/api/p/{token}/submit", json={
        "requirementId": req_id, "text": "Here", "name": first.lower(),
    }).status_code == 200
    handed = next(x for x in cohort(client)["submissions"] if x["subjectId"] == team_id and x["requirementId"] == req_id)
    # Staff see the member's full name, which the team page never shows.
    full = [p["name"] for p in data["people"] if p["name"].split(" ")[0] == first]
    assert handed["submittedBy"] in full or handed["submittedBy"] == first
    assert handed["submittedBy"] != "Mallory"


def test_someone_who_left_the_team_cannot_hand_in_for_it(client, anonymous, session_factory):
    data = cohort(client)
    team_id, req_id = a_flagged_team_deadline(data)
    token = team_token(data, team_id)
    with session_factory() as session:
        membership = session.scalars(
            select(m.TeamMembership).where(m.TeamMembership.team_id == team_id, m.TeamMembership.end_date.is_(None))
        ).first()
        membership.end_date = dt.date.fromisoformat(data["today"]) - dt.timedelta(days=1)
        person = session.get(m.Person, session.get(m.Enrollment, membership.enrollment_id).person_id).name
        session.commit()
    others = [n for n in anonymous.get(f"/api/p/{token}").json()["members"]]
    if person.split(" ")[0] not in others:
        response = anonymous.post(f"/api/p/{token}/submit", json={
            "requirementId": req_id, "text": "Here", "name": person,
        })
        assert response.status_code == 400


# ---- Handing off: the next person hears of it ----


def todos_for(session_factory, user_id: str) -> list[m.PersonalItem]:
    with session_factory() as session:
        return list(session.scalars(select(m.PersonalItem).where(m.PersonalItem.user_id == user_id,
                                                                  m.PersonalItem.kind == "todo")))


def test_a_hand_in_gives_the_teams_staff_member_a_review_to_do(client, anonymous, session_factory):
    data = cohort(client)
    team_id, req_id = a_flagged_team_deadline(data)
    team = next(t for t in data["teams"] if t["id"] == team_id)
    req = next(r for r in data["requirements"] if r["id"] == req_id)
    token = team_token(data, team_id)
    member = anonymous.get(f"/api/p/{token}").json()["members"][0]
    before = len(todos_for(session_factory, team["ownerId"]))

    anonymous.post(f"/api/p/{token}/submit", json={
        "requirementId": req_id, "url": "https://example.org/brief", "name": member,
    })
    added = [t for t in todos_for(session_factory, team["ownerId"]) if t.body == f"Review Team {team['name']}'s {req['name']}"]
    assert len(todos_for(session_factory, team["ownerId"])) == before + 1 and len(added) == 1
    assert "https://example.org/brief" in added[0].description and member in added[0].description
    assert added[0].description.endswith(f"/admin/teams/{team_id}")

    # Handed in again while it's still open: the same to-do, with what came in since.
    anonymous.post(f"/api/p/{token}/submit", json={"requirementId": req_id, "text": "Fixed a typo", "name": member})
    again = [t for t in todos_for(session_factory, team["ownerId"]) if t.body == added[0].body]
    assert len(again) == 1 and "Fixed a typo" in again[0].description and "Earlier" in again[0].description
    assert again[0].description.count(f"/admin/teams/{team_id}") == 1
    # Nobody else is told.
    others = {t["ownerId"] for t in data["teams"]} - {team["ownerId"]}
    assert not any(t.body == added[0].body for o in others for t in todos_for(session_factory, o))


def test_a_team_nobody_looks_after_hands_off_to_the_managers(client, anonymous, session_factory):
    data = cohort(client)
    team_id, req_id = a_flagged_team_deadline(data)
    with session_factory() as session:
        session.get(m.Team, team_id).owner_id = None
        managers = [u.id for u in session.scalars(select(m.User).where(m.User.role == "manager"))]
        session.commit()
    token = team_token(data, team_id)
    member = anonymous.get(f"/api/p/{token}").json()["members"][0]
    anonymous.post(f"/api/p/{token}/submit", json={"requirementId": req_id, "text": "Done", "name": member})
    assert managers and all(
        any(t.body.startswith("Review Team") for t in todos_for(session_factory, u)) for u in managers
    )
