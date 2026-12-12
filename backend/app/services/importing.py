"""Bringing in the lists programs already keep: participants, teams, events or partners.

Each kind has its own importer (import_people, import_teams, import_events, import_partners)
that guesses where columns go, plans what will happen row by row, and saves
it. preview() and run() share the plan, so what the preview shows is what
happens. Things already here are updated rather than added twice, so the same
sheet can be imported again, or kept in sync (see ImportSource).
"""

import datetime as dt

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from .. import schemas as s
from . import import_events, import_partners, import_people, import_teams
from .actions import bad_request, new_id
from .import_values import Plan, fields_of, setup_of
from .spreadsheets import Sheet

IMPORTERS = {"participants": import_people, "teams": import_teams, "events": import_events,
             "partners": import_partners}


def guesses(session: Session, cohort: m.Cohort, sheet: Sheet) -> tuple[dict[str, list[str]], str]:
    """Where columns go for each kind of list, and which kind this most likely is."""
    setup = setup_of(session, cohort)
    found = {kind: importer.guess(session, cohort, sheet) for kind, importer in IMPORTERS.items()}
    if not setup.features.teams:
        found.pop("teams")
    if not setup.features.partners:
        found.pop("partners")
    people, events = set(found["participants"]), set(found["events"])
    teams = set(found.get("teams", []))
    if {"title", "date"} <= events and "email" not in people:
        kind = "events"
    elif "partners" in found and import_partners.looks_like_partners(
        session, cohort, sheet, found["partners"], team_list={"team_name", "member"} <= teams
    ):
        kind = "partners"
    elif "email" in people or {"name", "first_name", "last_name"} & people:
        kind = "participants"
    elif "team_name" in teams:
        kind = "teams"
    else:
        kind = "participants"
    return found, kind


def _plan(session: Session, cohort: m.Cohort, body: s.ImportRequest) -> Plan:
    if len(body.columns) != len(body.headers):
        raise bad_request("Choose where each column goes.")
    if body.kind == "teams" and not setup_of(session, cohort).features.teams:
        raise bad_request("Teams are turned off for this workspace.")
    if body.kind == "partners" and not setup_of(session, cohort).features.partners:
        raise bad_request("Partners are turned off for this workspace.")
    return IMPORTERS[body.kind].plan(session, cohort, body)


def _counts(p: Plan) -> dict[str, int]:
    return {a: sum(r.action == a for r in p.rows) for a in ("add", "update", "unchanged", "skip")}


def preview(session: Session, cohort: m.Cohort, body: s.ImportRequest) -> s.ImportPreview:
    p = _plan(session, cohort, body)
    counts = _counts(p)
    return s.ImportPreview(
        rows=[
            s.ImportPreviewRow(line=r.line, title=r.title, detail=r.detail, team=r.team, values=r.shown,
                               action=r.action, problem=r.problem, notes=r.notes)
            for r in p.rows
        ],
        added=counts["add"], updated=counts["update"], unchanged=counts["unchanged"], skipped=counts["skip"],
        new_fields=[
            s.NewImportField(label=f.label, type=f.type, options=(f.options or []) + p.new_options.get(f.id, []) or None)
            for f in p.new_fields.values()
        ],
        added_options=import_people.added_options(session, cohort, p) if body.kind == "participants" else [],
        date_orders=p.date_orders,
    )


def run(session: Session, cohort: m.Cohort, body: s.ImportRequest, today: dt.date) -> tuple[dict[str, int], list[str], dict]:
    """Imports what the preview marks to add or update. Returns the counts, the
    columns (with new fields replaced by the fields made for them) and the
    date orders used, for remembering a synced sheet."""
    p = _plan(session, cohort, body)
    columns = IMPORTERS[body.kind].apply(session, cohort, p, today)
    return _counts(p), columns, p.date_orders


# ---- Keeping a Google Sheet in sync ----


def source_schema(source: m.ImportSource) -> s.ImportSource:
    return s.ImportSource(id=source.id, kind=source.kind, name=source.name, url=source.url,
                          last_synced_at=source.last_synced_at, last_result=source.last_result)


def summary(counts: dict[str, int]) -> str:
    parts = [f"{counts['add']} added", f"{counts['update']} updated"]
    if counts["skip"]:
        parts.append(f"{counts['skip']} skipped")
    return ", ".join(parts)


def save_source(session: Session, cohort: m.Cohort, user: m.User, body: s.ImportRequest, columns: list[str],
                date_orders: dict, counts: dict[str, int]) -> m.ImportSource:
    """Remembers a sheet, what it lists and where its columns go (by header),
    for syncing later. Skipped columns are remembered too, so only columns
    added later count as new."""
    source = session.scalars(
        select(m.ImportSource).where(
            m.ImportSource.program_id == cohort.program_id, m.ImportSource.url == body.sync_url,
            m.ImportSource.kind == body.kind,
        )
    ).first()
    if source is None:
        source = m.ImportSource(id=new_id("src"), program_id=cohort.program_id, url=body.sync_url,
                                kind=body.kind, created_by=user.id)
        session.add(source)
    source.name = (body.sync_name or "Google Sheet")[:120]
    source.columns = dict(zip(body.headers, columns))
    source.date_orders = date_orders or None
    read = body.read.model_dump() if body.read else None
    source.read_options = read if read and read != {"header": "auto", "fill": True} else None
    source.last_synced_at = dt.datetime.now(dt.timezone.utc)
    source.last_result = summary(counts)
    return source


def own_source(session: Session, cohort: m.Cohort, source_id: str) -> m.ImportSource:
    source = session.get(m.ImportSource, source_id)
    if source is None or source.program_id != cohort.program_id:
        raise bad_request("That synced sheet isn't in this program.")
    return source


def sync_request(session: Session, cohort: m.Cohort, source: m.ImportSource, sheet: Sheet) -> tuple[s.ImportRequest, list[str]]:
    """The import for a sheet's latest rows, with its columns sent where they
    went last time. Columns added to the sheet since are listed, not imported."""
    fields = {f.id for f in fields_of(session, cohort)}
    columns = []
    for header in sheet.headers:
        target = source.columns.get(header, "skip")
        if target.startswith("field:") and target[6:] not in fields:
            target = "skip"
        columns.append(target)
    unseen = [h for h in sheet.headers if h not in source.columns]
    request = s.ImportRequest(kind=source.kind, headers=sheet.headers, rows=sheet.rows, columns=columns,
                              update=True, date_orders=source.date_orders or {})
    return request, unseen

