"""A program's events as a calendar feed (iCalendar, RFC 5545).

Each program has a private link. Pasted into Google Calendar, Outlook or Apple
Calendar, it shows the program's events next to the person's own and keeps them
up to date. It only goes one way: the calendar apps read it now and then (Google
every few hours) and never write back.

Times are written in UTC, worked out from the organization's time zone, so every
calendar app places them right without needing the zone's rules.
"""

import datetime as dt
import secrets
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..clock import DEFAULT_TIMEZONE, valid_timezone

CATEGORY_LABELS = {
    "workshop": "Workshop", "talk": "Talk or lecture", "panel": "Panel", "meeting": "Meeting",
    "all-hands": "All-hands", "office-hours": "Office hours", "mentoring": "Mentoring or 1:1",
    "orientation": "Orientation", "showcase": "Showcase or demo day", "partner": "Partner session",
    "networking": "Networking", "social": "Social", "deadline": "Deadline", "other": "Other",
}

# An event with a start time but no end time lasts this long. Deadlines are a moment.
DEFAULT_LENGTH = dt.timedelta(hours=1)


def feed_token(session: Session, program: m.Program, replace: bool = False) -> str:
    """The program's link secret, made the first time. Replacing it turns the old link off."""
    if program.calendar_token is None or replace:
        program.calendar_token = secrets.token_urlsafe(24)
        session.commit()
    return program.calendar_token


def program_by_token(session: Session, token: str) -> m.Program | None:
    if not token:
        return None
    return session.scalars(select(m.Program).where(m.Program.calendar_token == token)).first()


def build_feed(session: Session, program: m.Program, now: dt.datetime | None = None) -> str:
    """Every event of every cohort of the program, as an .ics file."""
    timezone, zone = program_zone(session, program)
    stamp = _utc(now or dt.datetime.now(dt.timezone.utc))
    events = program_events(session, program)
    partners = partner_names(session, program)

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Program Ops CRM//Calendar feed//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{_text(program.name)}",
        f"X-WR-TIMEZONE:{timezone}",
        # Asks apps that honor it to check hourly. Google decides for itself.
        "REFRESH-INTERVAL;VALUE=DURATION:PT1H",
        "X-PUBLISHED-TTL:PT1H",
    ]
    for event in events:
        lines += _event_lines(event, zone, stamp, partners.get(event.partner_id or ""))
    lines.append("END:VCALENDAR")
    return "".join(_fold(line) + "\r\n" for line in lines)


def event_span(event: m.Event, zone: ZoneInfo) -> tuple[dt.date, dt.date] | tuple[dt.datetime, dt.datetime]:
    """When an event starts and ends: dates for an all-day event, with the end
    the day after its last day as calendars want, or times in the program's zone.
    Shared by the feed and Google Calendar, so both show an event the same way."""
    start_time = _clock(event.start_time)
    if start_time is None:
        last = event.end_date if event.end_date and event.end_date > event.date else event.date
        return event.date, last + dt.timedelta(days=1)
    start = dt.datetime.combine(event.date, start_time, zone)
    end_time = _clock(event.end_time)
    if end_time is not None:
        end = dt.datetime.combine(event.end_date or event.date, end_time, zone)
        if end <= start:  # Runs past midnight, like 22:00–01:00.
            end += dt.timedelta(days=1)
    elif event.end_date and event.end_date > event.date:
        end = dt.datetime.combine(event.end_date, start_time, zone)
    else:
        end = start if event.category == "deadline" else start + DEFAULT_LENGTH
    return start, end


def program_zone(session: Session, program: m.Program) -> tuple[str, ZoneInfo]:
    """The time zone the program runs in, by name and as a zone."""
    organization = session.get(m.Organization, program.organization_id)
    timezone = organization.timezone if organization and valid_timezone(organization.timezone) else DEFAULT_TIMEZONE
    return timezone, ZoneInfo(timezone)


def partner_names(session: Session, program: m.Program) -> dict[str, str]:
    return {p.id: p.name for p in session.scalars(select(m.Partner).where(m.Partner.program_id == program.id))}


def program_events(session: Session, program: m.Program) -> list[m.Event]:
    """Every event of every cohort of the program."""
    return list(session.scalars(
        select(m.Event)
        .join(m.Cohort, m.Event.cohort_id == m.Cohort.id)
        .where(m.Cohort.program_id == program.id)
        .order_by(m.Event.date, m.Event.start_time, m.Event.id)
    ))


def _event_lines(event: m.Event, zone: ZoneInfo, stamp: str, partner: str | None) -> list[str]:
    lines = ["BEGIN:VEVENT", f"UID:{_raw(event.id)}@program-ops-crm", f"DTSTAMP:{stamp}"]
    is_deadline = event.category == "deadline"
    start, end = event_span(event, zone)
    if isinstance(start, dt.datetime):
        lines += [f"DTSTART:{_utc(start)}", f"DTEND:{_utc(end)}"]
    else:
        lines += [f"DTSTART;VALUE=DATE:{start:%Y%m%d}", f"DTEND;VALUE=DATE:{end:%Y%m%d}"]

    lines.append(f"SUMMARY:{_text(event.title)}")
    if event.location:
        lines.append(f"LOCATION:{_text(event.location)}")
    description = describe(event, partner)
    if description:
        lines.append(f"DESCRIPTION:{_text(description)}")
    links = [link for link in event.links or [] if isinstance(link, dict) and link.get("url")]
    if links:
        lines.append(f"URL:{_raw(links[0]['url'])}")
    lines.append(f"CATEGORIES:{_text(CATEGORY_LABELS.get(event.category, 'Other'))}")
    # Deadlines don't make someone look busy.
    lines.append(f"TRANSP:{'TRANSPARENT' if is_deadline else 'OPAQUE'}")
    lines.append("END:VEVENT")
    return lines


def describe(event: m.Event, partner: str | None) -> str:
    parts = []
    if event.description:
        parts.append(event.description.strip())
    details = []
    if event.host:
        details.append(f"Host: {event.host}")
    if partner:
        details.append(f"With: {partner}")
    if not event.is_required:
        details.append("Optional")
    if details:
        parts.append("\n".join(details))
    links = [link for link in event.links or [] if isinstance(link, dict) and link.get("url")]
    if links:
        parts.append("\n".join(f"{link.get('label') or 'Link'}: {link['url']}" for link in links))
    return "\n\n".join(parts)


def _clock(value: str | None) -> dt.time | None:
    """"HH:MM" as a time, or None when it's missing or not a time."""
    try:
        hours, minutes = (value or "").split(":")
        return dt.time(int(hours), int(minutes))
    except ValueError:
        return None


def _utc(moment: dt.datetime) -> str:
    return moment.astimezone(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _text(value: str) -> str:
    """Escapes text as the format wants: backslash, semicolon, comma and line breaks."""
    return (
        value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
        .replace("\r\n", "\\n").replace("\n", "\\n").replace("\r", "\\n")
    )


def _raw(value: str) -> str:
    """A value written as it is, minus line breaks, which would start a new line of the file."""
    return value.replace("\r", "").replace("\n", "")


def _fold(line: str) -> str:
    """Splits lines longer than 75 bytes, as the format wants, without cutting a character in two."""
    out, current = [], ""
    for char in line:
        limit = 75 if not out else 74  # A continuation line starts with a space.
        if len((current + char).encode()) > limit:
            out.append(current)
            current = char
        else:
            current += char
    out.append(current)
    return "\r\n ".join(out)
