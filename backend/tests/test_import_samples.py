"""Every sample in tests/fixtures/import, through the real endpoints.

The samples all describe the same made-up program (six people in three teams,
four events), saved the ways programs keep lists: CSV from Google Sheets or
Excel, European Excel, tab- and pipe-separated text, Notion and Airtable
exports, JSON, Airtable's API, Google Calendar and Outlook exports, and an
Excel workbook with a tab for each. Whatever the format, the result should
be the same program.
"""

from pathlib import Path

import pytest

SAMPLES = Path(__file__).parent / "fixtures" / "import"
OCTET = {"Content-Type": "application/octet-stream"}

PEOPLE = {  # name: (email, team, start date)
    "Maya Lindgren": ("maya@example.edu", "Otters", "2026-09-07"),
    "Théo Okonkwo": ("theo@example.edu", "Herons", "2026-09-08"),
    "Lucía Ferrante": ("lucia@example.edu", "Otters", "2026-09-09"),
    "Jonah Reyes": ("jonah@example.edu", "Foxes", "2026-09-10"),
    "Priya Natarajan": (None, "Foxes", "2026-09-10"),
    "Sam Adeyemi": ("sam@example.edu", "Herons", "2026-09-14"),
}
TEAMS = {  # team: (project, members)
    "Otters": ("River Cleanup Map", {"Maya Lindgren", "Lucía Ferrante"}),
    "Herons": ("Food Bank App", {"Théo Okonkwo", "Sam Adeyemi"}),
    "Foxes": ("Tenant Rights Hub", {"Jonah Reyes", "Priya Natarajan"}),
}
EVENTS = {  # title: (date, start, end, location, category, required)
    "Kickoff": ("2026-09-14", "17:00", "19:00", "Hall A", "orientation", True),
    "Design workshop": ("2026-09-16", "14:00", "15:30", "Lab 2", "workshop", False),
    "Partner check-in": ("2026-09-21", "09:30", "10:00", "Zoom", "meeting", True),
    "Demo day": ("2026-12-04", "13:00", "17:00", "Hall A", "showcase", True),
}


def kind_of(file: str, tab: str) -> str:
    name = f"{file} {tab}".lower()
    if "team" in name:
        return "teams"
    if "event" in name or "schedule" in name or "calendar" in name or "outlook" in name:
        return "events"
    return "participants"


def tabs(client, file: str) -> list[dict]:
    r = client.post(f"/api/import/read?name={file}", content=(SAMPLES / file).read_bytes(), headers=OCTET)
    assert r.status_code == 200, r.text
    return r.json()["sheets"]


def run(client, sheet: dict, kind: str) -> dict:
    body = {"kind": kind, "headers": sheet["headers"], "rows": sheet["rows"], "columns": sheet["guesses"][kind]}
    preview = client.post("/api/import/preview", json=body)
    assert preview.status_code == 200, preview.text
    result = client.post("/api/import/run", json=body)
    assert result.status_code == 200, result.text
    return {"preview": preview.json(), **result.json()}


def ours(data: dict) -> dict:
    """The cohort's people, teams and events from the samples, readably."""
    people = {p["id"]: p for p in data["people"]}
    enrollments = {e["id"]: e for e in data["enrollments"]}
    names = {e["id"]: people[e["personId"]]["name"] for e in data["enrollments"]}
    fields = {f["id"]: f["label"] for f in data["fields"]}
    teams = {t["id"]: t for t in data["teams"]}
    projects = {p["id"]: p["title"] for p in data["projects"]}
    team_of = {
        names[x["enrollmentId"]]: teams[x["teamId"]]["name"]
        for x in data["memberships"] if not x.get("endDate") and x["teamId"] in teams
    }
    got_people = {
        names[eid]: {
            "email": people[e["personId"]].get("email"),
            "team": team_of.get(names[eid]),
            "fields": {fields.get(k, k): v for k, v in (e.get("fields") or {}).items()},
        }
        for eid, e in enrollments.items() if names[eid] in PEOPLE or names[eid] not in SEEDED
    }
    got_teams = {
        t["name"]: {
            "project": projects.get(t.get("projectId")),
            "owner": t.get("ownerId"),
            "members": {n for n, team in team_of.items() if team == t["name"]},
        }
        for t in data["teams"] if t["name"] not in SEEDED_TEAMS
    }
    got_events = {
        e["title"]: (e["date"], e.get("startTime"), e.get("endTime"), e.get("location"), e["category"], e["isRequired"])
        for e in data["events"] if e["title"] not in SEEDED_EVENTS
    }
    return {"people": got_people, "teams": got_teams, "events": got_events}


SEEDED: set[str] = set()
SEEDED_TEAMS: set[str] = set()
SEEDED_EVENTS: set[str] = set()


@pytest.fixture(autouse=True)
def seeded(client):
    data = client.get("/api/cohort").json()
    people = {p["id"]: p["name"] for p in data["people"]}
    SEEDED.clear(); SEEDED.update(people.values())
    SEEDED_TEAMS.clear(); SEEDED_TEAMS.update(t["name"] for t in data["teams"])
    SEEDED_EVENTS.clear(); SEEDED_EVENTS.update(e["title"] for e in data["events"])


FILES = sorted(p.name for p in SAMPLES.iterdir() if p.suffix != ".html")
DATE_FIELDS = {"Start Date", "Startdatum", "Joined", "Start date", "startDate"}
# A row per person with their project: read as people (each in their project's
# team) unless chosen as teams; either works.
EITHER = {"teams.tsv"}


def check_people(got: dict, file: str) -> None:
    assert set(got) == set(PEOPLE), file
    for name, (email, team, start) in PEOPLE.items():
        person = got[name]
        assert person["email"] == email, (file, name)
        assert person["team"] == team, (file, name)
        for label, value in person["fields"].items():
            if label in DATE_FIELDS:
                assert value == start, (file, name, label)


def check_teams(got: dict, file: str) -> None:
    by_project = file in EITHER  # the project names the team
    for team, (project, members) in TEAMS.items():
        name = project if by_project else team
        assert got[name]["members"] == members, (file, name)
        if not by_project:
            assert got[name]["project"] == project, (file, name)


def check_events(got: dict, file: str, headers: list[str]) -> None:
    assert set(got) == set(EVENTS), file
    has_required = any(h.lower().startswith(("required", "mandatory")) for h in headers)
    for title, want in EVENTS.items():
        assert got[title][:5] == want[:5], (file, title, got[title])
        if has_required:
            assert got[title][5] == want[5], (file, title)


@pytest.mark.parametrize("file", FILES)
def test_every_sample_imports_the_same_program(client, file):
    for sheet in tabs(client, file):
        kind = kind_of(file, sheet["name"])
        if file not in EITHER:
            assert sheet["kind"] == kind, f"{file} / {sheet['name']} was suggested as {sheet['kind']}"
        if kind == "teams":  # teams of people already here, as they'd usually be brought in
            run(client, tabs(client, "people.csv")[0], "participants")
        first = run(client, sheet, kind)
        assert first["skipped"] == 0, [r for r in first["preview"]["rows"] if r.get("problem")]
        got = ours(first["data"])
        if kind == "participants":
            check_people(got["people"], file)
        elif kind == "teams":
            check_teams(got["teams"], file)
            assert set(got["people"]) == set(PEOPLE), "members were matched, not added again"
        else:
            check_events(got["events"], file, sheet["headers"])

        # The same list again, read afresh as the page does, changes nothing.
        reread = next(t for t in tabs(client, file) if t["name"] == sheet["name"])
        assert all(not c.startswith("new:") for c in reread["guesses"][kind]), "matched to the fields just made"
        again = run(client, reread, kind)
        assert (again["added"], again["updated"]) == (0, 0), (file, sheet["name"], again["preview"]["rows"])


def test_importing_from_a_page_left_open_does_not_make_fields_twice(client):
    sheet = tabs(client, "people.csv")[0]
    run(client, sheet, "participants")
    fields = len(client.get("/api/cohort").json()["fields"])
    again = run(client, sheet, "participants")  # still saying "new field"
    assert (again["added"], again["updated"]) == (0, 0)
    assert len(again["data"]["fields"]) == fields
