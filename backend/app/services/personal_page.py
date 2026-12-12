"""A participant's or team's own page, opened with a private link instead of
an account: what's due, what needs their attention and why, handing in work,
and checking in to today's events.

The link is the only key, like a calendar feed's. Staff can see and share it
from the participant's or team's page.
"""

import datetime as dt
import re

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from .. import schemas as s
from ..deps import bump, carry_forward, with_statuses
from . import flow, handoffs
from .actions import bad_request, new_id
from .import_values import setup_of
from .requirements import active_members, current_team_id

# Upcoming events shown, from today.
EVENT_DAYS = 45
URL = re.compile(r"^https?://\S+\.\S+$", re.I)


def _subject(session: Session, token: str) -> tuple[str, m.Enrollment | m.Team, m.Cohort]:
    if len(token) < 16:
        raise HTTPException(status_code=404, detail="This link doesn't work.")
    enrollment = session.scalars(select(m.Enrollment).where(m.Enrollment.access_token == token)).first()
    if enrollment is not None and enrollment.status == "active":
        return "participant", enrollment, session.get(m.Cohort, enrollment.cohort_id)
    team = session.scalars(select(m.Team).where(m.Team.access_token == token)).first()
    if team is not None:
        return "team", team, session.get(m.Cohort, team.cohort_id)
    raise HTTPException(status_code=404, detail="This link doesn't work.")


def _ended(session: Session, cohort: m.Cohort) -> bool:
    """A cohort that a newer one has replaced: its pages stay open to look back
    at, but nothing more can be handed in or checked in to there."""
    from .programs import latest_cohort

    latest = latest_cohort(session, cohort.program_id)
    return latest is not None and latest.id != cohort.id


def find(session: Session, token: str) -> None:
    """Raises 404 unless the link works; for counting wrong guesses before doing anything."""
    _subject(session, token)


def _first(name: str) -> str:
    return name.split(" ")[0]


def page(session: Session, token: str) -> s.PersonalPage:
    kind, subject, cohort = _subject(session, token)
    ended = _ended(session, cohort)
    data = with_statuses(session, cohort)
    statuses = data.statuses
    names = {p.id: p.name for p in data.people}
    enrollment_name = {e.id: names.get(e.person_id, "") for e in data.enrollments}
    teams = {t.id: t for t in data.teams}

    if kind == "participant":
        team_id = current_team_id(data, subject.id)
        own = statuses.participants.get(subject.id)
        team_status = statuses.teams.get(team_id) if team_id else None
        name = enrollment_name.get(subject.id, "")
        subject_ids = {"participant": subject.id, "team": team_id}
    else:
        team_id = subject.id
        own = statuses.teams.get(subject.id)
        team_status = None
        name = subject.name
        subject_ids = {"participant": None, "team": subject.id}

    results = {("participant", r.requirement_id): r for r in (own.results if kind == "participant" and own else [])}
    team_results = team_status.results if team_status else (own.results if kind == "team" and own else [])
    results.update({("team", r.requirement_id): r for r in team_results})

    deadlines: list[s.PersonalDeadline] = []
    for req in data.requirements:
        result = results.get((req.scope, req.id))
        if result is None or req.type not in ("complete_by", "record_by", "field_check"):
            continue
        sid = subject_ids[req.scope]
        submitted = next(
            (x for x in reversed(data.submissions) if x.requirement_id == req.id and x.subject_id == sid), None
        )
        due = req.params.get("dueDate")
        deadlines.append(s.PersonalDeadline(
            requirement_id=req.id, name=req.name, description=req.params.get("description"),
            due=dt.date.fromisoformat(str(due)[:10]) if due else None,
            status=result.status, reason=result.reason, next_step=result.next_step,
            can_submit=not ended and req.type == "complete_by" and result.status != "excused", submitted=submitted,
        ))
    deadlines.sort(key=lambda d: (d.status == "met", d.due or dt.date.max))

    issues = list(own.issues if own else [])
    if team_status:
        issues += [i for i in team_status.issues if i.reason not in {x.reason for x in issues}]

    attended = {a.event_id for a in data.attendance if kind == "participant" and a.enrollment_id == subject.id}
    events = [
        s.PersonalEvent(
            id=e.id, title=e.title, category=e.category, date=e.date, end_date=e.end_date, start_time=e.start_time,
            end_time=e.end_time, location=e.location, is_required=e.is_required,
            can_check_in=not ended and kind == "participant" and e.date <= data.today <= (e.end_date or e.date),
            checked_in=e.id in attended,
        )
        for e in data.events
        if e.category != "deadline" and (e.end_date or e.date) >= data.today
        and e.date <= data.today + dt.timedelta(days=EVENT_DAYS)
    ]

    organization = data.organization
    return s.PersonalPage(
        kind=kind, name=name, program=data.program.name, organization=organization.name if organization else "",
        terms=organization.setup.terms if organization else s.Terms(), today=data.today,
        team=teams[team_id].name if team_id and team_id in teams and kind == "participant" else None,
        members=[_first(enrollment_name[e.id]) for e in active_members(data, team_id)] if kind == "team" else [],
        status=own.status if own else "on_track", issues=issues, deadlines=deadlines, events=events,
        ended=ended,
    )


def _member_named(data: s.CohortData, team_id: str, name: str | None) -> str:
    """Who on the team is handing in, from the first names their page lists.
    Only a current member counts; staff then see their full name."""
    given = (name or "").strip().lower()
    if not given:
        raise bad_request("Choose who's handing it in.")
    people = {p.id: p.name for p in data.people}
    persons = {e.id: e.person_id for e in data.enrollments}
    names = [people.get(persons.get(e.id), "") for e in active_members(data, team_id)]
    matches = [n for n in names if n and (n.lower() == given or _first(n).lower() == given)]
    if not matches:
        raise bad_request("Choose your name from the team's list.")
    # Two members with the same first name: the first name is all that's known.
    return matches[0] if len(matches) == 1 else _first(matches[0])


def submit(session: Session, token: str, body: s.PersonalSubmit) -> None:
    """Hands in work: a link, a short text or both. It completes the requirement."""
    kind, subject, cohort = _subject(session, token)
    if _ended(session, cohort):
        raise bad_request("This program has ended, so there's nothing more to hand in.")
    req = session.get(m.Requirement, body.requirement_id)
    if req is None or req.cohort_id != cohort.id or req.type != "complete_by":
        raise bad_request("That can't be handed in here.")
    data = with_statuses(session, cohort)
    if kind == "participant":
        team_id = current_team_id(data, subject.id)
        subject_id = subject.id if req.scope == "participant" else team_id
        people = {p.id: p.name for p in data.people}
        by = people.get(subject.person_id)
    else:
        if req.scope != "team":
            raise bad_request("That's handed in by each person, from their own link.")
        subject_id, by = subject.id, None
    if subject_id is None:
        raise bad_request("You're not in a team yet, so this can't be handed in.")
    excused = session.get(m.Exemption, (req.id, subject_id))
    if excused is not None and (excused.until is None or excused.until >= data.today):
        raise bad_request("You're excused from this one, so there's nothing to hand in.")
    url = (body.url or "").strip() or None
    text = (body.text or "").strip()[:2000] or None
    if url and (len(url) > 2000 or not URL.match(url)):
        raise bad_request("That link doesn't look right. It should start with https:// and be under 2,000 characters.")
    if not url and not text:
        raise bad_request("Add a link or a short note.")
    if kind == "team":
        by = _member_named(data, subject.id, body.name)
    today = data.today
    session.add(m.Submission(
        id=new_id("sub"), cohort_id=cohort.id, requirement_id=req.id, subject_id=subject_id,
        url=url, text=text, submitted_by=by, submitted_on=today,
    ))
    if session.get(m.Completion, (req.id, subject_id)) is None:
        session.add(m.Completion(requirement_id=req.id, subject_id=subject_id, completed_at=today, source="submission"))
    flow.log(session, cohort, req.scope, subject_id, "submission", f"Handed in {req.name}", today, tone="good", actor=by)
    # The next step, handed off: whoever looks after them hears of it on Today.
    team = session.get(m.Team, subject_id) if req.scope == "team" else (
        session.get(m.Team, current_team_id(data, subject_id)) if current_team_id(data, subject_id) else None
    )
    if req.scope == "team":
        who = f"{setup_of(session, cohort).terms.team.one} {team.name}" if team else "A team"
    else:
        who = next((p.name for p in data.people if p.id == subject.person_id), "Someone")
    handoffs.after_hand_in(session, cohort, req, subject_id, who, team, by, url, text)
    bump(session, cohort)
    session.commit()
    carry_forward(session, cohort)


def check_in(session: Session, token: str, event_id: str) -> s.CheckinResult:
    kind, subject, cohort = _subject(session, token)
    if kind != "participant":
        raise bad_request("Each person checks in from their own link.")
    if _ended(session, cohort):
        raise bad_request("This program has ended, so there's nothing to check in to.")
    event = session.get(m.Event, event_id)
    if event is None or event.cohort_id != cohort.id:
        raise HTTPException(status_code=404, detail="Event not found.")
    if event.category == "deadline":
        raise bad_request("Deadlines don't take check-ins.")
    from ..clock import cohort_today

    today = cohort_today(session, cohort)
    if today < event.date:
        return s.CheckinResult(status="not_open")
    if today > (event.end_date or event.date):
        return s.CheckinResult(status="closed")
    person = session.get(m.Person, subject.person_id)
    first_name = _first(person.name) if person else None
    if session.get(m.Attendance, (event.id, subject.id)):
        return s.CheckinResult(status="already_checked_in", first_name=first_name)
    session.add(m.Attendance(event_id=event.id, enrollment_id=subject.id, source="link"))
    bump(session, cohort)
    session.commit()
    carry_forward(session, cohort)
    return s.CheckinResult(status="checked_in", first_name=first_name)


def token_for_code(session: Session, code: str) -> str:
    event = session.scalars(
        select(m.Event).where(m.Event.checkin_code == code.strip().upper(), m.Event.category != "deadline")
    ).first()
    if event is None:
        raise HTTPException(status_code=404, detail="That code doesn't match an event. Check it and try again.")
    return event.checkin_token
