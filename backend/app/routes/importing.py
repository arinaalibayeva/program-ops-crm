"""Bringing in lists from files, pasted tables and Google Sheets, and syncing them."""

import datetime as dt

from typing import Literal

from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from .. import schemas as s
from ..auth import require_admin
from ..clock import cohort_today
from ..db import get_session
from ..deps import api, cohort_dep, saved
from ..services import actions
from ..services import importing
from ..services import spreadsheets

admin = APIRouter(dependencies=[Depends(require_admin)])


# ---- Importing participants from files and sheets ----


def _sheets(session: Session, cohort: m.Cohort, sheets: list[spreadsheets.Sheet]) -> s.ImportRead:
    read = []
    for t in sheets:
        found, kind = importing.guesses(session, cohort, t)
        read.append(s.ImportSheet(name=t.name, headers=t.headers, rows=t.rows, guesses=found, kind=kind,
                                  has_header=t.has_header, filled=t.filled))
    return s.ImportRead(sheets=read)


@admin.post("/api/import/read", response_model=s.ImportRead, **api)
def read_import_file(
    name: str = Query(max_length=300),
    header: Literal["auto", "yes", "no"] = "auto",
    fill: bool = True,
    data: bytes = Body(b"", media_type="application/octet-stream"),
    session: Session = Depends(get_session),
    cohort: m.Cohort = Depends(cohort_dep),
):
    """Any table file (CSV, Excel, JSON, pasted text) as rows, with a guess at
    where each column goes. Nothing is saved. header and fill change how it's
    read when the automatic way got it wrong (spreadsheets.ReadOptions)."""
    options = spreadsheets.ReadOptions(header=header, fill=fill)
    return _sheets(session, cohort, spreadsheets.read_file(name, data, options))


@admin.post("/api/import/sheet", response_model=s.ImportRead, **api)
def read_google_sheet(body: s.SheetLink, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    options = spreadsheets.ReadOptions(header=body.read.header, fill=body.read.fill)
    return _sheets(session, cohort, [spreadsheets.read_google_sheet(body.url, options)])


@admin.post("/api/import/preview", response_model=s.ImportPreview, **api)
def preview_import(body: s.ImportRequest, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    """What importing would do, row by row. Nothing is saved."""
    return importing.preview(session, cohort, body)


@admin.post("/api/import/run", response_model=s.ImportResult, **api)
def run_import(
    body: s.ImportRequest,
    session: Session = Depends(get_session),
    cohort: m.Cohort = Depends(cohort_dep),
    user: m.User = Depends(require_admin),
):
    if body.sync_url:
        spreadsheets.google_csv_url(body.sync_url)  # Only Google Sheets can be synced.
    counts, columns, date_orders = importing.run(session, cohort, body, cohort_today(session, cohort))
    source = None
    if body.sync_url:
        source = importing.save_source(session, cohort, user, body, columns, date_orders, counts)
    data = saved(session, cohort, whole=True)
    return s.ImportResult(
        added=counts["add"], updated=counts["update"], unchanged=counts["unchanged"], skipped=counts["skip"],
        source=importing.source_schema(source) if source else None, data=data,
    )


@admin.get("/api/import/sources", response_model=list[s.ImportSource], **api)
def list_import_sources(session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    sources = session.scalars(
        select(m.ImportSource).where(m.ImportSource.program_id == cohort.program_id).order_by(m.ImportSource.created_at)
    )
    return [importing.source_schema(x) for x in sources]


@admin.post("/api/import/sources/{source_id}/sync", response_model=s.ImportResult, **api)
def sync_import_source(source_id: str, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    """Imports the sheet again: new people are added and changed details updated."""
    source = importing.own_source(session, cohort, source_id)
    sheet = spreadsheets.read_google_sheet(source.url, spreadsheets.ReadOptions.of(source.read_options))
    request, unseen = importing.sync_request(session, cohort, source, sheet)
    counts, _, _ = importing.run(session, cohort, request, cohort_today(session, cohort))
    source.last_synced_at = dt.datetime.now(dt.timezone.utc)
    source.last_result = importing.summary(counts)
    data = saved(session, cohort, whole=True)
    return s.ImportResult(
        added=counts["add"], updated=counts["update"], unchanged=counts["unchanged"], skipped=counts["skip"],
        new_columns=unseen, source=importing.source_schema(source), data=data,
    )


@admin.delete("/api/import/sources/{source_id}", status_code=204)
def stop_syncing(source_id: str, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    """Forgets the sheet. Everyone already imported stays."""
    session.info.pop("before", None)
    session.delete(importing.own_source(session, cohort, source_id))
    session.commit()


@admin.post("/api/participants", response_model=s.AddParticipantsResult, **api)
def add_participants(
    body: s.AddParticipants, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)
):
    added = actions.add_participants(session, cohort, body.rows, cohort_today(session, cohort))
    return s.AddParticipantsResult(added=added, data=saved(session, cohort, whole=True))
