"""Sign-up: a new organization gets its own empty space and its first manager.

It starts with one program and a first cohort, so every admin page works
straight away, plus the requirements and fields of the template chosen, if any. It never sees the demo organization's data.
"""

import datetime as dt

from sqlalchemy.orm import Session

from .. import models as m
from .. import schemas as s
from ..auth import MIN_PASSWORD, find_user, hash_password
from ..clock import DEFAULT_TIMEZONE, today_in, valid_timezone
from . import templates
from .actions import EMAIL, bad_request, new_id

MAX_NAME = 200
# A first cohort runs about one semester; it can be changed later.
FIRST_COHORT_WEEKS = 16


def _name(value: str, what: str) -> str:
    value = value.strip()
    if not value:
        raise bad_request(f"Enter {what}.")
    if len(value) > MAX_NAME:
        raise bad_request(f"Keep {what} under {MAX_NAME} characters.")
    return value


def term_name(day: dt.date) -> str:
    """Names the first cohort after the term it starts in, like "Fall 2026"."""
    season = "Spring" if day.month <= 5 else "Summer" if day.month <= 8 else "Fall"
    return f"{season} {day.year}"


def create_organization(session: Session, body: s.SignupRequest) -> m.User:
    """Checks everything first, then adds the organization, program, first cohort and manager.
    The organization takes the founder's time zone, and its first cohort starts today there."""
    organization_name = _name(body.organization_name, "your organization's name")
    program_name = _name(body.program_name, "your program's name")
    name = _name(body.name, "your name")
    email = body.email.strip()
    if not EMAIL.match(email):
        raise bad_request("Enter a valid email.")
    if len(body.password) < MIN_PASSWORD:
        raise bad_request(f"Use at least {MIN_PASSWORD} characters for your password.")
    if find_user(session, email):
        raise bad_request("There's already an account with this email. Sign in instead.")

    timezone = body.timezone if valid_timezone(body.timezone) else DEFAULT_TIMEZONE
    today = today_in(timezone)
    setup = body.setup or s.Setup()
    organization = m.Organization(
        id=new_id("org"), name=organization_name, timezone=timezone, setup=setup.model_dump(by_alias=True),
    )
    program = m.Program(id=new_id("prog"), organization_id=organization.id, name=program_name)
    cohort = m.Cohort(
        id=new_id("cohort"), program_id=program.id, name=term_name(today),
        start_date=today, end_date=today + dt.timedelta(weeks=FIRST_COHORT_WEEKS),
    )
    # Unconfirmed until they open the link emailed to them.
    user = m.User(
        id=new_id("user"), organization_id=organization.id, name=name, email=email, role="manager",
        password_hash=hash_password(body.password), email_verified=False,
    )
    session.add(organization)
    session.flush()
    session.add_all([program, user])
    session.flush()
    session.add(cohort)
    session.flush()
    templates.apply(session, cohort, body.template, teams=setup.features.teams)
    session.flush()
    return user
