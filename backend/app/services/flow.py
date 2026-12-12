"""Carrying actions forward, so nothing is a dead end.

* Every participant and team gets a personal page link, and every event
  except a deadline a short check-in code, as soon as they exist.
* A status that changes is written to the activity log once, which is what
  timelines read.
* A nudge waits for its follow-up date. When the problem it was about is
  gone, it's closed as resolved; when the date passes first, it's marked
  escalated, which moves it up the Today list. A partner has no status, so a
  nudge to a partner counts as sorted once there's contact after it: a note
  about the partner or one of its events.

sweep() does all of this. It runs when the cohort is opened and after every
saved change, and only writes when something actually changed. Callers hold
a lock on the cohort while it runs (see deps.py), so two people opening the
program at once don't both write the same thing.
"""

import datetime as dt
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from .. import schemas as s
from .actions import new_id
from .requirements import FLAGGED, plain_date

# A nudge is checked this many days after it was sent, unless it says otherwise.
FOLLOW_UP_DAYS = 3
# No 0/O or 1/I, so a code read aloud or off a slide is typed right.
CODE_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

STATUS_WORDS = {
    "on_track": "on track",
    "met": "on track",
    "at_risk": "at risk",
    "late": "late",
    "cant_meet": "unable to meet a requirement",
}
RANK = {"at_risk": 1, "late": 2, "cant_meet": 3}


def log(
    session: Session, cohort: m.Cohort, subject_type: str, subject_id: str, kind: str, text: str,
    today: dt.date, tone: str | None = None, actor: str | None = None,
) -> None:
    session.add(m.Activity(
        id=new_id("act"), cohort_id=cohort.id, subject_type=subject_type, subject_id=subject_id,
        kind=kind, text=text[:500], tone=tone, actor=actor, on=today,
    ))


def token() -> str:
    return secrets.token_urlsafe(18)


def checkin_code(session: Session) -> str:
    while True:
        code = "".join(secrets.choice(CODE_LETTERS) for _ in range(6))
        if session.scalars(select(m.Event.id).where(m.Event.checkin_code == code)).first() is None:
            return code


def ensure_links(session: Session, cohort: m.Cohort) -> bool:
    """Personal page links and check-in codes for whoever doesn't have one yet."""
    changed = False
    for e in session.scalars(select(m.Enrollment).where(m.Enrollment.cohort_id == cohort.id, m.Enrollment.access_token.is_(None))):
        e.access_token = token()
        changed = True
    for t in session.scalars(select(m.Team).where(m.Team.cohort_id == cohort.id, m.Team.access_token.is_(None))):
        t.access_token = token()
        changed = True
    # Deadlines take no check-ins, so they need no code.
    for ev in session.scalars(select(m.Event).where(
        m.Event.cohort_id == cohort.id, m.Event.checkin_code.is_(None), m.Event.category != "deadline",
    )):
        ev.checkin_code = checkin_code(session)
        changed = True
    return changed


def _requirement_ok(status: s.SubjectStatus, requirement_id: str) -> bool | None:
    """Whether the problem a nudge was about is gone. None when it can't tell."""
    result = next((r for r in status.results if r.requirement_id == requirement_id), None)
    if result is None:
        return None
    return result.status not in FLAGGED


def _note_status_changes(session: Session, cohort: m.Cohort, data: s.CohortData) -> bool:
    statuses = data.statuses
    if statuses is None:
        return False
    marks = {
        mk.subject_id: mk
        for mk in session.scalars(select(m.StatusMark).where(m.StatusMark.cohort_id == cohort.id))
    }
    first_time = not marks
    changed = False
    subjects = [("participant", k, v) for k, v in statuses.participants.items()] + [
        ("team", k, v) for k, v in statuses.teams.items()
    ]
    for kind, sid, st in subjects:
        now = "on_track" if st.status in ("met", "excused", "not_judged") else st.status
        mark = marks.get(sid)
        if mark is None:
            session.add(m.StatusMark(cohort_id=cohort.id, subject_id=sid, status=now, since=data.today))
            changed = True
            # The first look at a cohort only sets the marks; there's no "before" yet.
            if first_time or now == "on_track":
                continue
            before = "on_track"
        elif mark.status == now:
            continue
        else:
            before = mark.status
            mark.status, mark.since = now, data.today
            changed = True
        if RANK.get(now, 0) < RANK.get(before, 0):
            text = "Back on track" if now == "on_track" else f"Better: now {STATUS_WORDS[now]}"
            log(session, cohort, kind, sid, "status", text, data.today, tone="good")
        else:
            reason = st.issues[0].reason if st.issues else ""
            text = f"Now {STATUS_WORDS.get(now, now)}" + (f": {reason}" if reason else "")
            log(session, cohort, kind, sid, "status", text, data.today, tone="bad")
    return changed


def _partner_heard_from(session: Session, cohort: m.Cohort, partner_id: str, after: dt.date, today: dt.date) -> bool:
    """Contact with a partner after the day of a nudge: a note about it, or one of
    its events held since. Notes count by their day where the program runs, the
    same way the nudge was dated."""
    from ..clock import day_of

    for written in session.scalars(
        select(m.Note.created_at).where(m.Note.subject_type == "partner", m.Note.subject_id == partner_id)
    ):
        if day_of(session, cohort, written) > after:
            return True
    event = session.scalars(
        select(m.Event.id).where(
            m.Event.cohort_id == cohort.id, m.Event.partner_id == partner_id,
            m.Event.date > after, m.Event.date <= today,
        )
    ).first()
    return event is not None


def _follow_up_nudges(session: Session, cohort: m.Cohort, data: s.CohortData) -> bool:
    statuses = data.statuses
    if statuses is None:
        return False
    names = {r.id: r.name for r in data.requirements}
    changed = False
    for nudge in session.scalars(
        select(m.Nudge).where(m.Nudge.cohort_id == cohort.id, m.Nudge.resolved_on.is_(None))
    ):
        kind = "participant" if nudge.subject_id in statuses.participants else (
            "team" if nudge.subject_id in statuses.teams else "partner"
        )
        status = statuses.participants.get(nudge.subject_id) or statuses.teams.get(nudge.subject_id)
        ok: bool | None = None
        if kind == "partner":
            ok = _partner_heard_from(session, cohort, nudge.subject_id, nudge.sent_on, data.today)
        elif status is not None:
            ok = (
                _requirement_ok(status, nudge.requirement_id)
                if nudge.requirement_id
                else status.status not in FLAGGED
            )
        what = names.get(nudge.requirement_id or "", "the issue")
        if ok:
            nudge.resolved_on, nudge.outcome = data.today, "resolved"
            log(session, cohort, kind, nudge.subject_id, "nudge_resolved",
                f"Resolved after the nudge on {plain_date(nudge.sent_on)}: {what}", data.today, tone="good")
            changed = True
        elif nudge.follow_up_on and nudge.follow_up_on < data.today and nudge.outcome != "escalated":
            nudge.outcome = "escalated"
            log(session, cohort, kind, nudge.subject_id, "nudge_escalated",
                f"Not resolved by {plain_date(nudge.follow_up_on)}, after the nudge on {plain_date(nudge.sent_on)}: {what}",
                data.today, tone="bad")
            changed = True
    return changed


def sweep(session: Session, cohort: m.Cohort, data: s.CohortData) -> bool:
    """Carries the day forward for the cohort as `data` shows it. True when it wrote anything."""
    from .programs import latest_cohort

    latest = latest_cohort(session, cohort.program_id)
    if latest is None or latest.id != cohort.id:
        return False  # A past cohort's history stays as it was.
    changed = ensure_links(session, cohort)
    changed = _note_status_changes(session, cohort, data) or changed
    changed = _follow_up_nudges(session, cohort, data) or changed
    if cohort.swept_on != data.today:
        cohort.swept_on = data.today
        changed = True
    return changed


def default_follow_up(today: dt.date) -> dt.date:
    return today + dt.timedelta(days=FOLLOW_UP_DAYS)
