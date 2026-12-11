"""Keeping a program's events in Google Calendar: connecting, syncing and letting go."""

import urllib.parse

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from .. import models as m
from .. import schemas as s
from ..auth import require_admin, require_manager
from ..config import settings
from ..db import get_session
from ..deps import api, cohort_dep, log
from ..services import google_calendar as google

public = APIRouter()
admin = APIRouter(dependencies=[Depends(require_admin)])


def program_of(session: Session, cohort: m.Cohort) -> m.Program:
    return session.get(m.Program, cohort.program_id)


@admin.get("/api/google", response_model=s.GoogleStatus, **api)
def google_status(session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    return google.status(session, program_of(session, cohort))


@admin.post("/api/google/connect", response_model=s.GoogleConnect, **api)
def google_connect(
    session: Session = Depends(get_session),
    cohort: m.Cohort = Depends(cohort_dep),
    manager: m.User = Depends(require_manager),
):
    """Where to send the manager to let the app make and update a calendar in their Google account."""
    return s.GoogleConnect(url=google.connect_url(program_of(session, cohort), manager.name))


@public.get("/api/google/callback", include_in_schema=False)
def google_callback(
    code: str | None = None, state: str | None = None, error: str | None = None,
    session: Session = Depends(get_session),
):
    """Google sends the person back here. Signed state says which program, so no sign-in is read."""
    back = settings.site_url.rstrip("/") + "/admin/events?"
    if error or not code or not state:
        reason = "You didn't allow access in Google." if error == "access_denied" else "Google didn't finish connecting."
        return RedirectResponse(back + urllib.parse.urlencode({"google": "error", "reason": reason}), status_code=303)
    try:
        google.finish_connect(session, code, state)
    except HTTPException as e:
        return RedirectResponse(back + urllib.parse.urlencode({"google": "error", "reason": e.detail}), status_code=303)
    except google.GoogleError as e:
        log.warning("google connect failed: %s", e.message)
        session.rollback()
        reason = f"Google said: {e.message}"
        return RedirectResponse(back + urllib.parse.urlencode({"google": "error", "reason": reason}), status_code=303)
    return RedirectResponse(back + "google=connected", status_code=303)


@admin.post("/api/google/sync", response_model=s.GoogleStatus, **api)
def google_sync(session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    """Sends every event again, for when something was missed."""
    program = program_of(session, cohort)
    google.sync(session, program, everything=True)
    return google.status(session, program)


@admin.post("/api/google/disconnect", response_model=s.GoogleStatus, **api)
def google_disconnect(
    session: Session = Depends(get_session),
    cohort: m.Cohort = Depends(cohort_dep),
    manager: m.User = Depends(require_manager),
):
    program = program_of(session, cohort)
    google.disconnect(session, program)
    return google.status(session, program)
