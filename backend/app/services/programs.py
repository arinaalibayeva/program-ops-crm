"""An organization's programs, like a fellowship and a summer course side by
side. Each person works in one program at a time (the one they last opened),
and every admin page shows that program's current cohort."""

import datetime as dt

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models as m
from .. import schemas as s
from ..clock import today_in
from . import templates
from .actions import bad_request, new_id
from .signup import FIRST_COHORT_WEEKS, MAX_NAME, term_name


def latest_cohort(session: Session, program_id: str) -> m.Cohort | None:
    return session.scalars(
        select(m.Cohort).where(m.Cohort.program_id == program_id).order_by(m.Cohort.start_date.desc())
    ).first()


def own_program(session: Session, organization_id: str, program_id: str) -> m.Program:
    program = session.get(m.Program, program_id)
    if program is None or program.organization_id != organization_id:
        raise HTTPException(status_code=404, detail="Program not found.")
    return program


def all_programs(session: Session, organization_id: str, current: m.Cohort) -> list[s.ProgramSummary]:
    """Every program, the one being worked in first, then by name."""
    programs = session.scalars(
        select(m.Program).where(m.Program.organization_id == organization_id).order_by(m.Program.name)
    )
    found = []
    for program in programs:
        cohort = latest_cohort(session, program.id)
        if cohort is None:
            continue
        people = session.scalar(
            select(func.count()).select_from(m.Enrollment).where(
                m.Enrollment.cohort_id == cohort.id, m.Enrollment.status == "active"
            )
        )
        found.append(
            s.ProgramSummary(
                id=program.id, name=program.name, cohort_name=cohort.name, start_date=cohort.start_date,
                end_date=cohort.end_date, participants=people or 0, current=program.id == current.program_id,
            )
        )
    return sorted(found, key=lambda p: (not p.current, p.name.lower()))


def create(session: Session, user: m.User, body: s.NewProgram) -> m.Cohort:
    """Adds a program with its first cohort, and opens it for the person who made it."""
    name = body.name.strip()
    if not name:
        raise bad_request("Enter a name for the program.")
    if len(name) > MAX_NAME:
        raise bad_request(f"Keep the name under {MAX_NAME} characters.")
    taken = session.scalars(
        select(m.Program).where(m.Program.organization_id == user.organization_id, m.Program.name.ilike(name))
    ).first()
    if taken:
        raise bad_request("There's already a program with this name.")
    organization = session.get(m.Organization, user.organization_id)
    start = body.start_date or today_in(organization.timezone)
    end = body.end_date or start + dt.timedelta(weeks=FIRST_COHORT_WEEKS)
    if end <= start:
        raise bad_request("The end date must be after the start date.")

    program = m.Program(id=new_id("prog"), organization_id=user.organization_id, name=name)
    session.add(program)
    session.flush()
    cohort = m.Cohort(id=new_id("cohort"), program_id=program.id, name=term_name(start), start_date=start, end_date=end)
    session.add(cohort)
    session.flush()
    teams = (organization.setup or {}).get("features", {}).get("teams", True)
    templates.apply(session, cohort, body.template, teams=teams)
    user.current_program_id = program.id
    session.flush()
    return cohort


def open_program(session: Session, user: m.User, program_id: str) -> m.Cohort:
    program = own_program(session, user.organization_id, program_id)
    cohort = latest_cohort(session, program.id)
    if cohort is None:
        raise HTTPException(status_code=404, detail="This program has no cohort yet.")
    user.current_program_id = program.id
    return cohort
