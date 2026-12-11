"""The program's calendar feed: a private link that calendar apps subscribe to."""

import datetime as dt

import pytest

from app import models as m
from app.services import calendar_feed
from tests.conftest import PASSWORD

NOW = dt.datetime(2027, 1, 5, 12, 0, tzinfo=dt.timezone.utc)


def unfolded(ics: str) -> list[str]:
    """The feed's lines with long ones joined back together."""
    assert ics.endswith("\r\n")
    return ics.replace("\r\n ", "").split("\r\n")[:-1]


def events_of(ics: str) -> dict[str, dict[str, str]]:
    """Each event's properties, by title."""
    found, current = {}, None
    for line in unfolded(ics):
        if line == "BEGIN:VEVENT":
            current = {}
        elif line == "END:VEVENT":
            found[current["SUMMARY"]] = current
            current = None
        elif current is not None:
            key, value = line.split(":", 1)
            current[key] = value
    return found


@pytest.fixture
def program(session_factory):
    """A program in Los Angeles with one of each kind of event, across two cohorts."""
    with session_factory() as s:
        s.add(m.Organization(id="org-cal", name="Cal Org", timezone="America/Los_Angeles"))
        s.add(m.Program(id="prog-cal", organization_id="org-cal", name="Fellows, 2027"))
        s.add(m.Partner(id="partner-cal", program_id="prog-cal", name="River Trust"))
        for cohort_id, start in (("cal-old", dt.date(2026, 1, 1)), ("cal-new", dt.date(2027, 1, 1))):
            s.add(m.Cohort(id=cohort_id, program_id="prog-cal", name=cohort_id,
                           start_date=start, end_date=start + dt.timedelta(days=120)))
        s.flush()

        def event(id, title, cohort="cal-new", **values):
            values.setdefault("category", "workshop")
            values.setdefault("date", dt.date(2027, 3, 4))
            s.add(m.Event(id=id, cohort_id=cohort, title=title, checkin_token=f"chk-{id}", **values))

        event("e1", "Kickoff", start_time="17:00", end_time="19:00", location="Hall A, 2nd floor",
              host="Ada", description="Bring a laptop.\nDinner after; RSVP.",
              links=[{"label": "Slides", "url": "https://example.edu/slides"}])
        event("e2", "Retreat", date=dt.date(2027, 3, 10), end_date=dt.date(2027, 3, 12))
        event("e3", "Proposal due", category="deadline", start_time="23:59")
        event("e4", "Office hours", start_time="14:00", is_required=False, partner_id="partner-cal")
        event("e5", "Late show", start_time="22:00", end_time="01:00")
        event("e6", "Last year's demo day", cohort="cal-old", date=dt.date(2026, 4, 1))
        event("e7", "Summer social", date=dt.date(2027, 7, 1), start_time="18:00", end_time="20:00")
        event("e8", "Bad time", start_time="soon")
        s.commit()
    return "prog-cal"


def feed(session_factory, program_id):
    with session_factory() as s:
        return calendar_feed.build_feed(s, s.get(m.Program, program_id), now=NOW)


def test_events_are_placed_at_the_programs_local_time(session_factory, program):
    ics = feed(session_factory, program)
    lines = unfolded(ics)
    assert lines[0] == "BEGIN:VCALENDAR" and lines[-1] == "END:VCALENDAR"
    assert "X-WR-CALNAME:Fellows\\, 2027" in lines
    assert "X-WR-TIMEZONE:America/Los_Angeles" in lines

    events = events_of(ics)
    # March 4 is still standard time in Los Angeles (UTC-8); July is daylight time (UTC-7).
    assert events["Kickoff"]["DTSTART"] == "20270305T010000Z"
    assert events["Kickoff"]["DTEND"] == "20270305T030000Z"
    assert events["Summer social"]["DTSTART"] == "20270702T010000Z"
    # Past midnight ends the next day.
    assert events["Late show"]["DTEND"] == "20270305T090000Z"
    # No end time: an hour, but a deadline is a moment that doesn't make anyone busy.
    assert events["Office hours"]["DTEND"] == "20270304T230000Z"
    assert events["Proposal due"]["DTSTART"] == events["Proposal due"]["DTEND"] == "20270305T075900Z"
    assert events["Proposal due"]["TRANSP"] == "TRANSPARENT"
    assert events["Kickoff"]["TRANSP"] == "OPAQUE"


def test_all_day_events_end_the_day_after_their_last_day(session_factory, program):
    events = events_of(feed(session_factory, program))
    assert events["Retreat"]["DTSTART;VALUE=DATE"] == "20270310"
    assert events["Retreat"]["DTEND;VALUE=DATE"] == "20270313"
    # A time that isn't one is read as all day rather than breaking the feed.
    assert events["Bad time"]["DTSTART;VALUE=DATE"] == "20270304"
    assert events["Bad time"]["DTEND;VALUE=DATE"] == "20270305"


def test_details_are_escaped_and_kept(session_factory, program):
    events = events_of(feed(session_factory, program))
    kickoff = events["Kickoff"]
    assert kickoff["LOCATION"] == "Hall A\\, 2nd floor"
    assert kickoff["DESCRIPTION"] == (
        "Bring a laptop.\\nDinner after\\; RSVP.\\n\\nHost: Ada\\n\\nSlides: https://example.edu/slides"
    )
    assert kickoff["URL"] == "https://example.edu/slides"
    assert kickoff["CATEGORIES"] == "Workshop"
    assert kickoff["UID"] == "e1@program-ops-crm"
    assert kickoff["DTSTAMP"] == "20270105T120000Z"
    assert events["Office hours"]["DESCRIPTION"] == "With: River Trust\\nOptional"


def test_every_cohort_of_the_program_and_nothing_else(session_factory, program):
    events = events_of(feed(session_factory, program))
    assert "Last year's demo day" in events
    assert len(events) == 8
    with session_factory() as s:
        other = s.query(m.Program).filter(m.Program.organization_id == m.DEMO_ORG_ID).first().id
    assert "Kickoff" not in events_of(feed(session_factory, other))


def test_long_lines_are_folded_without_splitting_characters(session_factory, program):
    with session_factory() as s:
        s.get(m.Event, "e1").description = "Café ☕ " * 40
        s.commit()
    ics = feed(session_factory, program)
    for line in ics.split("\r\n"):
        assert len(line.encode()) <= 75
    assert events_of(ics)["Kickoff"]["DESCRIPTION"].startswith("Café ☕ Café ☕")


# ---- Through the API ----


def test_the_link_needs_staff_but_the_feed_needs_only_the_link(client, anonymous):
    link = client.get("/api/calendar-link")
    assert link.status_code == 200
    path = link.json()["path"]
    assert path.startswith("/api/calendar/") and path.endswith(".ics")
    # Asking again gives the same link, so calendars that already have it keep working.
    assert client.get("/api/calendar-link").json()["path"] == path

    client.post("/api/auth/logout")
    response = anonymous.get(path)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/calendar")
    assert "BEGIN:VEVENT" in response.text
    assert anonymous.get("/api/calendar-link").status_code == 401
    assert anonymous.get("/api/calendar/not-a-real-token.ics").status_code == 404


def test_a_participant_cannot_get_the_link(anonymous):
    assert anonymous.post("/api/auth/login", json={"email": "pat@example.edu", "password": PASSWORD}).status_code == 200
    assert anonymous.get("/api/calendar-link").status_code == 403


def test_replacing_the_link_turns_the_old_one_off(client):
    old = client.get("/api/calendar-link").json()["path"]
    new = client.post("/api/calendar-link/replace").json()["path"]
    assert new != old
    assert client.get(old).status_code == 404
    assert client.get(new).status_code == 200
    assert client.get("/api/calendar-link").json()["path"] == new
