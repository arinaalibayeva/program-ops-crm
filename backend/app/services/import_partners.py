"""Importing partners: the organizations a program works with, their contacts,
stage and staff member, and which teams work with them.

A partner list is usually kept a row per contact ("Bayview Pantry | Ana Ruiz |
ana@…"), so rows for the same organization are put together, each adding its
contact. A row per organization works too. Partners already in the program
are updated: what the sheet says replaces what's saved, contacts are added
when they're new, and nothing is deleted. A team column links that team's
project to the partner.
"""

import datetime as dt
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from .. import schemas as s
from .actions import EMAIL, bad_request, new_id, organization_of
from .import_values import Plan, Row, _plain, key, setup_of, skip, split_list, width
from .spreadsheets import Sheet

TARGETS = {"partner_name", "website", "description", "stage", "owner", "contact_name", "contact_title",
           "contact_email", "contact_phone", "team", "skip"}
# Saved once per partner; the rest can differ from row to row.
SINGLE = ("partner_name", "website", "description", "stage", "owner", "contact_name", "contact_title",
          "contact_email", "contact_phone")

WORDS = {
    "partner_name": ["partner", "partner name", "organization", "organisation", "organization name",
                     "organisation name", "company", "company name", "client", "client name", "sponsor",
                     "host organization", "host", "nonprofit", "account", "account name"],
    "website": ["website", "web", "site", "url", "homepage", "web site", "link"],
    "description": ["description", "about", "what they do", "mission", "summary", "notes", "details"],
    "stage": ["stage", "status", "relationship", "relationship stage", "pipeline", "phase"],
    "owner": ["staff", "owner", "account owner", "relationship owner", "point person", "manager", "lead",
              "assigned to", "staff member", "liaison", "coordinator"],
    "contact_name": ["contact", "contact name", "contact person", "primary contact", "main contact",
                     "person", "name", "full name", "representative", "rep"],
    "contact_title": ["title", "role", "job title", "position", "contact title", "contact role"],
    "contact_email": ["email", "contact email", "e-mail", "email address", "contact e-mail"],
    "contact_phone": ["phone", "contact phone", "phone number", "telephone", "mobile", "cell"],
    "team": ["team", "teams", "team name", "group", "squad", "project team"],
}

STAGE_WORDS = {
    "prospect": ["prospect", "lead", "potential", "interested", "pitched", "contacted", "outreach", "new"],
    "confirmed": ["confirmed", "signed", "committed", "agreed", "onboarding", "accepted", "yes"],
    "active": ["active", "ongoing", "current", "in progress", "working", "live"],
    "wrapping_up": ["wrapping up", "wrapping", "ending", "closing", "wrap up", "done", "completed", "finished",
                    "closed", "past"],
}
STAGE_NAMES = {"prospect": "Prospect", "confirmed": "Confirmed", "active": "Active", "wrapping_up": "Wrapping up"}

# Only these say a list is about partners rather than people (who may list
# their company) or teams (which may list their partner).
PARTNER_ONLY = {"website", "stage"}


def _words(session: Session, cohort: m.Cohort) -> dict[str, list[str]]:
    setup = setup_of(session, cohort)
    words = {k: list(v) for k, v in WORDS.items()}
    for target, term in (("partner_name", setup.terms.partner), ("owner", setup.terms.staff),
                         ("team", setup.terms.team)):
        for word in (term.one, term.many):
            words[target] += [_plain(word), _plain(word) + " name"]
    return words


def guess(session: Session, cohort: m.Cohort, sheet: Sheet) -> list[str]:
    words = _words(session, cohort)
    columns = ["skip"] * len(sheet.headers)
    taken: set[str] = set()
    # The more particular words first, so "Contact name" isn't taken for the partner's name.
    for target in ("contact_name", "contact_email", "contact_title", "contact_phone", "partner_name", "website",
                   "description", "stage", "owner", "team"):
        for i, header in enumerate(sheet.headers):
            if columns[i] == "skip" and target not in taken and _plain(header) in words[target]:
                columns[i] = target
                taken.add(target)
    return columns


def looks_like_partners(session: Session, cohort: m.Cohort, sheet: Sheet, columns: list[str],
                        team_list: bool = False) -> bool:
    """A website or stage column settles it. A heading saying "partner" or a
    contact column does too, unless the sheet is clearly teams with members."""
    if "partner_name" not in columns:
        return False
    if PARTNER_ONLY & set(columns):
        return True
    if team_list:
        return False
    named = _plain(sheet.headers[columns.index("partner_name")])
    partner_words = {_plain(w) for w in ("partner", "partner name", "partners")}
    term = setup_of(session, cohort).terms.partner
    partner_words |= {_plain(term.one), _plain(term.many), _plain(term.one) + " name"}
    has_contacts = any(_plain(h).startswith("contact") for h in sheet.headers)
    return named in partner_words or has_contacts


def stage_of(text: str) -> str | None:
    t = key(text).replace("_", " ")
    for stage, words in STAGE_WORDS.items():
        if t in words or t == stage.replace("_", " "):
            return stage
    for stage, words in STAGE_WORDS.items():
        if any(w in t for w in words if len(w) > 3):
            return stage
    return None


def _website(text: str) -> str | None:
    url = text.strip()
    if not url or " " in url or "." not in url:
        return None
    return url if re.match(r"^https?://", url, re.I) else f"https://{url}"


def plan(session: Session, cohort: m.Cohort, body: s.ImportRequest) -> Plan:
    headers = body.headers
    columns = [c if c in TARGETS else "skip" for c in body.columns]
    for target in SINGLE:
        if columns.count(target) > 1:
            raise bad_request(f"Only one column can be the {target.replace('_', ' ')}.")
    setup = setup_of(session, cohort)
    one = setup.terms.partner.one
    if "partner_name" not in columns:
        raise bad_request(f"Choose the column with each {one.lower()}'s name.")
    rows = width(body.rows, len(headers))
    col = {t: columns.index(t) for t in SINGLE if t in columns}
    team_cols = [i for i, c in enumerate(columns) if c == "team"]

    organization_id = organization_of(session, cohort)
    staff = session.scalars(
        select(m.User).where(m.User.organization_id == organization_id, m.User.role != "participant")
    ).all()
    partners = {
        key(p.name): p for p in session.scalars(select(m.Partner).where(m.Partner.program_id == cohort.program_id))
    }
    teams = {key(t.name): t for t in session.scalars(select(m.Team).where(m.Team.cohort_id == cohort.id))}
    projects = {p.id: p for p in session.scalars(select(m.Project).where(m.Project.cohort_id == cohort.id))}

    def find_staff(text: str) -> m.User | None:
        return next((u for u in staff if u.email.lower() == text.lower() or key(u.name) == key(text)), None)

    # Rows for the same organization are put together, each adding its contact.
    groups: dict[str, Row] = {}
    planned: list[Row] = []
    for n, raw in enumerate(rows):
        line = n + 2
        get = lambda t: raw[col[t]].strip() if t in col else ""  # noqa: E731
        name = get("partner_name")
        if not name:
            row = Row(line=line, title="")
            skip(row, "Empty row" if not any(c.strip() for c in raw) else f"No {one.lower()} name")
            planned.append(row)
            continue
        row = groups.get(key(name))
        if row is None:
            row = Row(line=line, title=name[:200],
                      data={"website": "", "description": "", "stage": "", "owner": "", "contacts": [], "teams": []})
            groups[key(name)] = row
            planned.append(row)
        d = row.data
        for target in ("website", "description", "stage", "owner"):
            if get(target) and not d[target]:
                d[target] = get(target)
        email = get("contact_email")
        if email and not EMAIL.match(email):
            row.notes.append(f"“{email}” isn't an email address; left out")
            email = ""
        contact_name = get("contact_name") or (email.split("@")[0].replace(".", " ").title() if email else "")
        if contact_name:
            same = next((c for c in d["contacts"] if (email and c["email"].lower() == email.lower())
                         or key(c["name"]) == key(contact_name)), None)
            if same is None:
                d["contacts"].append({"name": contact_name[:200], "title": get("contact_title")[:200],
                                      "email": email, "phone": get("contact_phone")[:60]})
        for i in team_cols:
            for team in split_list(raw[i]):
                if key(team) not in {key(x) for x in d["teams"]}:
                    d["teams"].append(team)

    # Then each partner is compared with what's saved.
    claimed: dict[str, str] = {}
    for row in planned:
        if row.action == "skip":
            continue
        d = row.data
        partner = partners.get(key(row.title))
        values: dict[str, object] = {}
        changes: list[str] = []
        if d["website"]:
            website = _website(d["website"])
            if website is None:
                row.notes.append(f"“{d['website']}” isn't a website; left out")
            else:
                values["website"] = website
        if d["description"]:
            values["description"] = d["description"][:5000]
        if d["stage"]:
            stage = stage_of(d["stage"])
            if stage is None:
                row.notes.append(f"“{d['stage']}” isn't a stage; left as it is")
            else:
                values["stage"] = stage
        owner = find_staff(d["owner"]) if d["owner"] else None
        if d["owner"] and owner is None:
            row.notes.append(f"No staff member “{d['owner']}”; add them in Team access first")
        elif owner:
            values["owner_id"] = owner.id
        for name, value in values.items():
            if partner is None or (getattr(partner, name) or ("active" if name == "stage" else None)) != value:
                label = {"website": "Website", "description": "About", "stage": "Stage",
                         "owner_id": setup.terms.staff.one}[name]
                shown = STAGE_NAMES.get(str(value), value) if name == "stage" else (
                    owner.name if name == "owner_id" else value)
                if name == "description":
                    shown = str(value)[:60] + ("…" if len(str(value)) > 60 else "")
                changes.append(f"{label}: {shown}")

        saved_contacts = [] if partner is None else session.scalars(
            select(m.PartnerContact).where(m.PartnerContact.partner_id == partner.id)
        ).all()
        new_contacts = [
            c for c in d["contacts"]
            if not any((c["email"] and x.email and x.email.lower() == c["email"].lower()) or key(x.name) == key(c["name"])
                       for x in saved_contacts)
        ]
        if new_contacts:
            changes.append(f"New contact{'' if len(new_contacts) == 1 else 's'}: {', '.join(c['name'] for c in new_contacts)}")

        linking = []
        for team_name in d["teams"]:
            team = teams.get(key(team_name))
            if team is None:
                row.notes.append(f"No {setup.terms.team.one.lower()} “{team_name}” here; left out")
                continue
            if team.id in claimed and claimed[team.id] != row.title:
                row.notes.append(f"{team.name} is also listed for {claimed[team.id]}; kept there")
                continue
            claimed[team.id] = row.title
            project = projects.get(team.project_id) if team.project_id else None
            if project is None or partner is None or project.partner_id != partner.id:
                linking.append(team)
        if linking:
            changes.append(f"{setup.terms.team.many}: {', '.join(t.name for t in linking)}")

        row.values = values
        row.shown = {k: v for k, v in {
            "stage": STAGE_NAMES.get(str(values.get("stage", "")), ""),
            "owner": owner.name if owner else "",
        }.items() if v}
        contacts = len(d["contacts"])
        row.detail = (f"{contacts} contact{'' if contacts == 1 else 's'}" if contacts else None)
        d.update(partner=partner, new_contacts=new_contacts, linking=linking)
        if partner is None:
            row.action = "add"
            row.notes = changes + row.notes
        elif not body.update:
            skip(row, f"Already a {one.lower()} here")
        else:
            row.action = "update" if changes else "unchanged"
            row.notes = changes + row.notes
    return Plan(rows=planned, columns=columns, date_orders={})


def apply(session: Session, cohort: m.Cohort, p: Plan, today: dt.date) -> list[str]:
    from .flow import log

    for row in p.rows:
        if row.action not in ("add", "update"):
            continue
        d = row.data
        partner = d["partner"]
        if partner is None:
            partner = m.Partner(id=new_id("partner"), program_id=cohort.program_id, name=row.title)
            session.add(partner)
            session.flush()
        before = partner.stage or "active"
        for name, value in row.values.items():
            setattr(partner, name, value)
        if d["partner"] is not None and "stage" in row.values and row.values["stage"] != before:
            log(session, cohort, "partner", partner.id, "stage", f"Moved to {STAGE_NAMES[row.values['stage']]}", today)
        for c in d["new_contacts"]:
            session.add(m.PartnerContact(id=new_id("contact"), partner_id=partner.id, name=c["name"],
                                         title=c["title"] or None, email=c["email"] or None, phone=c["phone"] or None))
        for team in d["linking"]:
            project = session.get(m.Project, team.project_id) if team.project_id else None
            if project is None:
                # A team without a project gets one named after it, as importing teams does.
                project = m.Project(id=new_id("proj"), cohort_id=cohort.id, title=team.name[:200])
                session.add(project)
                session.flush()
                team.project_id = project.id
            project.partner_id = partner.id
    session.flush()
    return list(p.columns)
