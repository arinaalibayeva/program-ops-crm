"""Builds the CohortData the frontend works with from the database."""

import datetime as dt

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from . import models as m
from . import schemas as s
from .clock import cohort_today


def current_cohort(session: Session, organization_id: str) -> m.Cohort | None:
    """The cohort the app shows an organization: its most recently started one."""
    return session.scalars(
        select(m.Cohort)
        .join(m.Program, m.Program.id == m.Cohort.program_id)
        .where(m.Program.organization_id == organization_id)
        .order_by(m.Cohort.start_date.desc())
    ).first()


def user_cohort(session: Session, user: m.User) -> m.Cohort | None:
    """The cohort someone works in: their chosen program's most recent, or the
    organization's most recently started if they haven't chosen (or it's gone)."""
    if user.current_program_id:
        program = session.get(m.Program, user.current_program_id)
        if program is not None and program.organization_id == user.organization_id:
            cohort = program_cohort(session, program.id)
            if cohort is not None:
                return cohort
    return current_cohort(session, user.organization_id)


def program_cohort(session: Session, program_id: str) -> m.Cohort | None:
    """A program's most recently started cohort, for public links that only know their program."""
    return session.scalars(
        select(m.Cohort).where(m.Cohort.program_id == program_id).order_by(m.Cohort.start_date.desc())
    ).first()


def follow_up_days() -> int:
    # Imported here: services.flow needs this module's helpers in turn.
    from .services.flow import FOLLOW_UP_DAYS

    return FOLLOW_UP_DAYS


def organization_of(session: Session, cohort: m.Cohort) -> str:
    return session.get(m.Program, cohort.program_id).organization_id


# The whole cohort's history goes to timelines, newest first. A cohort with
# more than this many entries sends its most recent ones; the rest stay in the
# database.
ACTIVITY_LIMIT = 3000


def build_snapshot(session: Session, cohort: m.Cohort) -> s.CohortData:
    program = session.get(m.Program, cohort.program_id)
    today = cohort_today(session, cohort)
    enrollments = session.scalars(
        select(m.Enrollment)
        .where(m.Enrollment.cohort_id == cohort.id)
        .order_by(m.Enrollment.created_at, m.Enrollment.id)
    ).all()
    enrollment_ids = [e.id for e in enrollments]
    people = session.scalars(
        select(m.Person)
        .where(m.Person.id.in_([e.person_id for e in enrollments]))
        .order_by(m.Person.created_at, m.Person.id)
    ).all()
    teams = session.scalars(
        select(m.Team).where(m.Team.cohort_id == cohort.id).order_by(m.Team.created_at, m.Team.id)
    ).all()
    events = session.scalars(
        select(m.Event).where(m.Event.cohort_id == cohort.id).order_by(m.Event.date, m.Event.id)
    ).all()
    requirements = session.scalars(
        select(m.Requirement)
        .where(m.Requirement.cohort_id == cohort.id)
        .order_by(m.Requirement.position, m.Requirement.id)
    ).all()
    requirement_ids = [r.id for r in requirements]
    partners = session.scalars(
        select(m.Partner)
        .where(m.Partner.program_id == cohort.program_id)
        .order_by(m.Partner.created_at, m.Partner.id)
    ).all()
    contacts: dict[str, list[s.PartnerContact]] = {p.id: [] for p in partners}
    for c in session.scalars(
        select(m.PartnerContact)
        .where(m.PartnerContact.partner_id.in_(contacts.keys()))
        .order_by(m.PartnerContact.created_at, m.PartnerContact.id)
    ):
        contacts[c.partner_id].append(s.PartnerContact(id=c.id, name=c.name, title=c.title, email=c.email, phone=c.phone))

    organization = session.get(m.Organization, program.organization_id)
    return s.CohortData(
        organization=s.Organization(
            id=organization.id, name=organization.name, timezone=organization.timezone,
            setup=s.Setup.model_validate(organization.setup or {}),
        ),
        program=s.Program(id=program.id, name=program.name),
        demo=True if program.organization_id == m.DEMO_ORG_ID else None,
        cohort=s.Cohort(
            id=cohort.id,
            program_id=cohort.program_id,
            name=cohort.name,
            start_date=cohort.start_date,
            end_date=cohort.end_date,
        ),
        today=today,
        nudge_follow_up_days=follow_up_days(),
        people=[s.Person(id=p.id, name=p.name, email=p.email) for p in people],
        enrollments=[
            s.Enrollment(
                id=e.id,
                person_id=e.person_id,
                cohort_id=e.cohort_id,
                status=e.status,
                joined_at=e.joined_at,
                left_at=e.left_at,
                fields=e.fields or None,
                access_token=e.access_token,
            )
            for e in enrollments
        ],
        projects=[
            s.Project(
                id=p.id, cohort_id=p.cohort_id, title=p.title, partner_id=p.partner_id, description=p.description
            )
            for p in session.scalars(
                select(m.Project)
                .where(m.Project.cohort_id == cohort.id)
                .order_by(m.Project.created_at, m.Project.id)
            )
        ],
        teams=[
            s.Team(id=t.id, cohort_id=t.cohort_id, name=t.name, project_id=t.project_id, owner_id=t.owner_id,
                   access_token=t.access_token)
            for t in teams
        ],
        memberships=[
            s.TeamMembership(
                enrollment_id=x.enrollment_id, team_id=x.team_id, start_date=x.start_date, end_date=x.end_date
            )
            for x in session.scalars(
                select(m.TeamMembership)
                .where(m.TeamMembership.enrollment_id.in_(enrollment_ids))
                .order_by(m.TeamMembership.id)
            )
        ],
        events=[event_schema(e) for e in events],
        attendance=[
            s.Attendance(event_id=a.event_id, enrollment_id=a.enrollment_id, source=a.source)
            for a in session.scalars(
                select(m.Attendance)
                .where(m.Attendance.event_id.in_([e.id for e in events]))
                .order_by(m.Attendance.recorded_at)
            )
        ],
        requirements=[
            s.Requirement(id=r.id, name=r.name, scope=r.scope, type=r.type, params=r.params) for r in requirements
        ],
        completions=[
            s.Completion(requirement_id=c.requirement_id, subject_id=c.subject_id, completed_at=c.completed_at,
                         source=c.source)
            for c in session.scalars(select(m.Completion).where(m.Completion.requirement_id.in_(requirement_ids)))
        ],
        exemptions=[
            s.Exemption(requirement_id=x.requirement_id, subject_id=x.subject_id, reason=x.reason, until=x.until)
            for x in session.scalars(select(m.Exemption).where(m.Exemption.requirement_id.in_(requirement_ids)))
        ],
        partners=[
            s.Partner(
                id=p.id, program_id=p.program_id, name=p.name, website=p.website, description=p.description,
                owner_id=p.owner_id, contacts=contacts[p.id], stage=p.stage or "active", checklist=p.checklist or {},
            )
            for p in partners
        ],
        staff=[
            s.StaffMember(id=u.id, name=u.name, email=u.email, role=u.role, job_title=u.job_title)
            for u in session.scalars(
                select(m.User)
                .where(m.User.organization_id == program.organization_id, m.User.role != "participant")
                .order_by(m.User.created_at, m.User.id)
            )
        ],
        nudges=[
            s.Nudge(id=n.id, requirement_id=n.requirement_id, subject_id=n.subject_id, sent_by=n.sent_by, sent_on=n.sent_on,
                    follow_up_on=n.follow_up_on, resolved_on=n.resolved_on, outcome=n.outcome)
            for n in session.scalars(
                select(m.Nudge).where(m.Nudge.cohort_id == cohort.id).order_by(m.Nudge.sent_on, m.Nudge.id)
            )
        ],
        notes=[
            s.Note(
                id=n.id, subject_type=n.subject_type, subject_id=n.subject_id, body=n.body, author=n.author,
                follow_up_date=n.follow_up_date, follow_up_done=n.follow_up_done,
                created_at=as_utc(n.created_at), updated_at=as_utc(n.updated_at) if n.updated_at else None,
            )
            for n in session.scalars(
                select(m.Note)
                .where(
                    or_(
                        and_(m.Note.subject_type == "participant", m.Note.subject_id.in_(enrollment_ids)),
                        and_(m.Note.subject_type == "team", m.Note.subject_id.in_([t.id for t in teams])),
                        and_(m.Note.subject_type == "partner", m.Note.subject_id.in_([p.id for p in partners])),
                    )
                )
                .order_by(m.Note.created_at.desc(), m.Note.id)
            )
        ],
        submissions=[
            s.Submission(id=x.id, requirement_id=x.requirement_id, subject_id=x.subject_id, url=x.url, text=x.text,
                         submitted_by=x.submitted_by, submitted_on=x.submitted_on)
            for x in session.scalars(
                select(m.Submission).where(m.Submission.cohort_id == cohort.id)
                .order_by(m.Submission.submitted_on, m.Submission.created_at)
            )
        ],
        activities=[
            s.Activity(id=a.id, subject_type=a.subject_type, subject_id=a.subject_id, kind=a.kind, text=a.text,
                       tone=a.tone, actor=a.actor, on=a.on)
            for a in session.scalars(
                select(m.Activity)
                .where(m.Activity.cohort_id == cohort.id)
                .order_by(m.Activity.on.desc(), m.Activity.created_at.desc())
                .limit(ACTIVITY_LIMIT)
            )
        ],
        **record_snapshot(session, cohort),
        fields=[
            s.FieldDefinition(
                id=f.id,
                label=f.label,
                type=f.type,
                options=f.options,
                placeholder=f.placeholder,
                required=f.required,
                show_in_list=f.show_in_list,
                visible_to_participant=f.visible_to_participant,
                archived=f.archived or None,
            )
            for f in session.scalars(
                select(m.FieldDefinition)
                .where(m.FieldDefinition.program_id == cohort.program_id)
                .order_by(m.FieldDefinition.position, m.FieldDefinition.id)
            )
        ],
    )


def as_utc(value: dt.datetime) -> dt.datetime:
    """SQLite gives back naive datetimes; they were stored in UTC."""
    return value if value.tzinfo else value.replace(tzinfo=dt.timezone.utc)


def event_schema(e: m.Event) -> s.ProgramEvent:
    return s.ProgramEvent(
        id=e.id,
        cohort_id=e.cohort_id,
        title=e.title,
        category=e.category,
        date=e.date,
        end_date=e.end_date,
        start_time=e.start_time,
        end_time=e.end_time,
        location=e.location,
        host=e.host,
        description=e.description,
        links=e.links,
        is_required=e.is_required,
        partner_id=e.partner_id,
        completed=e.completed or None,
        checkin_token=e.checkin_token,
        checkin_code=e.checkin_code,
        attendance_taken=e.attendance_taken or None,
    )


def record_snapshot(session: Session, cohort: m.Cohort) -> dict:
    types = session.scalars(
        select(m.RecordType).where(m.RecordType.program_id == cohort.program_id).order_by(m.RecordType.position)
    ).all()
    type_ids = [t.id for t in types]
    fields: dict[str, list[s.RecordField]] = {t.id: [] for t in types}
    for f in session.scalars(
        select(m.RecordField).where(m.RecordField.type_id.in_(type_ids)).order_by(m.RecordField.position)
    ):
        fields[f.type_id].append(
            s.RecordField(
                id=f.id, label=f.label, type=f.type, options=f.options, required=f.required,
                link_to=f.link_to, multiple=f.multiple or None,
            )
        )
    calcs = session.scalars(
        select(m.Calculation)
        .where(m.Calculation.program_id == cohort.program_id)
        .order_by(m.Calculation.position)
    ).all()
    return dict(
        record_types=[
            s.RecordType(id=t.id, program_id=t.program_id, name=t.name, singular=t.singular, fields=fields[t.id])
            for t in types
        ],
        records=[
            s.CustomRecord(
                id=r.id, type_id=r.type_id, cohort_id=r.cohort_id, values=r.values,
                created_at=as_utc(r.created_at), updated_at=as_utc(r.updated_at) if r.updated_at else None,
            )
            for r in session.scalars(
                select(m.CustomRecord)
                .where(m.CustomRecord.cohort_id == cohort.id)
                .order_by(m.CustomRecord.created_at, m.CustomRecord.id)
            )
        ],
        calculations=[
            s.Calculation(
                id=c.id, program_id=c.program_id, label=c.label, on=c.on, kind=c.kind,
                source_type_id=c.source_type_id, via_field_id=c.via_field_id, date_field_id=c.date_field_id,
                filter=s.Condition.model_validate(c.filter) if c.filter else None,
            )
            for c in calcs
        ],
        rules=[
            s.Rule(
                id=r.id, calculation_id=r.calculation_id, op=r.op, value=r.value,
                when_empty=r.when_empty, status=r.status, message=r.message,
            )
            for r in session.scalars(
                select(m.Rule)
                .where(m.Rule.calculation_id.in_([c.id for c in calcs]))
                .order_by(m.Rule.position, m.Rule.id)
            )
        ],
        forms=[
            s.RecordForm(
                id=f.id, type_id=f.type_id, title=f.title, description=f.description, field_ids=f.field_ids,
                token=f.token, roster=f.roster, is_open=f.is_open,
            )
            for f in session.scalars(
                select(m.RecordForm).where(m.RecordForm.type_id.in_(type_ids)).order_by(m.RecordForm.position)
            )
        ],
    )
