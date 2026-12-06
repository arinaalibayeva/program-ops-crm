"""Statuses are worked out only on the server and sent with every cohort."""


def flagged_participant(data: dict) -> tuple[str, str]:
    """A participant who's late or can't meet a requirement, and that requirement."""
    for enrollment_id, status in data["statuses"]["participants"].items():
        for result in status["results"]:
            if result["status"] in ("late", "cant_meet"):
                return enrollment_id, result["requirementId"]
    raise AssertionError("The sample has no participant who can't meet a requirement.")


def draft_of(data: dict, enrollment_id: str) -> dict:
    """Edit mode for a participant, filled in with what's saved."""
    enrollment = next(e for e in data["enrollments"] if e["id"] == enrollment_id)
    person = next(p for p in data["people"] if p["id"] == enrollment["personId"])
    team = next(
        (m["teamId"] for m in data["memberships"] if m["enrollmentId"] == enrollment_id and not m.get("endDate")),
        None,
    )
    return {
        "name": person["name"],
        "email": person["email"],
        "fields": enrollment.get("fields", {}),
        "teamId": team,
        "attendedEventIds": [a["eventId"] for a in data["attendance"] if a["enrollmentId"] == enrollment_id],
        "completions": {
            c["requirementId"]: c["completedAt"] for c in data["completions"] if c["subjectId"] == enrollment_id
        },
        "exemptions": {
            x["requirementId"]: x.get("reason") or "" for x in data["exemptions"] if x["subjectId"] == enrollment_id
        },
    }


def test_the_cohort_comes_with_every_status(client):
    data = client.get("/api/cohort").json()
    statuses = data["statuses"]
    active = {e["id"] for e in data["enrollments"] if e["status"] == "active"}
    assert set(statuses["participants"]) == active
    assert set(statuses["teams"]) == {t["id"] for t in data["teams"]}
    # The same answers as the statuses route.
    assert statuses == client.get("/api/statuses").json()


def test_calculated_numbers_come_with_the_cohort(client):
    data = client.get("/api/cohort").json()
    calculations = data["statuses"]["calculations"]
    assert set(calculations) == {c["id"] for c in data["calculations"]}
    # The sample's first team met its partner, so "last partner meeting" is a date.
    last_meeting = calculations["calc-last-meeting"]["team-1"]
    assert isinstance(last_meeting, str) and last_meeting <= data["today"]


def test_a_change_returns_the_new_statuses(client):
    data = client.get("/api/cohort").json()
    enrollment_id, requirement_id = flagged_participant(data)

    after = client.put(
        "/api/exemptions",
        json={"requirementId": requirement_id, "subjectId": enrollment_id, "excused": True, "reason": "Approved"},
    ).json()
    result = next(
        r for r in after["statuses"]["participants"][enrollment_id]["results"] if r["requirementId"] == requirement_id
    )
    assert result["status"] == "excused" and result["excused"] is True
    # What came back is what's saved.
    assert after["statuses"] == client.get("/api/cohort").json()["statuses"]


def test_weekly_history(client):
    data = client.get("/api/cohort").json()
    history = client.get("/api/history").json()
    assert history, "The sample is past its first week, so there's history."
    assert [p["week"] for p in history] == list(range(1, len(history) + 1))
    assert history[-1]["date"] == data["today"]
    for point in history:
        assert 0 <= point["peopleOnTrack"] <= 1
        assert set(point["rules"]) == {r["id"] for r in data["requirements"]}
        assert all(0 <= v <= 1 for v in point["rules"].values())


def test_preview_shows_the_status_without_saving(client):
    data = client.get("/api/cohort").json()
    enrollment_id, requirement_id = flagged_participant(data)
    draft = draft_of(data, enrollment_id)
    draft["exemptions"][requirement_id] = "Approved"
    # A half-typed email doesn't stop the preview.
    draft["email"] = "half@"

    preview = client.post(f"/api/participants/{enrollment_id}/preview", json=draft)
    assert preview.status_code == 200, preview.text
    result = next(r for r in preview.json()["results"] if r["requirementId"] == requirement_id)
    assert result["status"] == "excused" and result["excused"] is True

    # Nothing was saved.
    again = client.get("/api/cohort").json()
    assert again["statuses"] == data["statuses"]
    assert again["exemptions"] == data["exemptions"]


def test_preview_is_only_for_this_organizations_participants(client):
    data = client.get("/api/cohort").json()
    enrollment_id, _ = flagged_participant(data)
    draft = draft_of(data, enrollment_id)
    assert client.post("/api/participants/someone-else/preview", json=draft).status_code == 404


def test_history_and_preview_need_sign_in(anonymous):
    assert anonymous.get("/api/history").status_code == 401
    assert anonymous.post("/api/participants/enr-1/preview", json={}).status_code in (401, 422)


def test_finished_deadlines_say_when_they_were_handed_in(client):
    data = client.get("/api/cohort").json()
    done = [
        r
        for s in data["statuses"]["teams"].values()
        for r in s["results"]
        if r["status"] == "met" and not r.get("excused") and r["requirementId"] in {
            q["id"] for q in data["requirements"] if q["type"] in ("complete_by", "record_by")
        }
    ]
    assert done, "The sample has teams that handed something in."
    assert all(r["doneOn"] <= data["today"] for r in done)


def test_the_cohort_is_sent_compressed(client):
    response = client.get("/api/cohort", headers={"Accept-Encoding": "gzip"})
    assert response.headers["content-encoding"] == "gzip"
    # The client unpacks it as usual.
    assert response.json()["statuses"]["participants"]
