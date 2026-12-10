"""Things only a manager does to the whole organization: download all of its
data, and delete it for good."""

import datetime as dt

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import models as m
from .. import schemas as s
from ..auth import verify_password
from ..seed import clear
from ..snapshot import build_snapshot
from .actions import bad_request


def export(session: Session, organization_id: str) -> dict:
    """Everything the organization has, every cohort included, as plain JSON.
    Passwords and sign-in links are left out."""
    organization = session.get(m.Organization, organization_id)
    programs = session.scalars(select(m.Program).where(m.Program.organization_id == organization_id)).all()
    cohorts = session.scalars(
        select(m.Cohort)
        .where(m.Cohort.program_id.in_([p.id for p in programs]))
        .order_by(m.Cohort.start_date)
    ).all()
    staff = session.scalars(
        select(m.User).where(m.User.organization_id == organization_id).order_by(m.User.created_at)
    ).all()
    return {
        "exportedAt": dt.datetime.now(dt.timezone.utc).isoformat(),
        "organization": {"id": organization.id, "name": organization.name, "timezone": organization.timezone},
        "staff": [
            {"id": u.id, "name": u.name, "email": u.email, "role": u.role, "jobTitle": u.job_title}
            for u in staff
        ],
        "cohorts": [
            build_snapshot(session, c).model_dump(mode="json", by_alias=True, exclude_none=True) for c in cohorts
        ],
    }


def delete_organization(session: Session, manager: m.User, body: s.DeleteOrganization) -> None:
    """Deletes the organization, its programs and everything in them, and every account in it."""
    if manager.organization_id == m.DEMO_ORG_ID:
        raise bad_request("The demo organization can't be deleted.")
    organization = session.get(m.Organization, manager.organization_id)
    if body.organization_name.strip().lower() != organization.name.strip().lower():
        raise bad_request("Type your organization's name exactly as it's shown.")
    if not verify_password(body.password, manager.password_hash):
        raise bad_request("That password isn't right.")

    clear(session, organization.id)
    users = select(m.User.id).where(m.User.organization_id == organization.id)
    for model in (m.Invite, m.EmailToken, m.UserSession, m.PersonalItem):
        session.execute(delete(model).where(model.user_id.in_(users)))
    session.execute(delete(m.User).where(m.User.organization_id == organization.id))
    session.delete(organization)
