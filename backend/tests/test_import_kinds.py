"""Importing teams and events, and people from lists without emails."""

import pytest

from app.services import spreadsheets
from app.services.import_events import parse_range, parse_time

OCTET = {"Content-Type": "application/octet-stream"}


def read(client, text: str, name: str = "list.csv") -> dict:
    return client.post(f"/api/import/read?name={name}", content=text.encode(), headers=OCTET).json()["sheets"][0]


def body(sheet: dict, kind: str, **extra) -> dict:
    return {"kind": kind, "headers": sheet["headers"], "rows": sheet["rows"], "columns": sheet["guesses"][kind], **extra}


def preview(client, b: dict) -> dict:
    r = client.post("/api/import/preview", json=b)
    assert r.status_code == 200, r.text
    return r.json()


def run(client, b: dict) -> dict:
    r = client.post("/api/import/run", json=b)
    assert r.status_code == 200, r.text
    return r.json()


# ---- People without emails ----

# Laid out like a real team-assignments sheet: names only, and a project per team.
ASSIGNMENTS = """Project_Number,Project_Name,Team_Size,Student_Name,Student_Role
1,River Cleanup,3,Ada Lovelace,Lead
1,River Cleanup,3,Grace Hopper,Research
1,River Cleanup,3,Alan Turing,Design
2,Food Bank App,2,Katherine Johnson,Lead
2,Food Bank App,2,Dorothy Vaughan,Research
"""


def test_a_list_without_emails_imports_people_by_name(client):
    sheet = read(client, ASSIGNMENTS)
    assert sheet["kind"] == "participants"
    assert sheet["guesses"]["participants"][1] == "team" and sheet["guesses"]["participants"][3] == "name"
    result = run(client, body(sheet, "participants"))
    assert result["added"] == 5
    people = {p["name"]: p for p in result["data"]["people"]}
    assert "email" not in people["Ada Lovelace"]
    assert {"River Cleanup", "Food Bank App"} <= {t["name"] for t in result["data"]["teams"]}

    # Importing it again matches them by name: nothing is added twice.
    again = preview(client, body(read(client, ASSIGNMENTS), "participants"))
    assert (again["added"], again["unchanged"]) == (0, 5)


def test_two_people_with_the_same_name_need_an_email(client):
    run(client, body(read(client, "Name\nSam Lee\n"), "participants"))
    run(client, body(read(client, "Name,Email\nSam Lee,other.sam@example.edu\n"), "participants"))
    p = preview(client, body(read(client, "Name,Hours\nSam Lee,4\n"), "participants"))
    assert "2 people are called Sam Lee" in p["rows"][0]["problem"]


def test_a_participant_without_an_email_can_still_be_edited(client):
    data = run(client, body(read(client, "Name\nNo Email Person\n"), "participants"))["data"]
    person = next(p for p in data["people"] if p["name"] == "No Email Person")
    enrollment = next(e for e in data["enrollments"] if e["personId"] == person["id"])
    r = client.put(f"/api/participants/{enrollment['id']}", json={
        "name": "No Email Person", "email": "", "fields": {}, "attendedEventIds": [], "completions": {}, "exemptions": {},
    })
    assert r.status_code == 200, r.text


# ---- Dates ----


def test_the_date_order_can_be_switched(client):
    sheet = read(client, "Name,Joined\nAda L,03/04/2026\nGrace H,05/06/2026\nAlan T,07/08/2026\nKat J,09/10/2026\n")
    b = body(sheet, "participants")
    first = preview(client, b)
    assert first["dateOrders"] == {"Joined": "mdy"} and first["rows"][0]["values"]["Joined"] == "2026-03-04"
    switched = preview(client, {**b, "dateOrders": {"Joined": "dmy"}})
    assert switched["dateOrders"] == {"Joined": "dmy"} and switched["rows"][0]["values"]["Joined"] == "2026-04-03"


# ---- Teams ----


def test_a_row_per_person_makes_teams_with_their_members(client):
    run(client, body(read(client, ASSIGNMENTS), "participants"))
    sheet = read(client, ASSIGNMENTS)
    b = body(sheet, "teams")
    assert b["columns"][1] == "team_name" and b["columns"][3] == "member"
    p = preview(client, b)
    # Five rows, two teams, and everyone's already in them.
    assert [r["title"] for r in p["rows"] if r["action"] != "skip"] == ["River Cleanup", "Food Bank App"]
    assert p["unchanged"] == 2


def test_a_row_per_team_with_staff_project_partner_and_members(client):
    run(client, body(read(client, "Name,Email\nAda L,ada@x.edu\nGrace H,grace@x.edu\n"), "participants"))
    sheet = read(client, "Team,Mentor,Project,Client,Members\nOtters,Test Admin,Map the River,City Water,ada@x.edu; Grace H; New Person\n")
    b = body(sheet, "teams")
    assert b["columns"] == ["team_name", "owner", "project", "partner", "member"]
    p = preview(client, b)
    notes = " | ".join(p["rows"][0]["notes"])
    assert p["added"] == 1 and "Joining: Ada L, Grace H" in notes and "New person" not in notes
    assert "New participants: New Person" in notes and "New partner “City Water”" in notes
    data = run(client, b)["data"]
    team = next(t for t in data["teams"] if t["name"] == "Otters")
    assert team["ownerId"] == "user-admin"
    project = next(x for x in data["projects"] if x["id"] == team["projectId"])
    assert project["title"] == "Map the River"
    assert next(x for x in data["partners"] if x["id"] == project["partnerId"])["name"] == "City Water"
    members = {x["enrollmentId"] for x in data["memberships"] if x["teamId"] == team["id"] and not x.get("endDate")}
    assert len(members) == 3


def test_an_unknown_staff_member_is_noted(client):
    p = preview(client, body(read(client, "Team,Mentor\nOtters,Nobody Here\n"), "teams"))
    assert any("No staff member “Nobody Here”" in n for n in p["rows"][0]["notes"])


# ---- Events ----


def test_times_in_many_spellings():
    assert parse_time("14:00") == "14:00" and parse_time("2pm") == "14:00" and parse_time("2:30 PM") == "14:30"
    assert parse_time("12am") == "00:00" and parse_time("9.30") == "09:30" and parse_time("25:00") is None
    assert parse_range("2-4pm") == ("14:00", "16:00")
    assert parse_range("11–1pm") == ("11:00", "13:00")
    assert parse_range("14:00 – 15:30") == ("14:00", "15:30")


SCHEDULE = """Event,Date,Time,Room,Speaker,Type,Required,Zoom link
Kickoff,Sep 14 2026,5-7pm,Hall A,Dean Park,Orientation,yes,
Design workshop,Sep 16 2026,2pm,Lab 2,,,no,zoom.us/j/123
Office hours,Sep 17 2026,10:00-11:00,,,Drop-in,,
"""


def test_a_schedule_becomes_events(client):
    sheet = read(client, SCHEDULE)
    assert sheet["kind"] == "events"
    b = body(sheet, "events")
    assert b["columns"] == ["title", "date", "time", "location", "host", "category", "required", "link"]
    p = preview(client, b)
    assert p["added"] == 3 and p["rows"][0]["detail"] == "Sep 14, 2026 · 17:00–19:00"
    data = run(client, b)["data"]
    events = {e["title"]: e for e in data["events"]}
    kickoff, workshop, hours = events["Kickoff"], events["Design workshop"], events["Office hours"]
    assert (kickoff["startTime"], kickoff["endTime"], kickoff["category"]) == ("17:00", "19:00", "orientation")
    assert kickoff["location"] == "Hall A" and kickoff["host"] == "Dean Park" and kickoff["isRequired"] is True
    assert workshop["category"] == "workshop" and workshop["isRequired"] is False
    assert workshop["links"] == [{"label": "Link", "url": "https://zoom.us/j/123"}]
    assert hours["category"] == "office-hours" and hours["startTime"] == "10:00"


def test_a_calendar_export_matches_by_itself_and_updates_on_reimport(client):
    export = "Subject,Start Date,Start Time,End Date,End Time,All Day Event,Description,Location,Private\n" \
             "Partner meeting,09/18/2026,3:00 PM,09/18/2026,4:00 PM,False,Bring the plan,Room 4,False\n"
    sheet = read(client, export)
    b = body(sheet, "events")
    assert b["columns"] == ["title", "date", "start_time", "end_date", "end_time", "skip", "description", "location", "skip"]
    run(client, b)
    moved = export.replace("Room 4", "Room 9")
    p = preview(client, body(read(client, moved), "events"))
    assert (p["added"], p["updated"]) == (0, 1) and "Location: Room 9" in p["rows"][0]["notes"]


def test_events_need_a_title_and_date(client):
    sheet = read(client, "Title\nNo date\n")
    r = client.post("/api/import/preview", json=body(sheet, "events"))
    assert r.status_code == 400


# ---- Syncing other kinds ----


@pytest.fixture
def google(monkeypatch):
    sheet = {"text": SCHEDULE}
    monkeypatch.setattr(spreadsheets, "_download", lambda url: (sheet["text"].encode(), "text/csv"))
    return sheet


def test_a_synced_schedule(client, google):
    url = "https://docs.google.com/spreadsheets/d/sched1/edit"
    sheet = client.post("/api/import/sheet", json={"url": url}).json()["sheets"][0]
    run(client, {**body(sheet, "events"), "syncUrl": url, "syncName": "Schedule"})
    [source] = client.get("/api/import/sources").json()
    assert source["kind"] == "events"
    google["text"] += "Demo day,Dec 4 2026,1-5pm,Hall A,,Showcase,yes,\n"
    synced = client.post(f"/api/import/sources/{source['id']}/sync").json()
    assert (synced["added"], synced["unchanged"]) == (1, 3)


def test_a_start_column_is_the_start_time_and_google_formats_are_read(client):
    """As Google Sheets exports real date and time cells."""
    sheet = read(client, "Session,Date,Start,End,Mandatory?\nKickoff,9/14/2026,5:00:00 PM,7:00:00 PM,TRUE\n")
    b = body(sheet, "events")
    assert b["columns"] == ["title", "date", "start_time", "end_time", "required"]
    event = next(e for e in run(client, b)["data"]["events"] if e["title"] == "Kickoff")
    assert (event["date"], event["startTime"], event["endTime"], event["isRequired"]) == ("2026-09-14", "17:00", "19:00", True)


def test_a_start_column_with_dates_and_times_is_the_date(client):
    sheet = read(client, "Subject,Start,End\nKickoff,2026-09-14 17:00,2026-09-14 19:00\n")
    b = body(sheet, "events")
    assert b["columns"][:2] == ["title", "date"]
    event = next(e for e in run(client, b)["data"]["events"] if e["title"] == "Kickoff")
    assert (event["startTime"], event["endTime"]) == ("17:00", "19:00")
