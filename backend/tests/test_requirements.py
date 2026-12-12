"""The requirement rules, checked against the sample cohort's saved statuses
(app/sample/expected_statuses.json; regenerate with `python -m app.export_statuses`
after changing a rule on purpose) and small hand-built cases."""

import json
from pathlib import Path

from app.schemas import CohortData
from app.seed import load_sample
from app.services.requirements import (
    all_statuses,
    category_plural,
    participant_status,
    participant_summary,
    team_status,
    team_summary,
)

EXPECTED = json.loads((Path(__file__).parents[1] / "app" / "sample" / "expected_statuses.json").read_text())


def dump(status):
    return status.model_dump(mode="json", by_alias=True, exclude_none=True)


def test_participant_statuses_match_saved():
    data = load_sample()
    for enrollment_id, expected in EXPECTED["participants"].items():
        assert dump(participant_summary(data, enrollment_id)) == expected, enrollment_id


def test_team_statuses_match_saved():
    data = load_sample()
    for team in data.teams:
        assert dump(team_summary(data, team)) == EXPECTED["teams"][team.id], team.id


def test_sample_has_the_planted_problems():
    data = load_sample()
    flags = ("at_risk", "late", "cant_meet")
    statuses = all_statuses(data)
    people = [s.status for s in statuses.participants.values()]
    teams = [s.status for s in statuses.teams.values()]
    # Most are fine; a few at risk; a couple in real trouble, for different reasons.
    assert sum(s in flags for s in teams) <= len(teams) // 3
    assert {"at_risk", "late"} <= set(teams)
    assert sum(s in flags for s in people) <= len(people) // 5


# ---- Small hand-built cases for each rule ----


def cohort(**overrides) -> CohortData:
    base = {
        "program": {"id": "p", "name": "P"},
        "cohort": {"id": "c", "programId": "p", "name": "C", "startDate": "2026-09-01", "endDate": "2026-12-01"},
        "today": "2026-10-15",
        "people": [], "enrollments": [{"id": "e1", "personId": "x", "cohortId": "c", "status": "active", "joinedAt": "2026-09-01"}],
        "projects": [], "teams": [], "memberships": [], "events": [], "attendance": [],
        "requirements": [], "completions": [], "exemptions": [], "fields": [],
    }
    base.update(overrides)
    return CohortData.model_validate(base)


def workshop(i: int, date: str) -> dict:
    return {"id": f"w{i}", "cohortId": "c", "title": f"W{i}", "category": "workshop", "date": date,
            "isRequired": True, "checkinToken": f"t{i}"}


ATTEND_3 = {"id": "r", "name": "Workshops", "scope": "participant", "type": "attendance_min",
            "params": {"category": "workshop", "minCount": 3}}


def test_attendance_on_track_at_risk_missing_met():
    events = [workshop(1, "2026-10-01"), workshop(2, "2026-10-08"), workshop(3, "2026-10-22"), workshop(4, "2026-10-29")]
    attended = lambda *ids: [{"eventId": i, "enrollmentId": "e1", "source": "link"} for i in ids]  # noqa: E731

    on_track = cohort(events=events, requirements=[ATTEND_3], attendance=attended("w1", "w2"))
    assert participant_status(on_track, "e1").status == "on_track"

    # Missed one with two left: still possible but no slack. Attendance was
    # taken for both past workshops, so not being marked means absent.
    taken = [dict(e, attendanceTaken=True) if e["id"] in ("w1", "w2") else e for e in events]
    at_risk = cohort(events=taken, requirements=[ATTEND_3], attendance=attended("w1"))
    assert participant_status(at_risk, "e1").status == "at_risk"
    assert participant_status(at_risk, "e1").flags == ["Missed 1 of 2 workshops, must attend all 2 remaining"]

    cant = cohort(events=[dict(e, attendanceTaken=True) for e in events[:3]], requirements=[ATTEND_3], attendance=[])
    assert participant_status(cant, "e1").status == "cant_meet"

    met = cohort(events=events, requirements=[ATTEND_3], attendance=attended("w1", "w2", "w3"),
                 today="2026-10-30")
    assert participant_status(met, "e1").status == "met"


def test_attendance_not_recorded_is_not_absent():
    """A past workshop nobody took attendance for counts neither way."""
    events = [workshop(1, "2026-10-01"), workshop(2, "2026-10-08"), workshop(3, "2026-10-22"), workshop(4, "2026-10-29")]
    data = cohort(events=events, requirements=[ATTEND_3], attendance=[])
    status = participant_status(data, "e1")
    assert status.status == "on_track"
    assert "not recorded" in status.results[0].reason
    issues = all_statuses(data).program_issues
    assert {i.kind for i in issues.values()} == {"attendance"}
    assert {i.event_id for i in issues.values()} == {"w1", "w2"}



def test_complete_by_due_soon_overdue_and_done():
    req = {"id": "r", "name": "Form", "scope": "participant", "type": "complete_by", "params": {"dueDate": "2026-10-20"}}
    assert participant_status(cohort(requirements=[req]), "e1").status == "at_risk"
    late = participant_status(cohort(requirements=[req], today="2026-10-25"), "e1")
    assert (late.status, late.flags) == ("late", ["Form overdue by 5 days"])
    assert late.issues[0].next_step
    # Only once the program is over can it no longer be met.
    assert participant_status(cohort(requirements=[req], today="2026-12-05"), "e1").status == "cant_meet"
    assert participant_status(cohort(requirements=[req], today="2026-10-01"), "e1").status == "on_track"
    done = cohort(requirements=[req], completions=[{"requirementId": "r", "subjectId": "e1", "completedAt": "2026-10-10"}])
    assert participant_status(done, "e1").status == "met"


def test_excused_counts_as_met():
    req = {"id": "r", "name": "Form", "scope": "participant", "type": "complete_by", "params": {"dueDate": "2026-10-01"}}
    data = cohort(requirements=[req], exemptions=[{"requirementId": "r", "subjectId": "e1", "reason": "Medical leave"}])
    result = participant_status(data, "e1")
    assert result.status == "met"
    assert result.results[0].reason == "Excused: Medical leave"


def test_an_excuse_with_an_end_date_runs_out():
    req = {"id": "r", "name": "Form", "scope": "participant", "type": "complete_by", "params": {"dueDate": "2026-10-01"}}
    excuse = {"requirementId": "r", "subjectId": "e1", "reason": "Medical leave", "until": "2026-10-20"}
    assert participant_status(cohort(requirements=[req], exemptions=[excuse]), "e1").status == "met"
    after = participant_status(cohort(requirements=[req], exemptions=[excuse], today="2026-10-21"), "e1")
    assert after.status == "late"


def test_a_field_check_flags_whoever_has_not_set_it():
    field = {"id": "f", "label": "Paid deposit", "type": "checkbox", "required": False, "showInList": True,
             "visibleToParticipant": False}
    req = {"id": "r", "name": "Deposit", "scope": "participant", "type": "field_check",
           "params": {"fieldId": "f", "check": "checked", "status": "at_risk", "message": "Deposit not paid"}}
    enrollments = [
        {"id": "e1", "personId": "x", "cohortId": "c", "status": "active", "joinedAt": "2026-09-01", "fields": {"f": True}},
        {"id": "e2", "personId": "y", "cohortId": "c", "status": "active", "joinedAt": "2026-09-01"},
    ]
    data = cohort(fields=[field], requirements=[req], enrollments=enrollments)
    assert participant_status(data, "e1").status == "met"
    unpaid = participant_status(data, "e2")
    assert (unpaid.status, unpaid.flags) == ("at_risk", ["Deposit not paid"])
    # A field that's gone can't be judged: a setup problem, not theirs.
    gone = cohort(requirements=[req], enrollments=enrollments)
    assert participant_status(gone, "e2").status != "at_risk"


def test_most_people_missing_the_same_thing_is_one_program_issue():
    req = {"id": "r", "name": "Form", "scope": "participant", "type": "complete_by", "params": {"dueDate": "2026-10-10"}}
    enrollments = [
        {"id": f"e{i}", "personId": f"x{i}", "cohortId": "c", "status": "active", "joinedAt": "2026-09-01"}
        for i in range(5)
    ]
    done = [{"requirementId": "r", "subjectId": "e0", "completedAt": "2026-10-09"}]
    statuses = all_statuses(cohort(requirements=[req], enrollments=enrollments, completions=done))
    issues = [i for i in statuses.program_issues.values() if i.kind == "program_wide"]
    assert len(issues) == 1 and (issues[0].count, issues[0].total) == (4, 5)
    # ...and it isn't held against each of them.
    assert all(statuses.participants[f"e{i}"].status not in ("late", "at_risk") for i in range(1, 5))


def test_team_is_at_risk_when_a_member_is_missing():
    form = {"id": "r", "name": "Form", "scope": "participant", "type": "complete_by", "params": {"dueDate": "2026-10-01"}}
    size = {"id": "s", "name": "Size", "scope": "team", "type": "team_min_size", "params": {"minActive": 1}}
    data = cohort(
        requirements=[form, size],
        teams=[{"id": "t", "cohortId": "c", "name": "T"}],
        memberships=[{"enrollmentId": "e1", "teamId": "t", "startDate": "2026-09-01"}],
    )
    status = team_status(data, data.teams[0])
    assert status.status == "at_risk"
    assert status.flags == ["1 member behind"]


def test_category_plural():
    assert category_plural("workshop") == "workshops"
    assert category_plural("office-hours") == "office hours"
    assert category_plural("all-hands") == "all hands"
