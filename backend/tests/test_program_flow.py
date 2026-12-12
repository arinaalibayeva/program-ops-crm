"""The program flow: personal pages, handing in, checking in by code,
attendance taken, nudges followed up, and statuses written to the timeline."""

import datetime as dt

from app import models as m


def cohort(client) -> dict:
    return client.get("/api/cohort").json()


def a_team_deadline(data: dict, flagged: bool = True) -> tuple[str, str]:
    """A team and a team deadline it hasn't handed in (late or due soon, when flagged)."""
    for team_id, status in data["statuses"]["teams"].items():
        for r in status["results"]:
            req = next(x for x in data["requirements"] if x["id"] == r["requirementId"])
            if req["type"] == "complete_by" and (r["status"] in ("at_risk", "late") if flagged else r["status"] != "met"):
                return team_id, req["id"]
    raise AssertionError("No team has an open deadline in the sample.")


# ---- Links ----


def test_everyone_gets_a_personal_link_and_every_event_a_code(client):
    data = cohort(client)
    active = [e for e in data["enrollments"] if e["status"] == "active"]
    assert all(e.get("accessToken") for e in active)
    assert all(t.get("accessToken") for t in data["teams"])
    assert all(len(e["checkinCode"]) == 6 for e in data["events"])
    assert len({e["accessToken"] for e in active}) == len(active)


def test_a_personal_page_shows_only_what_is_theirs(client, anonymous):
    data = cohort(client)
    enrollment = next(e for e in data["enrollments"] if e["status"] == "active")
    page = anonymous.get(f"/api/p/{enrollment['accessToken']}").json()
    assert page["kind"] == "participant"
    person = next(p for p in data["people"] if p["id"] == enrollment["personId"])
    assert page["name"] == person["name"]
    assert person["email"] not in str(page)
    assert all("reason" in d for d in page["deadlines"])
    # Nobody else's name is on it.
    others = [p["name"] for p in data["people"] if p["id"] != person["id"]]
    assert not any(name in str(page) for name in others)


def test_a_wrong_link_shows_nothing(anonymous):
    assert anonymous.get("/api/p/not-a-real-link-at-all").status_code == 404
    assert anonymous.get("/api/p/short").status_code == 404


# ---- Handing in ----


def test_handing_in_completes_the_requirement_and_shows_on_the_timeline(client, anonymous):
    data = cohort(client)
    team_id, req_id = a_team_deadline(data, flagged=False)
    token = next(t["accessToken"] for t in data["teams"] if t["id"] == team_id)

    bad = anonymous.post(f"/api/p/{token}/submit", json={"requirementId": req_id, "url": "not a link"})
    assert bad.status_code == 400
    empty = anonymous.post(f"/api/p/{token}/submit", json={"requirementId": req_id})
    assert empty.status_code == 400

    member = anonymous.get(f"/api/p/{token}").json()["members"][0]
    page = anonymous.post(f"/api/p/{token}/submit", json={
        "requirementId": req_id, "url": "https://example.com/brief", "name": member,
    }).json()
    deadline = next(d for d in page["deadlines"] if d["requirementId"] == req_id)
    assert deadline["status"] == "met"
    assert deadline["submitted"]["url"] == "https://example.com/brief"

    after = cohort(client)
    completion = next(c for c in after["completions"] if c["requirementId"] == req_id and c["subjectId"] == team_id)
    assert completion["source"] == "submission"
    assert any(a["kind"] == "submission" and a["subjectId"] == team_id for a in after["activities"])
    assert any(s["subjectId"] == team_id for s in after["submissions"])


def test_a_participant_hands_in_for_their_team(client, anonymous):
    data = cohort(client)
    team_id, req_id = a_team_deadline(data, flagged=False)
    member = next(
        x["enrollmentId"] for x in data["memberships"] if x["teamId"] == team_id and not x.get("endDate")
    )
    token = next(e["accessToken"] for e in data["enrollments"] if e["id"] == member)
    response = anonymous.post(f"/api/p/{token}/submit", json={"requirementId": req_id, "text": "In the shared drive"})
    assert response.status_code == 200
    after = cohort(client)
    assert any(c["requirementId"] == req_id and c["subjectId"] == team_id for c in after["completions"])


# ---- Checking in ----


def test_check_in_from_a_personal_page_and_by_code(client, anonymous):
    data = cohort(client)
    today = data["today"]
    event = next(e for e in data["events"] if e["category"] != "deadline" and e["date"] == today)
    enrollment = next(e for e in data["enrollments"] if e["status"] == "active")
    token = enrollment["accessToken"]

    page = anonymous.get(f"/api/p/{token}").json()
    shown = next(e for e in page["events"] if e["id"] == event["id"])
    assert shown["canCheckIn"]
    first = anonymous.post(f"/api/p/{token}/checkin", json={"eventId": event["id"]}).json()
    assert first["status"] in ("checked_in", "already_checked_in")
    assert anonymous.post(f"/api/p/{token}/checkin", json={"eventId": event["id"]}).json()["status"] == "already_checked_in"

    code = event["checkinCode"]
    assert anonymous.get(f"/api/checkin/code/{code.lower()}").json()["token"] == event["checkinToken"]
    assert anonymous.get("/api/checkin/code/ZZZZZZ").status_code == 404


def test_a_future_event_is_not_open_yet(client, anonymous):
    data = cohort(client)
    event = next(e for e in data["events"] if e["category"] != "deadline" and e["date"] > data["today"])
    token = next(e["accessToken"] for e in data["enrollments"] if e["status"] == "active")
    assert anonymous.post(f"/api/p/{token}/checkin", json={"eventId": event["id"]}).json()["status"] == "not_open"


# ---- Attendance ----


def test_taking_attendance_clears_the_reminder(client):
    data = cohort(client)
    # An event nobody recorded yet, made for this test.
    client.post("/api/events", json={
        "title": "Extra workshop", "category": "workshop", "date": "2026-10-12", "isRequired": True,
    })
    data = cohort(client)
    event = next(e for e in data["events"] if e["title"] == "Extra workshop")
    issues = data["statuses"]["programIssues"].values()
    assert any(i["kind"] == "attendance" and i["eventId"] == event["id"] for i in issues)

    after = client.post("/api/attendance/taken", json={"eventId": event["id"], "taken": True}).json()
    data = cohort(client)
    assert next(e for e in data["events"] if e["id"] == event["id"])["attendanceTaken"] is True
    assert not any(i.get("eventId") == event["id"] for i in data["statuses"]["programIssues"].values())
    assert after


# ---- Nudges ----


def test_a_nudge_gets_a_follow_up_date_and_resolves_itself(client, session_factory):
    data = cohort(client)
    team_id, req_id = a_team_deadline(data)
    client.post("/api/nudges", json={"subjectId": team_id, "requirementId": req_id})
    nudge = next(n for n in cohort(client)["nudges"] if n["subjectId"] == team_id and n["requirementId"] == req_id
                 and not n.get("resolvedOn"))
    today = dt.date.fromisoformat(data["today"])
    assert nudge["followUpOn"] == str(today + dt.timedelta(days=3))

    # They sort it: the nudge closes as resolved, and the timeline says so.
    client.post("/api/completions/toggle", json={"requirementId": req_id, "subjectId": team_id})
    after = cohort(client)
    closed = next(n for n in after["nudges"] if n["id"] == nudge["id"])
    assert closed["outcome"] == "resolved" and closed["resolvedOn"] == data["today"]
    assert any(a["kind"] == "nudge_resolved" and a["subjectId"] == team_id for a in after["activities"])


def test_a_nudge_not_sorted_by_its_follow_up_date_escalates(client, session_factory):
    data = cohort(client)
    team_id, req_id = a_team_deadline(data)
    client.post("/api/nudges", json={"subjectId": team_id, "requirementId": req_id, "followUpOn": data["today"]})
    nudge_id = next(n["id"] for n in cohort(client)["nudges"] if n["subjectId"] == team_id and not n.get("resolvedOn"))
    # Move the follow-up into the past, as if days went by.
    with session_factory() as session:
        session.get(m.Nudge, nudge_id).follow_up_on = dt.date.fromisoformat(data["today"]) - dt.timedelta(days=1)
        session.commit()
    after = cohort(client)
    nudge = next(n for n in after["nudges"] if n["id"] == nudge_id)
    assert nudge["outcome"] == "escalated" and not nudge.get("resolvedOn")
    assert any(a["kind"] == "nudge_escalated" for a in after["activities"])

    # Closing it by hand.
    client.post(f"/api/nudges/{nudge_id}/close")
    assert next(n for n in cohort(client)["nudges"] if n["id"] == nudge_id)["outcome"] == "resolved"


def test_a_follow_up_date_in_the_past_is_refused(client):
    data = cohort(client)
    team_id, req_id = a_team_deadline(data)
    response = client.post("/api/nudges", json={"subjectId": team_id, "requirementId": req_id, "followUpOn": "2020-01-01"})
    assert response.status_code == 400


# ---- Status changes and excuses on the timeline ----


def test_a_status_change_is_written_once(client):
    data = cohort(client)
    team_id, req_id = a_team_deadline(data)
    before = len(cohort(client)["activities"])
    client.post("/api/completions/toggle", json={"requirementId": req_id, "subjectId": team_id})
    data = cohort(client)
    if data["statuses"]["teams"][team_id]["status"] in ("on_track", "met"):
        lines = [a for a in data["activities"] if a["subjectId"] == team_id and a["kind"] == "status"]
        assert lines and lines[0]["tone"] == "good"
    # Opening again writes nothing new.
    assert len(cohort(client)["activities"]) == len(data["activities"]) >= before


def test_an_excuse_has_an_end_date_and_shows_on_the_timeline(client):
    data = cohort(client)
    team_id, req_id = a_team_deadline(data)
    client.put("/api/exemptions", json={
        "requirementId": req_id, "subjectId": team_id, "excused": True, "reason": "Partner moved the date",
        "until": "2026-12-01",
    })
    after = cohort(client)
    excuse = next(x for x in after["exemptions"] if x["requirementId"] == req_id and x["subjectId"] == team_id)
    assert excuse["until"] == "2026-12-01"
    line = next(a for a in after["activities"] if a["kind"] == "excused" and a["subjectId"] == team_id)
    assert "Partner moved the date" in line["text"] and "Dec 1" in line["text"]


# ---- Partners ----


def test_a_partner_moves_through_stages_with_a_checklist(client):
    data = cohort(client)
    partner = data["partners"][0]
    assert partner.get("stage") in ("prospect", "confirmed", "active", "wrapping_up")
    client.patch(f"/api/partners/{partner['id']}", json={"stage": "wrapping_up", "checklist": {"handover_done": True}})
    after = next(p for p in cohort(client)["partners"] if p["id"] == partner["id"])
    assert after["stage"] == "wrapping_up" and after["checklist"]["handover_done"] is True
    assert client.patch(f"/api/partners/{partner['id']}", json={"checklist": {"Bad Key!": True}}).status_code == 400
    assert client.patch(f"/api/partners/{partner['id']}", json={"stage": "nonsense"}).status_code == 422
