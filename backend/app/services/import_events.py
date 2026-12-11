"""Importing events: a schedule from a sheet, or a calendar export.

Google Calendar and Outlook CSV exports ("Subject, Start Date, Start Time,
End Date, End Time, Location, Description") match by themselves. Times can be
written "14:00", "2pm" or as a range like "2–4pm", and a date with a time in
it gives the start time too. An event with the same title on the same day as
one already in the cohort is updated rather than added twice.
"""

import datetime as dt
import re
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from .. import schemas as s
from .actions import bad_request, new_id
from .import_values import NO, YES, Plan, Row, _date, _plain, date_orders_for, key, setup_of, skip, width
from .spreadsheets import Sheet

TARGETS = {"title", "date", "end_date", "start_time", "end_time", "time", "location", "host", "description",
           "category", "required", "link", "skip"}

WORDS = {
    "title": ["title", "event", "event name", "event title", "name", "subject", "session", "session name",
              "activity", "what", "topic"],
    "date": ["date", "start date", "day", "when", "event date"],
    "end_date": ["end date"],
    "start_time": ["start time", "start", "from", "begins", "starts", "start at"],
    "end_time": ["end time", "to", "ends", "until", "end at", "end"],
    "time": ["time", "times", "time slot", "slot", "hours"],
    "location": ["location", "where", "room", "venue", "place", "address"],
    "host": ["host", "speaker", "presenter", "facilitator", "led by", "organizer", "organiser", "speakers",
             "meeting organizer"],
    "description": ["description", "details", "notes", "about", "agenda", "summary"],
    "category": ["category", "categories", "type", "kind", "event type", "format"],
    "required": ["required", "mandatory", "is required", "attendance required", "required attendance"],
    "link": ["link", "url", "zoom", "zoom link", "meeting link", "website", "join link", "video link"],
}

CATEGORIES = {
    "workshop": ["workshop", "training", "lab", "bootcamp"],
    "talk": ["talk", "lecture", "keynote", "seminar", "speaker"],
    "panel": ["panel"],
    "meeting": ["meeting", "sync", "check in", "check-in", "standup", "1:1", "one on one"],
    "all-hands": ["all hands", "all-hands", "town hall"],
    "office-hours": ["office hours", "office-hours", "drop in", "drop-in"],
    "mentoring": ["mentoring", "mentor", "coaching"],
    "orientation": ["orientation", "onboarding", "kickoff", "kick off", "welcome"],
    "showcase": ["showcase", "demo", "demo day", "presentation", "final"],
    "partner": ["partner", "client", "sponsor"],
    "networking": ["networking", "mixer"],
    "social": ["social", "party", "dinner", "lunch", "celebration", "game"],
    "deadline": ["deadline", "due", "submission"],
}


def guess(session: Session, cohort: m.Cohort, sheet: Sheet) -> list[str]:
    """By header, then a date-and-time column ("Start", "When") is the date
    when nothing else is."""
    columns = ["skip"] * len(sheet.headers)
    taken: set[str] = set()
    for i, header in enumerate(sheet.headers):
        h = _plain(header)
        for target, words in WORDS.items():
            if target not in taken and h in words:
                columns[i] = target
                taken.add(target)
                break
    if "date" not in taken:
        for i, header in enumerate(sheet.headers):
            values = [r[i] for r in sheet.rows if r[i].strip()]
            if columns[i] in ("skip", "start_time") and values and all(_date(v, "mdy") or _date(v, "dmy") for v in values):
                columns[i] = "date"
                break
    return columns


def category_of(text: str) -> str | None:
    t = key(text)
    for category, words in CATEGORIES.items():
        if t == category or any(w in t for w in words):
            return category
    return None


def parse_time(text: str) -> str | None:
    """'14:00', '2pm', '2:30 PM', '9.30' as HH:MM."""
    t = text.strip().lower().replace(".", ":")
    match = re.match(r"^(\d{1,2})(?::(\d{2}))?(?::\d{2})?\s*([ap])?\.?m?\.?$", t)
    if not match:
        return None
    hour, minute, half = int(match.group(1)), int(match.group(2) or 0), match.group(3)
    if half == "p" and hour < 12:
        hour += 12
    if half == "a" and hour == 12:
        hour = 0
    if hour > 23 or minute > 59 or (half is None and match.group(2) is None and hour > 23):
        return None
    return f"{hour:02d}:{minute:02d}"


def parse_range(text: str) -> tuple[str | None, str | None]:
    """'2–4pm', '2pm - 4pm', '14:00–16:00': a start and end, with am/pm shared."""
    parts = re.split(r"\s*(?:-|–|—|to)\s*", text.strip().lower(), maxsplit=1)
    if len(parts) == 1:
        return parse_time(parts[0]), None
    start, end = parts
    half = re.search(r"([ap])\.?m\.?$", end)
    if half and not re.search(r"[ap]\.?m\.?$", start):
        start_try = parse_time(f"{start}{half.group(1)}m")
        # "11–1pm" starts in the morning.
        if start_try and parse_time(end) and start_try > parse_time(end):
            start_try = parse_time(f"{start}am")
        return start_try, parse_time(end)
    return parse_time(start), parse_time(end)


def _time_in(text: str) -> str | None:
    """The time in a date like '2026-09-07 14:00' or 'Sep 7, 2026 2:00 PM'."""
    match = re.search(r"(\d{1,2}:\d{2}(?::\d{2})?\s*(?:[ap]\.?m\.?)?)\s*$", text.strip(), re.I)
    return parse_time(match.group(1)) if match else None


def plan(session: Session, cohort: m.Cohort, body: s.ImportRequest) -> Plan:
    headers = body.headers
    columns = [c if c in TARGETS else "skip" for c in body.columns]
    for target in TARGETS - {"skip"}:
        if columns.count(target) > 1:
            raise bad_request(f"Only one column can be the {target.replace('_', ' ')}.")
    if "title" not in columns or "date" not in columns:
        raise bad_request("Choose the columns with each event's title and date.")
    setup = setup_of(session, cohort)
    rows = width(body.rows, len(headers))
    col = {t: columns.index(t) for t in TARGETS if t in columns}
    default_order = "mdy" if setup.time_format == "12h" else "dmy"
    orders = date_orders_for(headers, rows, [col[t] for t in ("date", "end_date") if t in col], default_order,
                             body.date_orders)

    existing = {
        (key(e.title), e.date): e for e in session.scalars(select(m.Event).where(m.Event.cohort_id == cohort.id))
    }
    seen: dict[tuple[str, dt.date], int] = {}
    planned: list[Row] = []
    for n, raw in enumerate(rows):
        line = n + 2
        get = lambda t: raw[col[t]].strip() if t in col else ""  # noqa: E731
        title = get("title")
        row = Row(line=line, title=title)
        planned.append(row)
        if not title:
            skip(row, "Empty row" if not any(c.strip() for c in raw) else "No title")
            continue
        date_text = get("date")
        # Notion writes a range in one cell: "Sep 14, 2026 5:00 PM → 7:00 PM",
        # or "Sep 14, 2026 → Sep 16, 2026" for several days.
        range_end = ""
        if "→" in date_text:
            date_text, range_end = (x.strip() for x in date_text.split("→", 1))
        date = _date(date_text, orders[headers[col["date"]]]) if date_text else None
        if not date:
            skip(row, f"“{date_text}” isn't a date" if date_text else "No date")
            continue
        values: dict[str, object] = {"title": title[:200], "date": dt.date.fromisoformat(date)}

        start = (parse_time(get("start_time")) or _time_in(get("start_time"))) if get("start_time") else None
        end = (parse_time(get("end_time")) or _time_in(get("end_time"))) if get("end_time") else None
        if get("time"):
            start, end = (start, end) if start else parse_range(get("time"))
            if not start:
                row.notes.append(f"“{get('time')}” isn't a time; left empty")
        start = start or _time_in(date_text)
        if range_end:
            end = end or parse_time(range_end) or _time_in(range_end)
            last_day = _date(range_end, orders[headers[col["date"]]])
            if last_day and last_day > date and not get("end_date"):
                values["end_date"] = dt.date.fromisoformat(last_day)
        for label, target, value in (("start", "start_time", start), ("end", "end_time", end)):
            if get(target) and not value:
                row.notes.append(f"“{get(target)}” isn't a {label} time; left empty")
        end_date_text = get("end_date")
        if end_date_text:
            end_date = _date(end_date_text, orders.get(headers[col["end_date"]], default_order))
            if end_date and end_date > date:
                values["end_date"] = dt.date.fromisoformat(end_date)
            end = end or _time_in(end_date_text)
        if start:
            values["start_time"] = start
        if end and (not start or end > start or "end_date" in values):
            values["end_time"] = end
        for target in ("location", "host", "description"):
            if get(target):
                values[target] = get(target)
        category = category_of(get("category")) if get("category") else None
        if get("category") and not category:
            row.notes.append(f"“{get('category')}” isn't a category; saved as Other")
        values["category"] = category or category_of(title) or "other"
        if get("required"):
            answer = get("required").lower()
            if answer in YES:
                values["is_required"] = True
            elif answer in NO or answer in ("optional", "not required"):
                values["is_required"] = False
        if get("link"):
            url = get("link")
            values["links"] = [{"label": "Link", "url": url if re.match(r"^https?://", url) else f"https://{url}"}]

        d = values["date"]
        row.detail = f"{d:%b} {d.day}, {d.year}"
        if start:
            row.detail += f" · {start}" + (f"–{values['end_time']}" if values.get("end_time") else "")
        row.values = values
        row.shown = {k: str(v) for k, v in values.items() if k in ("location", "host", "category")}

        dedupe = (key(title), values["date"])
        if dedupe in seen:
            skip(row, f"Same event as row {seen[dedupe]}")
            continue
        seen[dedupe] = line
        event = existing.get(dedupe)
        row.data = {"event": event}
        if event is None:
            row.action = "add"
            continue
        if not body.update:
            skip(row, "Already in the calendar")
            continue
        # A category worked out from the title never replaces one already chosen.
        if "category" not in col:
            values.pop("category")
        changes = []
        for name, value in values.items():
            if name in ("title", "date"):
                continue
            if getattr(event, name) != value:
                changes.append(f"{name.replace('_', ' ').replace('is ', '').capitalize()}: {value if not isinstance(value, list) else value[0]['url']}")
        row.action = "update" if changes else "unchanged"
        row.notes = changes + row.notes
    return Plan(rows=planned, columns=columns, date_orders=orders)


def apply(session: Session, cohort: m.Cohort, p: Plan, today: dt.date) -> list[str]:
    for row in p.rows:
        if row.action == "add":
            values = {"is_required": True, **row.values}
            session.add(m.Event(id=new_id("ev"), cohort_id=cohort.id,
                                checkin_token=f"chk-{secrets.token_urlsafe(9)}", **values))
        elif row.action == "update":
            event = row.data["event"]
            for name, value in row.values.items():
                setattr(event, name, value)
    session.flush()
    return list(p.columns)
