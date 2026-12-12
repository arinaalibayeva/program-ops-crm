"""Importing teams: their staff member, project, partner and members.

Works with a row per team ("Harbor | Sam | Ada L; Grace H") and with a row
per person with their team ("Harbor | Ada L"): rows for the same team are
put together. Teams already in the cohort are updated. Members are matched to
participants by email or name; anyone not found is added as a participant, so
a list of who's in which team is enough to start.
"""

import datetime as dt
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from .. import schemas as s
from .actions import EMAIL, bad_request, new_id, organization_of
from .import_people import join_team
from .import_values import PROJECT_WORDS, Plan, Row, _plain, key, setup_of, skip, split_list, width
from .spreadsheets import Sheet

TARGETS = {"team_name", "member", "owner", "project", "partner", "skip"}

WORDS = {
    "team_name": ["team", "team name", "group", "group name", "squad", "pod"],
    "member": ["members", "member", "team members", "students", "participants", "fellows", "member names",
               "name", "full name", "student", "student name", "participant", "participant name", "fellow",
               "fellow name", "email", "student email", "member email", "emails"],
    "owner": ["staff", "owner", "mentor", "intern", "ta", "coach", "coordinator", "advisor", "adviser",
              "supervisor", "manager", "facilitator", "lead", "team lead", "staff member", "assigned to"],
    "project": PROJECT_WORDS,
    "partner": ["partner", "partner name", "client", "sponsor", "host organization", "organization", "company"],
}


def _words(session: Session, cohort: m.Cohort) -> dict[str, list[str]]:
    setup = setup_of(session, cohort)
    words = {k: list(v) for k, v in WORDS.items()}
    for target, term in (("team_name", setup.terms.team), ("owner", setup.terms.staff),
                         ("partner", setup.terms.partner), ("member", setup.terms.participant)):
        for word in (term.one, term.many):
            words[target] += [_plain(word), _plain(word) + " name"]
    return words


def guess(session: Session, cohort: m.Cohort, sheet: Sheet) -> list[str]:
    words = _words(session, cohort)
    columns = ["skip"] * len(sheet.headers)
    taken: set[str] = set()
    for i, header in enumerate(sheet.headers):
        h = _plain(header)
        for target, ws in words.items():
            if target not in taken and h in ws:
                columns[i] = target
                taken.add(target)
                break
    # Numbered member columns, like "Member 1", "Member 2", "Student 3", are all members.
    for i, header in enumerate(sheet.headers):
        h = re.sub(r"\s*#?\s*\d+$", "", _plain(header))
        if columns[i] == "skip" and h != _plain(header) and h in words["member"]:
            columns[i] = "member"
    # Without a team column, the project names the team.
    if "team_name" not in taken and "project" in taken:
        columns = ["team_name" if c == "project" else c for c in columns]
    return columns


def plan(session: Session, cohort: m.Cohort, body: s.ImportRequest) -> Plan:
    headers = body.headers
    columns = [c if c in TARGETS else "skip" for c in body.columns]
    for target in ("team_name", "owner", "project", "partner"):
        if columns.count(target) > 1:
            raise bad_request(f"Only one column can be the {target.replace('_', ' ')}.")
    if "team_name" not in columns:
        raise bad_request("Choose the column with each team's name.")
    setup = setup_of(session, cohort)
    team_word = setup.terms.team.one
    rows = width(body.rows, len(headers))
    col = {t: columns.index(t) for t in ("team_name", "owner", "project", "partner") if t in columns}
    member_cols = [i for i, c in enumerate(columns) if c == "member"]

    organization_id = organization_of(session, cohort)
    teams = {key(t.name): t for t in session.scalars(select(m.Team).where(m.Team.cohort_id == cohort.id))}
    projects = {p.id: p for p in session.scalars(select(m.Project).where(m.Project.cohort_id == cohort.id))}
    staff = session.scalars(
        select(m.User).where(m.User.organization_id == organization_id, m.User.role != "participant")
    ).all()
    partners = {
        key(p.name): p for p in session.scalars(select(m.Partner).where(m.Partner.program_id == cohort.program_id))
    }
    people = {
        e.id: session.get(m.Person, e.person_id)
        for e in session.scalars(select(m.Enrollment).where(m.Enrollment.cohort_id == cohort.id))
    }
    members_now: dict[str, set[str]] = {}
    for ms in session.scalars(
        select(m.TeamMembership).where(
            m.TeamMembership.end_date.is_(None), m.TeamMembership.team_id.in_([t.id for t in teams.values()])
        )
    ):
        members_now.setdefault(ms.team_id, set()).add(ms.enrollment_id)

    def find_enrollment(text: str) -> tuple[str | None, list[str]]:
        found = [eid for eid, p in people.items()
                 if (p.email and p.email.lower() == text.lower()) or key(p.name) == key(text)]
        return (found[0] if len(found) == 1 else None), found

    def find_staff(text: str) -> m.User | None:
        return next((u for u in staff if u.email.lower() == text.lower() or key(u.name) == key(text)), None)

    # Rows for the same team are put together.
    groups: dict[str, Row] = {}
    planned: list[Row] = []
    for n, raw in enumerate(rows):
        line = n + 2
        get = lambda t: raw[col[t]].strip() if t in col else ""  # noqa: E731
        name = get("team_name")
        if not name:
            row = Row(line=line, title="")
            skip(row, "Empty row" if not any(c.strip() for c in raw) else f"No {team_word.lower()} name")
            planned.append(row)
            continue
        row = groups.get(key(name))
        if row is None:
            row = Row(line=line, title=name, data={"members": [], "owner": "", "project": "", "partner": ""})
            groups[key(name)] = row
            planned.append(row)
        for target in ("owner", "project", "partner"):
            if get(target) and not row.data[target]:
                row.data[target] = get(target)
        for i in member_cols:
            for member in split_list(raw[i]):
                if key(member) not in {key(x) for x in row.data["members"]}:
                    row.data["members"].append(member)

    # Then each team is compared with what's saved.
    placed: dict[str, str] = {}
    for row in planned:
        if row.action == "skip":
            continue
        d = row.data
        team = teams.get(key(row.title))
        changes: list[str] = []
        owner = find_staff(d["owner"]) if d["owner"] else None
        if d["owner"] and owner is None:
            row.notes.append(f"No staff member “{d['owner']}”; add them in Team access first")
        elif owner and (team is None or team.owner_id != owner.id):
            changes.append(f"{setup.terms.staff.one}: {owner.name}")
        project = projects.get(team.project_id) if team and team.project_id else None
        project_title = d["project"] or (row.title if d["partner"] and not project else "")
        if project_title and (project is None or key(project.title) != key(project_title)):
            changes.append(f"Project: {project_title}")
        if d["partner"]:
            partner = partners.get(key(d["partner"]))
            if partner is None:
                changes.append(f"New {setup.terms.partner.one.lower()} “{d['partner']}”")
            elif project is None or project.partner_id != partner.id:
                changes.append(f"{setup.terms.partner.one}: {partner.name}")
        joining, new_people = [], []
        for member in d["members"]:
            enrollment_id, found = find_enrollment(member)
            if len(found) > 1:
                row.notes.append(f"{len(found)} people are called {member}; add them by email")
                continue
            if enrollment_id is None:
                if "@" in member and not EMAIL.match(member):
                    row.notes.append(f"“{member}” isn't an email address")
                    continue
                new_people.append(member)
                continue
            if enrollment_id in placed and placed[enrollment_id] != row.title:
                row.notes.append(f"{people[enrollment_id].name} is also listed for {placed[enrollment_id]}; kept there")
                continue
            placed[enrollment_id] = row.title
            if team is None or enrollment_id not in members_now.get(team.id, set()):
                joining.append(enrollment_id)
        if joining:
            changes.append(f"Joining: {', '.join(people[e].name for e in joining)}")
        if new_people:
            changes.append(f"New {setup.terms.participant.many.lower()}: {', '.join(new_people)}")
        row.detail = f"{len(d['members'])} member{'' if len(d['members']) == 1 else 's'}" if d["members"] else None
        d.update(team=team, owner_user=owner, project_title=project_title, joining=joining, new_people=new_people)
        if team is None:
            row.action = "add"
            row.notes = changes + row.notes
        elif not body.update:
            skip(row, f"Already a {team_word.lower()} here")
        else:
            row.action = "update" if changes else "unchanged"
            row.notes = changes + row.notes
    return Plan(rows=planned, columns=columns, date_orders={})


def apply(session: Session, cohort: m.Cohort, p: Plan, today: dt.date) -> list[str]:
    organization_id = organization_of(session, cohort)
    partners = {
        key(x.name): x for x in session.scalars(select(m.Partner).where(m.Partner.program_id == cohort.program_id))
    }
    projects = {
        key(x.title): x for x in session.scalars(select(m.Project).where(m.Project.cohort_id == cohort.id))
    }
    org_people = session.scalars(select(m.Person).where(m.Person.organization_id == organization_id)).all()
    people = {key(x.name): x for x in org_people}
    by_email = {x.email.lower(): x for x in org_people if x.email}
    for row in p.rows:
        if row.action not in ("add", "update"):
            continue
        d = row.data
        team = d["team"]
        if team is None:
            team = m.Team(id=new_id("team"), cohort_id=cohort.id, name=row.title[:120])
            session.add(team)
            session.flush()
        if d["owner_user"]:
            team.owner_id = d["owner_user"].id
        if d["project_title"]:
            project = projects.get(key(d["project_title"]))
            if project is None:
                project = m.Project(id=new_id("proj"), cohort_id=cohort.id, title=d["project_title"][:200])
                session.add(project)
                session.flush()
                projects[key(project.title)] = project
            team.project_id = project.id
            if d["partner"]:
                partner = partners.get(key(d["partner"]))
                if partner is None:
                    partner = m.Partner(id=new_id("partner"), program_id=cohort.program_id, name=d["partner"][:200])
                    session.add(partner)
                    session.flush()
                    partners[key(partner.name)] = partner
                project.partner_id = partner.id
        for enrollment_id in d["joining"]:
            join_team(session, session.get(m.Enrollment, enrollment_id), team, today)
        for member in d["new_people"]:
            email = member if "@" in member else None
            name = member.split("@")[0].replace(".", " ").title() if email else member
            person = by_email.get(email.lower()) if email else people.get(key(name))
            if person is None:
                person = m.Person(id=new_id("person"), organization_id=organization_id, name=name[:200], email=email)
                session.add(person)
                session.flush()
                people[key(name)] = person
                if email:
                    by_email[email.lower()] = person
            enrollment = m.Enrollment(id=new_id("enr"), person_id=person.id, cohort_id=cohort.id, status="active",
                                      joined_at=today, fields={})
            session.add(enrollment)
            session.flush()
            session.add(m.TeamMembership(enrollment_id=enrollment.id, team_id=team.id, start_date=today))
    session.flush()
    return list(p.columns)
