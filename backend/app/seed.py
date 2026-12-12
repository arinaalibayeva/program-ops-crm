"""Loads the sample cohort into the database, as the demo organization's data.

    python -m app.seed          # only if the demo organization has no data yet
    python -m app.seed --reset  # wipe the demo organization's data and reload it

Other organizations' data is never touched.
"""

import datetime as dt
import json
import sys
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from . import models as m
from .db import SessionLocal
from .schemas import CohortData

SAMPLE = Path(__file__).parent / "sample" / "cohort.json"



def load_sample() -> CohortData:
    return CohortData.model_validate(json.loads(SAMPLE.read_text()))


# The demo is a fellowship whose teams are looked after by interns.
DEMO_SETUP = {
    "kind": "fellowship",
    "terms": {"staff": {"one": "Intern", "many": "Interns"}},
}


def ensure_demo_org(session: Session) -> None:
    organization = session.get(m.Organization, m.DEMO_ORG_ID)
    if organization is None:
        session.add(m.Organization(id=m.DEMO_ORG_ID, name=m.DEMO_ORG_NAME, setup=DEMO_SETUP))
        session.flush()
    elif organization.setup is None:
        organization.setup = DEMO_SETUP


def clear(session: Session, organization_id: str = m.DEMO_ORG_ID) -> None:
    """Deletes one organization's programs and everything in them, children
    before parents so foreign keys allow it. Accounts and sessions aren't
    sample data, so they stay."""
    programs = select(m.Program.id).where(m.Program.organization_id == organization_id)
    cohorts = select(m.Cohort.id).where(m.Cohort.program_id.in_(programs))
    types = select(m.RecordType.id).where(m.RecordType.program_id.in_(programs))
    calcs = select(m.Calculation.id).where(m.Calculation.program_id.in_(programs))
    events = select(m.Event.id).where(m.Event.cohort_id.in_(cohorts))
    requirements = select(m.Requirement.id).where(m.Requirement.cohort_id.in_(cohorts))
    enrollments = select(m.Enrollment.id).where(m.Enrollment.cohort_id.in_(cohorts))
    teams = select(m.Team.id).where(m.Team.cohort_id.in_(cohorts))
    partners = select(m.Partner.id).where(m.Partner.program_id.in_(programs))
    for statement in [
        delete(m.CohortChange).where(m.CohortChange.cohort_id.in_(cohorts)),
        delete(m.ImportSource).where(m.ImportSource.program_id.in_(programs)),
        delete(m.GoogleEvent).where(m.GoogleEvent.program_id.in_(programs)),
        delete(m.GoogleCalendar).where(m.GoogleCalendar.program_id.in_(programs)),
        delete(m.Rule).where(m.Rule.calculation_id.in_(calcs)),
        delete(m.Calculation).where(m.Calculation.id.in_(calcs)),
        delete(m.RecordForm).where(m.RecordForm.type_id.in_(types)),
        delete(m.CustomRecord).where(m.CustomRecord.type_id.in_(types) | m.CustomRecord.cohort_id.in_(cohorts)),
        delete(m.RecordField).where(m.RecordField.type_id.in_(types)),
        delete(m.RecordType).where(m.RecordType.id.in_(types)),
        delete(m.Nudge).where(m.Nudge.cohort_id.in_(cohorts)),
        delete(m.Submission).where(m.Submission.cohort_id.in_(cohorts)),
        delete(m.Activity).where(m.Activity.cohort_id.in_(cohorts)),
        delete(m.StatusMark).where(m.StatusMark.cohort_id.in_(cohorts)),
        delete(m.Note).where(
            ((m.Note.subject_type == "participant") & m.Note.subject_id.in_(enrollments))
            | ((m.Note.subject_type == "team") & m.Note.subject_id.in_(teams))
            | ((m.Note.subject_type == "partner") & m.Note.subject_id.in_(partners))
        ),
        delete(m.Attendance).where(m.Attendance.event_id.in_(events)),
        delete(m.Completion).where(m.Completion.requirement_id.in_(requirements)),
        delete(m.Exemption).where(m.Exemption.requirement_id.in_(requirements)),
        delete(m.TeamMembership).where(m.TeamMembership.team_id.in_(teams)),
        delete(m.Event).where(m.Event.id.in_(events)),
        delete(m.Requirement).where(m.Requirement.id.in_(requirements)),
        delete(m.Enrollment).where(m.Enrollment.id.in_(enrollments)),
        delete(m.Team).where(m.Team.id.in_(teams)),
        delete(m.Project).where(m.Project.cohort_id.in_(cohorts)),
        delete(m.PartnerContact).where(m.PartnerContact.partner_id.in_(partners)),
        delete(m.Partner).where(m.Partner.id.in_(partners)),
        delete(m.Person).where(m.Person.organization_id == organization_id),
        delete(m.FieldDefinition).where(m.FieldDefinition.program_id.in_(programs)),
        delete(m.Cohort).where(m.Cohort.id.in_(cohorts)),
        delete(m.Program).where(m.Program.id.in_(programs)),
    ]:
        session.execute(statement)


def add_sample_staff(session: Session, data: CohortData) -> None:
    """The interns who look after the sample teams. Accounts outlast a reset, so
    they're only added once. With no password, nobody can sign in as them until
    a manager sends them a link from Team access. The sample manager is added
    only when there's no manager yet, so the site works with sign-in off."""
    has_manager = (
        session.scalars(
            select(m.User).where(m.User.organization_id == m.DEMO_ORG_ID, m.User.role == "manager")
        ).first()
        is not None
    )
    for person in data.staff:
        if (person.role != "manager" or not has_manager) and session.get(m.User, person.id) is None:
            session.add(
                m.User(
                    id=person.id, organization_id=m.DEMO_ORG_ID, name=person.name, email=person.email,
                    role=person.role, job_title=person.job_title,
                )
            )
    session.flush()


def seed(session: Session, data: CohortData) -> None:
    # Increasing timestamps keep the sample's order when lists are sorted by creation time.
    base = dt.datetime(2026, 9, 1, tzinfo=dt.timezone.utc)

    def at(i: int) -> dt.datetime:
        return base + dt.timedelta(seconds=i)

    ensure_demo_org(session)
    session.add(m.Program(id=data.program.id, organization_id=m.DEMO_ORG_ID, name=data.program.name))
    c = data.cohort
    session.add(m.Cohort(id=c.id, program_id=c.program_id, name=c.name, start_date=c.start_date, end_date=c.end_date))
    session.add_all(
        m.Person(id=p.id, organization_id=m.DEMO_ORG_ID, name=p.name, email=p.email, created_at=at(i))
        for i, p in enumerate(data.people)
    )
    session.add_all(
        m.Enrollment(
            id=e.id, person_id=e.person_id, cohort_id=e.cohort_id, status=e.status,
            joined_at=e.joined_at, left_at=e.left_at, fields=e.fields or {}, created_at=at(i),
        )
        for i, e in enumerate(data.enrollments)
    )
    session.add_all(
        m.FieldDefinition(
            id=f.id, program_id=data.program.id, label=f.label, type=f.type, options=f.options,
            placeholder=f.placeholder, required=f.required, show_in_list=f.show_in_list,
            visible_to_participant=f.visible_to_participant, archived=bool(f.archived), position=i,
        )
        for i, f in enumerate(data.fields)
    )
    add_sample_staff(session, data)
    session.add_all(
        m.Partner(
            id=p.id, program_id=p.program_id, name=p.name, website=p.website, description=p.description,
            owner_id=p.owner_id, created_at=at(i), stage=p.stage, checklist=p.checklist or None,
        )
        for i, p in enumerate(data.partners)
    )
    session.flush()
    session.add_all(
        m.PartnerContact(
            id=c.id, partner_id=p.id, name=c.name, title=c.title, email=c.email, phone=c.phone, created_at=at(i),
        )
        for p in data.partners
        for i, c in enumerate(p.contacts)
    )
    session.add_all(
        m.Project(
            id=p.id, cohort_id=p.cohort_id, title=p.title, partner_id=p.partner_id,
            description=p.description, created_at=at(i),
        )
        for i, p in enumerate(data.projects)
    )
    session.flush()
    session.add_all(
        m.Team(
            id=t.id, cohort_id=t.cohort_id, name=t.name, project_id=t.project_id, owner_id=t.owner_id,
            created_at=at(i),
        )
        for i, t in enumerate(data.teams)
    )
    session.flush()
    session.add_all(
        m.TeamMembership(enrollment_id=x.enrollment_id, team_id=x.team_id, start_date=x.start_date, end_date=x.end_date)
        for x in data.memberships
    )
    session.add_all(
        m.Event(
            id=e.id, cohort_id=e.cohort_id, title=e.title, category=e.category, date=e.date,
            end_date=e.end_date, start_time=e.start_time, end_time=e.end_time, location=e.location,
            host=e.host, description=e.description,
            links=[link.model_dump() for link in e.links] if e.links else None,
            is_required=e.is_required, partner_id=e.partner_id, checkin_token=e.checkin_token,
            attendance_taken=bool(e.attendance_taken),
        )
        for e in data.events
    )
    session.add_all(
        m.Requirement(id=r.id, cohort_id=c.id, name=r.name, scope=r.scope, type=r.type, params=r.params, position=i)
        for i, r in enumerate(data.requirements)
    )
    session.flush()
    session.add_all(
        m.Attendance(event_id=a.event_id, enrollment_id=a.enrollment_id, source=a.source, recorded_at=at(i))
        for i, a in enumerate(data.attendance)
    )
    session.add_all(
        m.Completion(requirement_id=x.requirement_id, subject_id=x.subject_id, completed_at=x.completed_at,
                     source=x.source or "staff")
        for x in data.completions
    )
    session.add_all(
        m.Exemption(requirement_id=x.requirement_id, subject_id=x.subject_id, reason=x.reason, until=x.until)
        for x in data.exemptions
    )
    session.add_all(
        m.Note(
            id=n.id, subject_type=n.subject_type, subject_id=n.subject_id, body=n.body, author=n.author,
            follow_up_date=n.follow_up_date, follow_up_done=n.follow_up_done, created_at=n.created_at,
        )
        for n in data.notes
    )
    session.add_all(
        m.Nudge(
            id=n.id, cohort_id=c.id, requirement_id=n.requirement_id, subject_id=n.subject_id,
            sent_by=n.sent_by, sent_on=n.sent_on, follow_up_on=n.follow_up_on, resolved_on=n.resolved_on,
            outcome=n.outcome,
        )
        for n in data.nudges
    )
    session.add_all(
        m.Submission(
            id=x.id, cohort_id=c.id, requirement_id=x.requirement_id, subject_id=x.subject_id, url=x.url,
            text=x.text, submitted_by=x.submitted_by, submitted_on=x.submitted_on,
        )
        for x in data.submissions
    )
    session.add_all(
        m.Activity(
            id=a.id, cohort_id=c.id, subject_type=a.subject_type, subject_id=a.subject_id, kind=a.kind,
            text=a.text, tone=a.tone, actor=a.actor, on=a.on,
        )
        for a in data.activities
    )
    session.flush()
    seed_records(session, data)


def seed_records(session: Session, data: CohortData) -> None:
    for i, t in enumerate(data.record_types):
        session.add(m.RecordType(id=t.id, program_id=t.program_id, name=t.name, singular=t.singular, position=i))
        session.flush()
        session.add_all(
            m.RecordField(
                id=f.id, type_id=t.id, label=f.label, type=f.type, options=f.options, required=f.required,
                link_to=f.link_to, multiple=bool(f.multiple), position=j,
            )
            for j, f in enumerate(t.fields)
        )
    session.flush()
    session.add_all(
        m.CustomRecord(
            id=r.id, type_id=r.type_id, cohort_id=r.cohort_id, values=r.values,
            created_at=r.created_at, updated_at=r.updated_at,
        )
        for r in data.records
    )
    session.add_all(
        m.Calculation(
            id=c.id, program_id=c.program_id, label=c.label, on=c.on, kind=c.kind,
            source_type_id=c.source_type_id, via_field_id=c.via_field_id, date_field_id=c.date_field_id,
            filter=c.filter.model_dump(by_alias=True, exclude_none=True) if c.filter else None, position=i,
        )
        for i, c in enumerate(data.calculations)
    )
    session.flush()
    session.add_all(
        m.Rule(
            id=r.id, calculation_id=r.calculation_id, op=r.op, value=r.value, when_empty=r.when_empty,
            status=r.status, message=r.message, position=i,
        )
        for i, r in enumerate(data.rules)
    )
    session.add_all(
        m.RecordForm(
            id=f.id, type_id=f.type_id, title=f.title, description=f.description, field_ids=f.field_ids,
            token=f.token, roster=f.roster, is_open=f.is_open, position=i,
        )
        for i, f in enumerate(data.forms)
    )
    session.flush()


def reset(session: Session) -> None:
    clear(session)
    session.flush()
    seed(session, load_sample())


def main() -> None:
    with SessionLocal() as session:
        if "--reset" in sys.argv:
            reset(session)
        elif session.scalars(select(m.Program).where(m.Program.organization_id == m.DEMO_ORG_ID)).first() is None:
            seed(session, load_sample())
        else:
            print("Database already has data; use --reset to reload the sample.")
            return
        session.commit()
        print("Loaded the sample cohort.")


if __name__ == "__main__":
    main()
