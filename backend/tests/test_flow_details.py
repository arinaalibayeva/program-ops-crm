"""Public saves carrying the day forward right away: a hand-in or check-in
closes what it sorts and reaches Google without waiting for staff to open
the program."""

import datetime as dt

from sqlalchemy import select

from app import models as m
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

