"""What day it is for an organization.

Each organization has one time zone, where its program runs, and "today" is the
date there. Everyone in the organization sees the same date wherever they are,
so they never disagree about whether a deadline has passed. The demo
organization keeps a fixed date (settings.demo_today) so its sample data
always looks the same.
"""

import datetime as dt
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

from sqlalchemy.orm import Session

from . import models as m
from .config import settings

DEFAULT_TIMEZONE = "UTC"


def valid_timezone(name: str | None) -> bool:
    """A real IANA time zone name, like "America/Los_Angeles"."""
    if not name or name not in available_timezones():
        return False
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return False
    return True


def today_in(timezone: str) -> dt.date:
    return dt.datetime.now(ZoneInfo(timezone)).date()


def organization_today(session: Session, organization_id: str) -> dt.date:
    if organization_id == m.DEMO_ORG_ID and settings.demo_today:
        return settings.demo_today
    return today_in(organization_timezone(session, organization_id))


def cohort_today(session: Session, cohort: m.Cohort) -> dt.date:
    return organization_today(session, session.get(m.Program, cohort.program_id).organization_id)


def organization_timezone(session: Session, organization_id: str) -> str:
    organization = session.get(m.Organization, organization_id)
    return organization.timezone if organization and organization.timezone else DEFAULT_TIMEZONE


def day_of(session: Session, cohort: m.Cohort, moment: dt.datetime) -> dt.date:
    """The day something happened, as the program counts days: the date in the
    organization's time zone, and never later than its "today" (the demo's
    "today" is fixed, while what's written in it happens now)."""
    organization_id = session.get(m.Program, cohort.program_id).organization_id
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=dt.timezone.utc)
    day = moment.astimezone(ZoneInfo(organization_timezone(session, organization_id))).date()
    return min(day, organization_today(session, organization_id))
