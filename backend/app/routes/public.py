"""What works without signing in: the health check, check-in and forms."""

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from .. import schemas as s
from ..auth import LOCK_MINUTES, check_limit, client_key, count_failure, refuse_after_failures, require_admin
from ..config import settings
from ..clock import cohort_today
from ..db import get_session
from ..deps import api, bump, carry_forward, log
from ..services import actions, calendar_feed, personal_page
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


# ---- Limits ----
# These pages need no sign-in, so wrong guesses (an email that isn't in the
# program, a code or link that doesn't exist) are counted for each visitor and
# refused after settings.public_failure_limit in LOCK_MINUTES. Right answers
# don't count, so a whole room checking in from one network isn't stopped.

TOO_MANY = f"Too many tries that didn't match. Wait {LOCK_MINUTES} minutes and try again."


def _guess_key(request: Request) -> str:
    return f"guess:{client_key(request)}"


def guarded(session: Session, request: Request, find):
    """Runs a lookup by something guessable; a 404 counts as a wrong guess."""
    key = _guess_key(request)
    refuse_after_failures(session, key, TOO_MANY)
    try:
        return find()
    except HTTPException as e:
        if e.status_code == 404:
            count_failure(session, key)
        raise


# ---- Public check-in (no login, reveals nothing about participants) ----


@public.get("/api/checkin/{token}", response_model=s.CheckinInfo, **api)
def checkin_info(token: str, request: Request, session: Session = Depends(get_session)):
    event = guarded(session, request, lambda: actions.checkin_event(session, token))
    cohort = session.get(m.Cohort, event.cohort_id)
    program = session.get(m.Program, cohort.program_id)
    return s.CheckinInfo(
        program_name=program.name, cohort_name=cohort.name, today=cohort_today(session, cohort),
        event=event_schema(event),
    )


@public.post("/api/checkin/{token}", response_model=s.CheckinResult, **api)
def checkin(token: str, body: s.CheckinRequest, request: Request, session: Session = Depends(get_session)):
    event = guarded(session, request, lambda: actions.checkin_event(session, token))
    # Open on the event's day where the program runs, not where the server is.
    today = cohort_today(session, session.get(m.Cohort, event.cohort_id))
    result = actions.check_in(session, event, body.email[:254], today)
    if result.status == "not_found":
        # An email that isn't in the program: counted, so nobody can try
        # address after address to learn who's enrolled.
        count_failure(session, _guess_key(request))
        return result
    cohort = session.get(m.Cohort, event.cohort_id)
    bump(session, cohort)
    session.commit()
    carry_forward(session, cohort)
    return result


@public.get("/api/checkin/code/{code}", response_model=s.CheckinCode, **api)
def checkin_by_code(code: str, request: Request, session: Session = Depends(get_session)):
    """The event a short code is for, so typing the code opens its check-in."""
    return s.CheckinCode(token=guarded(session, request, lambda: personal_page.token_for_code(session, code[:12])))


# ---- A participant's or team's own page (public: anyone with their private link) ----


@public.get("/api/p/{token}", response_model=s.PersonalPage, **api)
def personal(token: str, request: Request, session: Session = Depends(get_session)):
    return guarded(session, request, lambda: personal_page.page(session, token))


@public.post("/api/p/{token}/submit", response_model=s.PersonalPage, **api)
def personal_submit(token: str, body: s.PersonalSubmit, request: Request, session: Session = Depends(get_session)):
    guarded(session, request, lambda: personal_page.find(session, token))
    check_limit(
        session, f"handin:{token[:24]}",
        f"That's a lot of hand-ins at once. Wait {LOCK_MINUTES} minutes and try again.",
        limit=settings.hand_in_limit,
    )
    personal_page.submit(session, token, body)
    return personal_page.page(session, token)


@public.post("/api/p/{token}/checkin", response_model=s.CheckinResult, **api)
def personal_checkin(token: str, body: s.PersonalCheckin, request: Request, session: Session = Depends(get_session)):
    guarded(session, request, lambda: personal_page.find(session, token))
    return personal_page.check_in(session, token, body.event_id)


# ---- Calendar feed (public: anyone with the program's private link) ----


@public.get("/api/calendar/{token}.ics", include_in_schema=False)
def calendar(token: str, request: Request, session: Session = Depends(get_session)):
    """The program's events, for Google Calendar, Outlook or Apple Calendar to subscribe to."""

    def find():
        program = calendar_feed.program_by_token(session, token)
        if program is None:
            raise HTTPException(status_code=404, detail="This calendar link isn't valid.")
        return program

    program = guarded(session, request, find)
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
def form_info(token: str, request: Request, session: Session = Depends(get_session)):
    form = guarded(session, request, lambda: records.form_by_token(session, token))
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
def submit_form(token: str, body: s.FormSubmission, request: Request, session: Session = Depends(get_session)):
    form = guarded(session, request, lambda: records.form_by_token(session, token))
    check_limit(
        session, f"form:{token[:24]}:{client_key(request)}",
        f"That's a lot of answers at once. Wait {LOCK_MINUTES} minutes and try again.",
        limit=settings.form_limit,
    )
    cohort = form_cohort(session, form)
    result = records.submit_form(session, cohort, form, body)
    bump(session, cohort)
    session.commit()
    carry_forward(session, cohort)
    return result
