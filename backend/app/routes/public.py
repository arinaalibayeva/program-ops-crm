"""What works without signing in: the health check, check-in and forms."""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from .. import schemas as s
from ..auth import require_admin
from ..clock import cohort_today
from ..db import get_session
from ..deps import api, bump, log
from ..services import actions, calendar_feed
from ..services import records
from ..snapshot import event_schema, program_cohort

public = APIRouter()
# Everything else needs a signed-in admin.
admin = APIRouter(dependencies=[Depends(require_admin)])


@public.get("/api/health")
def health(session: Session = Depends(get_session)):
    """Up only if the database answers too."""
    try:
        session.execute(select(1))
    except Exception:
        log.exception("health check: database unreachable")
        return JSONResponse({"ok": False, "database": "unreachable"}, status_code=503)
    return {"ok": True}


# ---- Public check-in (no login, reveals nothing about participants) ----


@public.get("/api/checkin/{token}", response_model=s.CheckinInfo, **api)
def checkin_info(token: str, session: Session = Depends(get_session)):
    event = actions.checkin_event(session, token)
    cohort = session.get(m.Cohort, event.cohort_id)
    program = session.get(m.Program, cohort.program_id)
    return s.CheckinInfo(
        program_name=program.name, cohort_name=cohort.name, today=cohort_today(session, cohort),
        event=event_schema(event),
    )


@public.post("/api/checkin/{token}", response_model=s.CheckinResult, **api)
def checkin(token: str, body: s.CheckinRequest, session: Session = Depends(get_session)):
    event = actions.checkin_event(session, token)
    # Open on the event's day where the program runs, not where the server is.
    today = cohort_today(session, session.get(m.Cohort, event.cohort_id))
    result = actions.check_in(session, event, body.email, today)
    bump(session, session.get(m.Cohort, event.cohort_id))
    session.commit()
    return result


# ---- Calendar feed (public: anyone with the program's private link) ----


@public.get("/api/calendar/{token}.ics", include_in_schema=False)
def calendar(token: str, session: Session = Depends(get_session)):
    """The program's events, for Google Calendar, Outlook or Apple Calendar to subscribe to."""
    program = calendar_feed.program_by_token(session, token)
    if program is None:
        raise HTTPException(status_code=404, detail="This calendar link isn't valid.")
    return Response(
        calendar_feed.build_feed(session, program),
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": 'inline; filename="calendar.ics"', "Cache-Control": "no-cache"},
    )


# ---- Forms (public: anyone with the link) ----


def form_cohort(session: Session, form: m.RecordForm) -> m.Cohort:
    """The cohort a form link collects for: its program's current one."""
    program_id = session.get(m.RecordType, form.type_id).program_id
    cohort = program_cohort(session, program_id)
    if cohort is None:
        raise HTTPException(status_code=404, detail="This form link isn't valid.")
    return cohort


@public.get("/api/f/{token}", response_model=s.PublicForm, **api)
def form_info(token: str, session: Session = Depends(get_session)):
    form = records.form_by_token(session, token)
    program = session.get(m.Program, form_cohort(session, form).program_id)
    asked = {f.id: f for f in records.fields_of(session, form.type_id)}
    return s.PublicForm(
        title=form.title, description=form.description, program_name=program.name, roster=form.roster,
        fields=[
            s.RecordField(id=f.id, label=f.label, type=f.type, options=f.options, required=f.required)
            for f in (asked[i] for i in form.field_ids if i in asked)
        ],
    )


@public.post("/api/f/{token}", response_model=s.FormResult, **api)
def submit_form(token: str, body: s.FormSubmission, session: Session = Depends(get_session)):
    form = records.form_by_token(session, token)
    cohort = form_cohort(session, form)
    result = records.submit_form(session, cohort, form, body)
    bump(session, cohort)
    session.commit()
    return result
