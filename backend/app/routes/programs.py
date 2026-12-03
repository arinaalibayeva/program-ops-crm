"""Programs and their cohorts, settings, the organization's data, and the demo."""

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from .. import models as m
from .. import schemas as s
from ..auth import COOKIE, require_admin, require_manager
from ..clock import organization_today
from ..config import settings
from ..db import get_session
from ..deps import api, bump, cohort_dep, saved, with_statuses
from ..seed import reset
from ..services import calendar_feed, cohorts
from ..services import organization as organizations
from ..services import program_settings
from ..services import programs
from ..services.requirements import weekly_history
from ..snapshot import build_snapshot, current_cohort

admin = APIRouter(dependencies=[Depends(require_admin)])


# ---- The program's calendar feed link ----


def calendar_link(session: Session, cohort: m.Cohort, replace: bool = False) -> s.CalendarLink:
    token = calendar_feed.feed_token(session, session.get(m.Program, cohort.program_id), replace)
    return s.CalendarLink(path=f"/api/calendar/{token}.ics")


@admin.get("/api/calendar-link", response_model=s.CalendarLink, **api)
def view_calendar_link(session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    """The program's private feed link, made the first time someone asks."""
    return calendar_link(session, cohort)


@admin.post("/api/calendar-link/replace", response_model=s.CalendarLink, **api)
def replace_calendar_link(
    session: Session = Depends(get_session),
    cohort: m.Cohort = Depends(cohort_dep),
    manager: m.User = Depends(require_manager),
):
    """A new link, for when the old one went somewhere it shouldn't. Calendars using the old one stop updating."""
    return calendar_link(session, cohort, replace=True)


# ---- Program settings (managers only) ----


@admin.patch("/api/settings", response_model=s.CohortData, **api)
def update_settings(
    body: s.SettingsPatch,
    session: Session = Depends(get_session),
    cohort: m.Cohort = Depends(cohort_dep),
    manager: m.User = Depends(require_manager),
):
    program_settings.update(session, cohort, body)
    return saved(session, cohort)


@admin.get("/api/cohorts", response_model=list[s.CohortSummary], **api)
def list_cohorts(
    session: Session = Depends(get_session),
    cohort: m.Cohort = Depends(cohort_dep),
    user: m.User = Depends(require_admin),
):
    return cohorts.all_cohorts(session, cohort)


@admin.get("/api/cohorts/{cohort_id}/history", response_model=list[s.WeekPoint], **api)
def view_cohort_history(
    cohort_id: str, session: Session = Depends(get_session), user: m.User = Depends(require_admin)
):
    """The weekly history of any of the organization's cohorts, for looking back at a past one."""
    return weekly_history(build_snapshot(session, cohorts.past_cohort(session, user.organization_id, cohort_id)))


@admin.get("/api/cohorts/{cohort_id}", response_model=s.CohortData, **api)
def view_cohort(cohort_id: str, session: Session = Depends(get_session), user: m.User = Depends(require_admin)):
    """Any of the organization's cohorts, to look at. Changes always go to the current one."""
    return with_statuses(session, cohorts.past_cohort(session, user.organization_id, cohort_id))


@admin.post("/api/cohorts", response_model=s.CohortData, **api)
def start_next_cohort(
    body: s.NewCohort,
    session: Session = Depends(get_session),
    cohort: m.Cohort = Depends(cohort_dep),
    manager: m.User = Depends(require_manager),
):
    """Starts the program's next cohort, which the app then shows instead of this one."""
    return saved(session, cohorts.start_next(session, cohort, body), whole=True)


# ---- Programs ----


@admin.get("/api/programs", response_model=list[s.ProgramSummary], **api)
def list_programs(
    session: Session = Depends(get_session),
    cohort: m.Cohort = Depends(cohort_dep),
    user: m.User = Depends(require_admin),
):
    return programs.all_programs(session, user.organization_id, cohort)


@admin.post("/api/programs", response_model=s.CohortData, **api)
def create_program(
    body: s.NewProgram, session: Session = Depends(get_session), manager: m.User = Depends(require_manager)
):
    """Adds a program with its first cohort, and opens it."""
    cohort = programs.create(session, manager, body)
    session.commit()
    return with_statuses(session, cohort)


@admin.post("/api/programs/{program_id}/open", response_model=s.CohortData, **api)
def open_program(program_id: str, session: Session = Depends(get_session), user: m.User = Depends(require_admin)):
    """Switches to another program; every page then shows its current cohort."""
    cohort = programs.open_program(session, user, program_id)
    session.commit()
    return with_statuses(session, cohort)


@admin.get("/api/organization/export")
def export_organization(session: Session = Depends(get_session), manager: m.User = Depends(require_manager)):
    data = organizations.export(session, manager.organization_id)
    day = organization_today(session, manager.organization_id).isoformat()
    return JSONResponse(
        data, headers={"Content-Disposition": f'attachment; filename="program-ops-export-{day}.json"'}
    )


@admin.post("/api/organization/delete", status_code=204)
def delete_organization(
    body: s.DeleteOrganization,
    response: Response,
    session: Session = Depends(get_session),
    manager: m.User = Depends(require_manager),
):
    """Permanent. Asks for the organization's name and the manager's password first."""
    organizations.delete_organization(session, manager, body)
    session.commit()
    response.delete_cookie(COOKIE, path="/")


# ---- Demo data ----


@admin.post("/api/reset", response_model=s.CohortData, **api)
def reset_demo(session: Session = Depends(get_session), user: m.User = Depends(require_admin)):
    # Only the demo organization's sample data can be reloaded; real organizations' data is never wiped.
    if not settings.allow_reset or user.organization_id != m.DEMO_ORG_ID:
        raise HTTPException(status_code=403, detail="Resetting is turned off here.")
    # The sample comes back with the same ids, so its version carries on from
    # the old one; open browsers then see it as newer and take it.
    old = current_cohort(session, m.DEMO_ORG_ID)
    versions = {c.id: c.version or 0 for c in ([old] if old else [])}
    reset(session)
    session.flush()
    cohort = current_cohort(session, m.DEMO_ORG_ID)
    bump(session, cohort)
    cohort.version = max(cohort.version, versions.get(cohort.id, 0) + 1)
    session.commit()
    return with_statuses(session, cohort)
