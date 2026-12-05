"""Importing participants: one row per person.

Every column goes somewhere: name (or first and last name), email, team, one
of the program's fields, or a new field typed by what's in it. People are
matched by email, or by name when the list has no emails, and people already
in the cohort are updated rather than added twice.
"""

import datetime as dt
import re
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from .. import schemas as s
from .actions import EMAIL, _close, bad_request, new_id, organization_of
from .import_values import (
    BUILT_IN, FIELD_TYPES, NOISE, PROJECT_WORDS, SYNONYMS, Plan, Row, _plain, _show, date_orders_for, fields_of,
    infer_type, key, read_value, same_name, setup_of, skip, width,
)
from .spreadsheets import Sheet

# "Lovelace, Ada": one comma between two parts without digits or @.
LAST_FIRST = re.compile(r"^([^,\d@]+),\s*([^,\d@]+)$")

TARGETS = set(BUILT_IN)


def guess(session: Session, cohort: m.Cohort, sheet: Sheet) -> list[str]:
    """Where each column most likely goes, so most tables need no changes."""
    setup = setup_of(session, cohort)
    synonyms = {k: list(v) for k, v in SYNONYMS.items()}
    for word in (setup.terms.participant.one, setup.terms.participant.many):
        synonyms["name"] += [_plain(word), _plain(word) + " name"]
    for word in (setup.terms.team.one, setup.terms.team.many):
        synonyms["team"] += [_plain(word), _plain(word) + " name"]
    if not setup.features.teams:
        synonyms.pop("team")
    fields = {_plain(f.label): f.id for f in fields_of(session, cohort)}

    columns = ["skip"] * len(sheet.headers)
    taken: set[str] = set()
    for i, header in enumerate(sheet.headers):
        h = _plain(header)
        if h in fields:
            columns[i] = f"field:{fields[h]}"
            continue
        for target, words in synonyms.items():
            if target not in taken and h in words:
                columns[i] = target
                taken.add(target)
                break
    # A project column is the team when there's no team column.
    if setup.features.teams and "team" not in taken:
        for i, header in enumerate(sheet.headers):
            if columns[i] == "skip" and _plain(header) in PROJECT_WORDS:
                columns[i] = "team"
                taken.add("team")
                break
    # An email column without an obvious header, found by its values.
    if "email" not in taken:
        for i, _h in enumerate(sheet.headers):
            vals = [r[i] for r in sheet.rows if r[i].strip()]
            if columns[i] == "skip" and vals and sum(bool(EMAIL.match(v)) for v in vals) >= 0.8 * len(vals):
                columns[i] = "email"
                taken.add("email")
                break
    # A full name wins over first and last; otherwise first and last make it.
    if "name" in taken:
        columns = ["skip" if c in ("first_name", "last_name") else c for c in columns]
    elif "first_name" not in taken and "last_name" in taken:
        columns = ["name" if c == "last_name" else c for c in columns]
    # Everything else with something in it becomes a field, so nothing is lost.
    for i, header in enumerate(sheet.headers):
        if columns[i] != "skip" or _plain(header) in NOISE:
            continue
        values = [r[i] for r in sheet.rows]
        if any(v.strip() for v in values):
            columns[i] = f"new:{infer_type(values, header)[0]}"
    return columns


def plan(session: Session, cohort: m.Cohort, body: s.ImportRequest) -> Plan:
    headers, columns = body.headers, list(body.columns)
    setup = setup_of(session, cohort)
    by_id = {f.id: f for f in fields_of(session, cohort)}
    for i, target in enumerate(columns):
        ok = target in TARGETS or (target.startswith("field:") and target[6:] in by_id) or (
            target.startswith("new:") and target[4:] in FIELD_TYPES
        )
        if not ok or (target == "team" and not setup.features.teams):
            columns[i] = "skip"
    for target in ("name", "first_name", "last_name", "email", "team"):
        if columns.count(target) > 1:
            raise bad_request(f"Only one column can be the {target.replace('_', ' ')}.")
    if not ({"name", "first_name", "last_name"} & set(columns)):
        raise bad_request("Choose the column with each person's name.")
    fields_chosen = [t for t in columns if t.startswith("field:")]
    if len(set(fields_chosen)) < len(fields_chosen):
        raise bad_request("Two columns go to the same field; choose a different one for one of them.")

    rows = width(body.rows, len(headers))
    default_order = "mdy" if setup.time_format == "12h" else "dmy"
    targets: dict[int, object] = {}
    new_fields: dict[int, SimpleNamespace] = {}
    for i, target in enumerate(columns):
        if target.startswith("field:"):
            targets[i] = by_id[target[6:]]
        elif target.startswith("new:"):
            kind = target[4:]
            # A field made by importing this list before is filled in, not made twice.
            made = next((f for f in by_id.values() if same_name(f.label, headers[i].strip()) and f.type == kind
                         and f"field:{f.id}" not in columns), None)
            if made:
                targets[i] = made
                columns[i] = f"field:{made.id}"
                continue
            _, options = infer_type([r[i] for r in rows], headers[i])
            f = SimpleNamespace(id=f"new:{i}", label=headers[i].strip()[:80] or f"Column {i + 1}", type=kind,
                                options=(options or []) if kind in ("select", "multi_select") else None)
            targets[i] = new_fields[i] = f
    orders = date_orders_for(headers, rows, [i for i, f in targets.items() if f.type == "date"], default_order,
                             body.date_orders)

    organization_id = organization_of(session, cohort)
    org_people = session.scalars(select(m.Person).where(m.Person.organization_id == organization_id)).all()
    by_email = {p.email.lower(): p for p in org_people if p.email}
    by_name: dict[str, list[m.Person]] = {}
    for p in org_people:
        by_name.setdefault(key(p.name), []).append(p)
    enrollments = {
        e.person_id: e for e in session.scalars(select(m.Enrollment).where(m.Enrollment.cohort_id == cohort.id))
    }
    team_names = {t.id: t.name for t in session.scalars(select(m.Team).where(m.Team.cohort_id == cohort.id))}
    current_team = {
        ms.enrollment_id: team_names.get(ms.team_id, "")
        for ms in session.scalars(
            select(m.TeamMembership).where(
                m.TeamMembership.end_date.is_(None), m.TeamMembership.team_id.in_(list(team_names))
            )
        )
    }
    known_teams = {n.lower() for n in team_names.values()}
    required = [f for f in by_id.values() if f.required and f.type != "checkbox"]
    has_email = "email" in columns

    new_options: dict[str, list[str]] = {}
    seen: dict[str, int] = {}
    planned: list[Row] = []
    # Names written "Lovelace, Ada" are turned around, when the whole column is like that.
    names = [r[columns.index("name")].strip() for r in rows if "name" in columns and r[columns.index("name")].strip()]
    last_first = bool(names) and sum(bool(LAST_FIRST.match(v)) for v in names) >= 0.8 * len(names)
    for n, raw in enumerate(rows):
        line = n + 2
        get = lambda t: raw[columns.index(t)].strip() if t in columns else ""  # noqa: E731
        name = get("name") or " ".join(p for p in (get("first_name"), get("last_name")) if p)
        if last_first and (turned := LAST_FIRST.match(name)):
            name = f"{turned.group(2)} {turned.group(1)}"
        email = get("email")
        # Several emails in one cell: the first is theirs, and the rest are noted.
        also = [e for e in re.split(r"[;,\s/]+", email) if e] if email and not EMAIL.match(email) else []
        if len(also) > 1 and all(EMAIL.match(e) for e in also):
            email = also[0]
        else:
            also = []
        row = Row(line=line, title=name, detail=email or None, team=get("team") or None)
        if also:
            row.notes.append(f"Also listed: {', '.join(also[1:])}")
        for i, f in targets.items():
            value, problem = read_value(f, raw[i], orders.get(headers[i], default_order), new_options)
            if problem:
                row.notes.append(f"{problem}; left empty")
            # Unticked boxes, like empty cells, leave what's there alone.
            if value is not None and value != [] and value is not False:
                row.values[f.id] = value
                row.shown[headers[i]] = _show(value)
        planned.append(row)

        if not name:
            skip(row, "Empty row" if not any(c.strip() for c in raw) else "No name")
            continue
        if email and not EMAIL.match(email):
            skip(row, f"“{email}” isn't an email address")
            continue
        dedupe = email.lower() if email else f"name:{key(name)}"
        if dedupe in seen:
            skip(row, f"Same {'email' if email else 'name'} as row {seen[dedupe]}")
            continue
        seen[dedupe] = line

        # The same person: by email, or by name when there's no email to go by.
        person = by_email.get(email.lower()) if email else None
        if person is None and not email:
            same = by_name.get(key(name), [])
            if len(same) > 1:
                skip(row, f"{len(same)} people are called {name}; add an email to tell them apart")
                continue
            person = same[0] if same else None
        enrollment = enrollments.get(person.id) if person else None
        row.data = {"person": person, "enrollment": enrollment, "email": email or None}
        if enrollment is None:
            missing = [f.label for f in required if f.id not in row.values]
            if missing:
                skip(row, f"Needs {', '.join(missing)}")
                continue
            if person is not None:
                row.notes.append("Returning: was in an earlier cohort")
            elif has_email and not email:
                row.notes.append("No email, so they can't check in by email yet")
            if row.team and row.team.lower() not in known_teams:
                row.notes.append(f"New {setup.terms.team.one.lower()} “{row.team}”")
            continue

        if not body.update:
            skip(row, "Already in this cohort")
            continue
        changes = []
        if person.name != name:
            changes.append(f"Name: {person.name} → {name}")
        if email and person.email != email:
            changes.append(f"Email: {person.email or 'none'} → {email}")
        old = enrollment.fields or {}
        for f in targets.values():
            if f.id in row.values and old.get(f.id) != row.values[f.id]:
                before = _show(old.get(f.id))
                after = _show(row.values[f.id])
                changes.append(f"{f.label}: {before} → {after}" if before else f"{f.label}: {after}")
        was = current_team.get(enrollment.id, "")
        if row.team and row.team.lower() != was.lower() and enrollment.status == "active":
            changes.append(f"{setup.terms.team.one}: {was or 'none'} → {row.team}")
        row.action = "update" if changes else "unchanged"
        row.notes = changes + row.notes
    return Plan(rows=planned, columns=columns, date_orders=orders, new_fields=new_fields, new_options=new_options)


def apply(session: Session, cohort: m.Cohort, p: Plan, today: dt.date) -> list[str]:
    """Saves the plan; returns its columns with new fields replaced by the ones made."""
    columns = list(p.columns)
    made: dict[str, str] = {}
    position = len(fields_of(session, cohort))
    for i, f in p.new_fields.items():
        options = (f.options or []) + p.new_options.get(f.id, [])
        record = m.FieldDefinition(
            id=new_id("field"), program_id=cohort.program_id, label=f.label, type=f.type,
            options=options or None, show_in_list=position < 3, position=position,
        )
        position += 1
        session.add(record)
        made[f.id] = record.id
        columns[i] = f"field:{record.id}"
    for field_id, options in p.new_options.items():
        if not field_id.startswith("new:") and options:
            existing = session.get(m.FieldDefinition, field_id)
            existing.options = list(existing.options or []) + options
    session.flush()

    organization_id = organization_of(session, cohort)
    teams = {t.name.lower(): t for t in session.scalars(select(m.Team).where(m.Team.cohort_id == cohort.id))}

    def team_for(name: str) -> m.Team:
        team = teams.get(name.lower())
        if team is None:
            team = m.Team(id=new_id("team"), cohort_id=cohort.id, name=name[:120])
            session.add(team)
            session.flush()
            teams[name.lower()] = team
        return team

    for row in p.rows:
        if row.action not in ("add", "update"):
            continue
        values = {made.get(k, k): v for k, v in row.values.items()}
        person, enrollment, email = row.data["person"], row.data["enrollment"], row.data["email"]
        if row.action == "add":
            if person is None:
                person = m.Person(id=new_id("person"), organization_id=organization_id, name=row.title, email=email)
                session.add(person)
                session.flush()
            enrollment = m.Enrollment(id=new_id("enr"), person_id=person.id, cohort_id=cohort.id, status="active",
                                      joined_at=today, fields=values)
            session.add(enrollment)
            session.flush()
            if row.team:
                session.add(m.TeamMembership(enrollment_id=enrollment.id, team_id=team_for(row.team).id, start_date=today))
            continue
        person.name = row.title
        if email:
            person.email = email
        # Empty cells never erase what's there; only filled-in ones change it.
        enrollment.fields = {**(enrollment.fields or {}), **values}
        if row.team and enrollment.status == "active":
            join_team(session, enrollment, team_for(row.team), today)
    session.flush()
    return columns


def join_team(session: Session, enrollment: m.Enrollment, team: m.Team, today: dt.date) -> bool:
    """Moves someone into a team, ending their current one today. False if already in it."""
    current = session.scalars(
        select(m.TeamMembership).where(
            m.TeamMembership.enrollment_id == enrollment.id, m.TeamMembership.end_date.is_(None)
        )
    ).all()
    if any(ms.team_id == team.id for ms in current):
        return False
    for ms in current:
        _close(session, ms, today)
    session.add(m.TeamMembership(enrollment_id=enrollment.id, team_id=team.id, start_date=today))
    return True


def added_options(session: Session, cohort: m.Cohort, p: Plan) -> list[s.AddedOptions]:
    by_id = {f.id: f for f in fields_of(session, cohort)}
    return [
        s.AddedOptions(label=by_id[fid].label, options=opts)
        for fid, opts in p.new_options.items()
        if opts and not fid.startswith("new:") and fid in by_id
    ]

