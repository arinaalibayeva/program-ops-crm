"""Limits on the pages that need no sign-in, telling visitors apart behind the
website's proxy, replacing links and codes, nudges that close themselves,
and carrying the day forward safely when the cohort is opened."""

import datetime as dt

import pytest
from sqlalchemy import select

from app import deps
from app import models as m
from app.config import settings
from app.services import flow, google_calendar

TODAY_EVENT = "chk-ev-9-today"  # the sample event on the demo's "today"


def cohort(client) -> dict:
    return client.get("/api/cohort").json()


def a_team_deadline(data: dict, flagged: bool = False) -> tuple[str, str]:
    """A team and a team deadline it hasn't handed in (late or due soon, when flagged)."""
    for team_id, status in data["statuses"]["teams"].items():
        for r in status["results"]:
            req = next(x for x in data["requirements"] if x["id"] == r["requirementId"])
            if req["type"] == "complete_by" and (r["status"] in ("at_risk", "late") if flagged else r["status"] != "met"):
                return team_id, req["id"]
    raise AssertionError("No team has an open deadline in the sample.")


# ---- Opening the cohort ----


def test_opening_writes_once_and_then_nothing(client, session_factory):
    cohort(client)
    first = cohort(client)["version"]
    # Nothing left to carry forward, so opening again changes nothing.
    assert cohort(client)["version"] == first


def test_a_sweep_someone_else_finished_is_not_done_twice(client, monkeypatch):
    """The first look finds work; by the time it holds the lock, another
    request has done it, so this one writes nothing."""
    cohort(client)
    calls = []
    real = flow.sweep

    def sweep(session, c, data):
        calls.append(1)
        return True if len(calls) == 1 else False

    monkeypatch.setattr(flow, "sweep", sweep)
    before = client.get("/api/cohort").json()
    monkeypatch.setattr(flow, "sweep", real)
    assert len(calls) == 2
    assert cohort(client)["version"] == before["version"]


def test_a_clash_with_another_open_still_shows_the_cohort(client, monkeypatch):
    from sqlalchemy.exc import OperationalError

    cohort(client)
    calls = []

    def sweep(session, c, data):
        calls.append(1)
        if len(calls) == 1:
            return True
        raise OperationalError("UPDATE", {}, Exception("database is locked"))

    monkeypatch.setattr(flow, "sweep", sweep)
    response = client.get("/api/cohort")
    assert response.status_code == 200
    assert response.json()["teams"]


def test_the_first_look_writes_nothing(client, session_factory, monkeypatch):
    """Opening finds out whether there's work without writing, so it never
    holds the database while it works out statuses."""
    with session_factory() as session:
        for e in session.scalars(select(m.Enrollment)).all()[:2]:
            e.access_token = None
        session.commit()
    flushes = []
    real = flow.sweep

    def sweep(session, c, data):
        flushes.append(session.autoflush)
        return real(session, c, data)

    monkeypatch.setattr(flow, "sweep", sweep)
    cohort(client)
    assert flushes[0] is False and flushes[1] is True
    assert all(e.get("accessToken") for e in cohort(client)["enrollments"] if e["status"] == "active")


def test_what_the_sweep_writes_leaves_statuses_as_they_were(client, session_factory):
    """deps.resnapshot reuses the statuses from before the sweep, which only
    holds if nothing the sweep writes changes a status."""
    data = cohort(client)
    team_id, req_id = a_team_deadline(data, flagged=True)
    client.post("/api/nudges", json={"subjectId": team_id, "requirementId": req_id, "followUpOn": data["today"]})
    with session_factory() as session:
        # Days go by: follow-ups to escalate, links to make, status marks to write.
        session.execute(m.StatusMark.__table__.delete())
        for n in session.scalars(select(m.Nudge).where(m.Nudge.resolved_on.is_(None))):
            n.follow_up_on = dt.date.fromisoformat(data["today"]) - dt.timedelta(days=1)
        for e in session.scalars(select(m.Enrollment)).all()[:3]:
            e.access_token = None
        c = session.scalars(select(m.Cohort)).first()
        c.swept_on = None
        session.commit()

        before = deps.with_statuses(session, c)
        assert flow.sweep(session, c, before)
        session.flush()
        after = deps.with_statuses(session, c)
        assert after.statuses == before.statuses
        assert deps.resnapshot(session, c, before).statuses == after.statuses
        session.rollback()


def test_a_save_returns_the_same_statuses_as_a_fresh_look(client):
    data = cohort(client)
    team_id, req_id = a_team_deadline(data, flagged=True)
    client.post("/api/nudges", json={"subjectId": team_id, "requirementId": req_id})
    client.post("/api/completions/toggle", json={"requirementId": req_id, "subjectId": team_id})
    fresh = cohort(client)
    nudge = next(n for n in fresh["nudges"] if n["subjectId"] == team_id and n["requirementId"] == req_id)
    assert nudge["outcome"] == "resolved"
    assert next(r for r in fresh["statuses"]["teams"][team_id]["results"] if r["requirementId"] == req_id)["status"] == "met"


def test_lock_is_a_no_op_on_sqlite(session_factory):
    with session_factory() as session:
        deps.lock(session, session.scalars(select(m.Cohort)).first())
