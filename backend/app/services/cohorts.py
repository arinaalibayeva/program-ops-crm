"""Starting the next cohort of a program.

The app always shows an organization's most recently started cohort, so the new
one takes over straight away. The old cohort's data is kept (the organization
export includes it). Participant fields, partners and record types belong to the
program, so they carry over by themselves; requirements, events and participants
are copied only when asked, with dates moved by the gap between the two starts.
"""

import datetime as dt
import secrets

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from .. import schemas as s
from .actions import bad_request, new_id

MAX_NAME = 200


def _shift(value: str | None, by: dt.timedelta) -> str | None:
    if not value:
        return value
    try:
        return (dt.date.fromisoformat(value) + by).isoformat()
    except ValueError:
        return value


def all_cohorts(session: Session, organization_id: str, current: m.Cohort) -> list[s.CohortSummary]:
    """Every cohort of the organization's programs, newest first."""
    cohorts = session.scalars(
        select(m.Cohort)
        .join(m.Program, m.Program.id == m.Cohort.program_id)
        .where(m.Program.organization_id == organization_id)
        .order_by(m.Cohort.start_date.desc())
    )
    return [
        s.CohortSummary(id=c.id, name=c.name, start_date=c.start_date, end_date=c.end_date, current=c.id == current.id)
        for c in cohorts
    ]


def past_cohort(session: Session, organization_id: str, cohort_id: str) -> m.Cohort:
    """One of the organization's cohorts, to look at; 404 for anyone else's."""
    cohort = session.get(m.Cohort, cohort_id)
    program = session.get(m.Program, cohort.program_id) if cohort else None
    if program is None or program.organization_id != organization_id:
        raise HTTPException(status_code=404, detail="Cohort not found.")
    return cohort


def start_next(session: Session, current: m.Cohort, body: s.NewCohort) -> m.Cohort:
    name = body.name.strip()
    if not name:
        raise bad_request("Enter a name for the new cohort.")
    if len(name) > MAX_NAME:
        raise bad_request(f"Keep the name under {MAX_NAME} characters.")
    if body.end_date <= body.start_date:
        raise bad_request("The end date must be after the start date.")
    if body.start_date <= current.start_date:
        raise bad_request(f"The new cohort must start after this one ({current.start_date.isoformat()}).")
    taken = session.scalars(
        select(m.Cohort).where(m.Cohort.program_id == current.program_id, m.Cohort.name.ilike(name))
    ).first()
    if taken:
        raise bad_request("This program already has a cohort with this name.")

    cohort = m.Cohort(
        id=new_id("cohort"), program_id=current.program_id, name=name,
        start_date=body.start_date, end_date=body.end_date,
    )
    session.add(cohort)
    session.flush()
    gap = body.start_date - current.start_date

    if body.copy_requirements:
        for r in session.scalars(select(m.Requirement).where(m.Requirement.cohort_id == current.id)):
            params = dict(r.params)
            if "dueDate" in params:
                params["dueDate"] = _shift(params["dueDate"], gap)
            session.add(
                m.Requirement(
                    id=new_id("req"), cohort_id=cohort.id, name=r.name, scope=r.scope, type=r.type,
                    params=params, position=r.position,
                )
            )

    if body.copy_events:
        for e in session.scalars(select(m.Event).where(m.Event.cohort_id == current.id)):
            session.add(
                m.Event(
                    id=new_id("ev"), cohort_id=cohort.id, title=e.title, category=e.category,
                    date=e.date + gap, end_date=e.end_date + gap if e.end_date else None,
                    start_time=e.start_time, end_time=e.end_time, location=e.location, host=e.host,
                    description=e.description, links=e.links, is_required=e.is_required, partner_id=e.partner_id,
                    completed=False, checkin_token=f"chk-{secrets.token_urlsafe(9)}",
                )
            )

    if body.carry_participants:
        for e in session.scalars(
            select(m.Enrollment)
            .where(m.Enrollment.cohort_id == current.id, m.Enrollment.status == "active")
            .order_by(m.Enrollment.created_at, m.Enrollment.id)
        ):
            session.add(
                m.Enrollment(
                    id=new_id("enr"), person_id=e.person_id, cohort_id=cohort.id, status="active",
                    joined_at=body.start_date, fields=dict(e.fields or {}),
                )
            )
    session.flush()
    return cohort
