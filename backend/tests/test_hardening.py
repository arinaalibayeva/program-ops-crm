"""Limits on the pages that need no sign-in, telling visitors apart behind the
website's proxy, replacing links and codes, nudges that close themselves,
and carrying the day forward safely when the cohort is opened."""

import datetime as dt

import pytest
from sqlalchemy import select
from starlette.requests import Request

from app import deps
from app import models as m
from app.auth import CLIENT_HEADER, PROXY_HEADER, client_key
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


# ---- Wrong guesses on public pages ----


def test_wrong_check_in_emails_are_limited_but_right_ones_are_not(client, anonymous, monkeypatch):
    monkeypatch.setattr(settings, "public_failure_limit", 3)
    url = f"/api/checkin/{TODAY_EVENT}"
    # A whole room checking in from one network isn't stopped.
    for _ in range(5):
        assert anonymous.post(url, json={"email": "andrei.farouk@example.edu"}).status_code == 200
    for i in range(3):
        assert anonymous.post(url, json={"email": f"nobody{i}@example.edu"}).json() == {"status": "not_found"}
    refused = anonymous.post(url, json={"email": "andrei.farouk@example.edu"})
    assert refused.status_code == 429
    assert "Wait 15 minutes" in refused.json()["detail"]


def test_a_wrong_email_does_not_move_the_version(client, anonymous):
    before = cohort(client)["version"]
    anonymous.post(f"/api/checkin/{TODAY_EVENT}", json={"email": "nobody@example.edu"})
    assert cohort(client)["version"] == before


def test_guessing_codes_and_links_is_limited(anonymous, monkeypatch):
    monkeypatch.setattr(settings, "public_failure_limit", 3)
    assert anonymous.get("/api/checkin/code/ZZZZZZ").status_code == 404
    assert anonymous.get("/api/p/not-a-real-link-at-all").status_code == 404
    assert anonymous.get("/api/checkin/chk-unknown").status_code == 404
    # Every lookup by something guessable now waits, the real ones too.
    assert anonymous.get(f"/api/checkin/{TODAY_EVENT}").status_code == 429
    assert anonymous.get("/api/checkin/code/ZZZZZZ").status_code == 429
    assert anonymous.post("/api/p/not-a-real-link-at-all/submit", json={"requirementId": "x"}).status_code == 429


def test_each_visitor_has_their_own_count(anonymous, monkeypatch):
    monkeypatch.setattr(settings, "public_failure_limit", 2)
    one = {"x-forwarded-for": "203.0.113.1"}
    two = {"x-forwarded-for": "203.0.113.2"}
    for _ in range(2):
        anonymous.get("/api/checkin/code/ZZZZZZ", headers=one)
    assert anonymous.get(f"/api/checkin/{TODAY_EVENT}", headers=one).status_code == 429
    assert anonymous.get(f"/api/checkin/{TODAY_EVENT}", headers=two).status_code == 200


# ---- Handing in ----


def test_hand_ins_from_one_link_are_limited(client, anonymous, monkeypatch):
    monkeypatch.setattr(settings, "hand_in_limit", 2)
    data = cohort(client)
    team_id, req_id = a_team_deadline(data)
    token = next(t["accessToken"] for t in data["teams"] if t["id"] == team_id)
    member = anonymous.get(f"/api/p/{token}").json()["members"][0]
    for i in range(2):
        response = anonymous.post(f"/api/p/{token}/submit", json={"requirementId": req_id, "text": f"Version {i}", "name": member})
        assert response.status_code == 200
    again = {"requirementId": req_id, "text": "Again", "name": member}
    assert anonymous.post(f"/api/p/{token}/submit", json=again).status_code == 429


def test_a_long_link_is_refused(client, anonymous):
    data = cohort(client)
    team_id, req_id = a_team_deadline(data)
    token = next(t["accessToken"] for t in data["teams"] if t["id"] == team_id)
    response = anonymous.post(f"/api/p/{token}/submit", json={
        "requirementId": req_id, "url": "https://example.com/" + "a" * 2100,
    })
    assert response.status_code == 400


def test_an_excused_team_has_nothing_to_hand_in(client, anonymous):
    data = cohort(client)
    team_id, req_id = a_team_deadline(data)
    client.put("/api/exemptions", json={"requirementId": req_id, "subjectId": team_id, "excused": True, "reason": "Paused"})
    token = next(t["accessToken"] for t in data["teams"] if t["id"] == team_id)
    response = anonymous.post(f"/api/p/{token}/submit", json={"requirementId": req_id, "text": "Here"})
    assert response.status_code == 400
    assert "excused" in response.json()["detail"]
    # An excuse that has ended no longer stops them.
    client.put("/api/exemptions", json={
        "requirementId": req_id, "subjectId": team_id, "excused": True, "reason": "Paused", "until": "2026-10-01",
    })
    member = anonymous.get(f"/api/p/{token}").json()["members"][0]
    handed = {"requirementId": req_id, "text": "Here", "name": member}
    assert anonymous.post(f"/api/p/{token}/submit", json=handed).status_code == 200


# ---- Telling visitors apart behind the website ----


def request_from(host: str, headers: dict[str, str]) -> Request:
    return Request({
        "type": "http", "method": "GET", "path": "/", "query_string": b"",
        "client": (host, 1234),
        "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
    })


def test_forwarded_addresses_are_ignored_from_outside(monkeypatch):
    monkeypatch.setattr(settings, "proxy_secret", None)
    assert client_key(request_from("198.51.100.7", {"x-forwarded-for": "1.2.3.4"})) == "198.51.100.7"
    # A proxy on the same machine is trusted.
    assert client_key(request_from("127.0.0.1", {"x-forwarded-for": "1.2.3.4, 10.0.0.1"})) == "1.2.3.4"


def test_the_website_passes_on_the_visitor_with_the_shared_secret(monkeypatch):
    monkeypatch.setattr(settings, "proxy_secret", "s3cret-value")
    hosted = {PROXY_HEADER: "s3cret-value", CLIENT_HEADER: "1.2.3.4"}
    assert client_key(request_from("198.51.100.7", hosted)) == "1.2.3.4"
    # A wrong or missing secret is the same as no header at all.
    forged = {PROXY_HEADER: "guess", CLIENT_HEADER: "1.2.3.4"}
    assert client_key(request_from("198.51.100.7", forged)) == "198.51.100.7"
    assert client_key(request_from("198.51.100.7", {CLIENT_HEADER: "1.2.3.4"})) == "198.51.100.7"


def test_without_a_secret_set_the_header_means_nothing(monkeypatch):
    monkeypatch.setattr(settings, "proxy_secret", None)
    headers = {PROXY_HEADER: "", CLIENT_HEADER: "1.2.3.4"}
    assert client_key(request_from("198.51.100.7", headers)) == "198.51.100.7"


# ---- New links and codes ----


def test_a_new_personal_link_replaces_the_old_one(client, anonymous):
    data = cohort(client)
    enrollment = next(e for e in data["enrollments"] if e["status"] == "active")
    old = enrollment["accessToken"]
    assert anonymous.get(f"/api/p/{old}").status_code == 200
    after = client.post(f"/api/participants/{enrollment['id']}/new-link").json()
    new = next(e for e in after["enrollments"] if e["id"] == enrollment["id"])["accessToken"]
    assert new and new != old
    assert anonymous.get(f"/api/p/{old}").status_code == 404
    assert anonymous.get(f"/api/p/{new}").status_code == 200


def test_a_new_team_link_replaces_the_old_one(client, anonymous):
    team = cohort(client)["teams"][0]
    client.post(f"/api/teams/{team['id']}/new-link")
    new = next(t for t in cohort(client)["teams"] if t["id"] == team["id"])["accessToken"]
    assert new != team["accessToken"]
    assert anonymous.get(f"/api/p/{team['accessToken']}").status_code == 404
    assert anonymous.get(f"/api/p/{new}").json()["kind"] == "team"


def test_a_new_check_in_code_replaces_the_old_one(client, anonymous):
    event = next(e for e in cohort(client)["events"] if e["checkinToken"] == TODAY_EVENT)
    client.post(f"/api/events/{event['id']}/new-code")
    fresh = next(e for e in cohort(client)["events"] if e["id"] == event["id"])
    assert fresh["checkinCode"] != event["checkinCode"] and len(fresh["checkinCode"]) == 6
    assert fresh["checkinToken"] != event["checkinToken"]
    assert anonymous.get(f"/api/checkin/{event['checkinToken']}").status_code == 404
    assert anonymous.get(f"/api/checkin/code/{event['checkinCode']}").status_code == 404
    assert anonymous.get(f"/api/checkin/code/{fresh['checkinCode']}").json()["token"] == fresh["checkinToken"]


def test_links_are_replaced_only_in_your_own_cohort(client):
    assert client.post("/api/participants/enr-nope/new-link").status_code == 404
    assert client.post("/api/teams/team-nope/new-link").status_code == 404
    assert client.post("/api/events/ev-nope/new-code").status_code == 404


def test_replacing_links_needs_staff(anonymous):
    assert anonymous.post("/api/teams/team-1/new-link").status_code == 401


# ---- Nudges ----


def test_a_new_nudge_replaces_the_open_one(client):
    data = cohort(client)
    team_id, req_id = a_team_deadline(data, flagged=True)
    client.post("/api/nudges", json={"subjectId": team_id, "requirementId": req_id})
    first = next(n for n in cohort(client)["nudges"] if n["subjectId"] == team_id and not n.get("resolvedOn"))
    client.post("/api/nudges", json={"subjectId": team_id, "requirementId": req_id})
    nudges = [n for n in cohort(client)["nudges"] if n["subjectId"] == team_id and n["requirementId"] == req_id]
    assert next(n for n in nudges if n["id"] == first["id"])["outcome"] == "replaced"
    assert len([n for n in nudges if not n.get("resolvedOn")]) == 1


def test_a_partner_nudge_closes_once_there_is_contact(client, session_factory):
    data = cohort(client)
    partner = data["partners"][0]["id"]
    client.post("/api/nudges", json={"subjectId": partner})
    nudge = next(n for n in cohort(client)["nudges"] if n["subjectId"] == partner and not n.get("resolvedOn"))
    # The day it's sent doesn't count as hearing back.
    assert not next(n for n in cohort(client)["nudges"] if n["id"] == nudge["id"]).get("resolvedOn")

    # A note about the partner, after the nudge.
    with session_factory() as session:
        session.get(m.Nudge, nudge["id"]).sent_on = dt.date.fromisoformat(data["today"]) - dt.timedelta(days=2)
        session.commit()
    client.post("/api/notes", json={"subjectType": "partner", "subjectId": partner, "body": "They called back."})
    closed = next(n for n in cohort(client)["nudges"] if n["id"] == nudge["id"])
    assert closed["outcome"] == "resolved"


def test_a_partner_event_after_the_nudge_counts_as_contact(client, session_factory):
    data = cohort(client)
    today = dt.date.fromisoformat(data["today"])
    partner = data["partners"][1]["id"]
    client.post("/api/nudges", json={"subjectId": partner})
    nudge_id = next(n["id"] for n in cohort(client)["nudges"] if n["subjectId"] == partner and not n.get("resolvedOn"))
    with session_factory() as session:
        session.get(m.Nudge, nudge_id).sent_on = today - dt.timedelta(days=3)
        cohort_id = session.get(m.Nudge, nudge_id).cohort_id
        # Only a meeting that has happened counts, not one still to come.
        session.add(m.Event(id="ev-later", cohort_id=cohort_id, title="Site visit", category="partner",
                            date=today + dt.timedelta(days=2), partner_id=partner, checkin_token="chk-later",
                            checkin_code="LATERA"))
        session.commit()
    assert not next(n for n in cohort(client)["nudges"] if n["id"] == nudge_id).get("resolvedOn")
    with session_factory() as session:
        session.get(m.Event, "ev-later").date = today - dt.timedelta(days=1)
        session.commit()
    assert next(n for n in cohort(client)["nudges"] if n["id"] == nudge_id)["outcome"] == "resolved"


def test_the_follow_up_wait_comes_from_the_backend(client):
    assert cohort(client)["nudgeFollowUpDays"] == flow.FOLLOW_UP_DAYS


# ---- Timelines ----


def test_old_history_still_reaches_timelines(client, session_factory):
    data = cohort(client)
    with session_factory() as session:
        cohort_id = session.scalars(select(m.Cohort.id)).first()
        session.add(m.Activity(id="act-old", cohort_id=cohort_id, subject_type="team", subject_id=data["teams"][0]["id"],
                               kind="status", text="Long ago", on=dt.date(2026, 6, 1)))
        session.commit()
    assert any(a["id"] == "act-old" for a in cohort(client)["activities"])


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


def test_opening_also_brings_google_up_to_date(client, monkeypatch):
    seen = []
    monkeypatch.setattr(google_calendar, "sync_quietly", lambda session, program_id: seen.append(program_id))
    cohort(client)
    assert seen


def test_lock_is_a_no_op_on_sqlite(session_factory):
    with session_factory() as session:
        deps.lock(session, session.scalars(select(m.Cohort)).first())


def test_an_account_without_a_program_gets_a_plain_message(anonymous, session_factory):
    from app.auth import hash_password
    from tests.conftest import PASSWORD

    with session_factory() as session:
        session.add(m.Organization(id="org-empty", name="Empty"))
        session.add(m.User(id="user-empty", organization_id="org-empty", name="New Manager",
                           email="new@example.org", role="manager", password_hash=hash_password(PASSWORD)))
        session.commit()
    anonymous.post("/api/auth/login", json={"email": "new@example.org", "password": PASSWORD})
    response = anonymous.get("/api/cohort")
    assert response.status_code == 503
    assert response.json()["detail"] == "This account has no program yet. Ask a manager to add one."


@pytest.mark.parametrize("path", ["/api/checkin/code/ZZZZZZ", "/api/p/not-a-real-link-at-all"])
def test_a_wrong_guess_is_counted_once(anonymous, session_factory, path):
    anonymous.get(path)
    with session_factory() as session:
        hits = session.scalars(select(m.RateLimitHit)).all()
    assert len(hits) == 1
