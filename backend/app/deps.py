"""What the routes share: the cohort a request works on, and saving a change
with a reply of only what changed. See app/changes.py."""

import logging

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from . import changes
from . import models as m
from . import schemas as s
from .auth import require_admin
from .db import get_session
from .services import google_calendar, programs
from .services import flow
from .services.requirements import all_statuses
from .snapshot import build_snapshot, user_cohort

log = logging.getLogger("program_ops")

# Writes that only look, like the edit-mode preview, need no "before" picture.
READS = {"GET", "HEAD", "OPTIONS"}
LOOK_ONLY = ("/preview", "/import/read", "/import/sheet")


def cohort_dep(
    request: Request, session: Session = Depends(get_session), user: m.User = Depends(require_admin)
) -> m.Cohort:
    """The cohort of the program the signed-in person is working in. Every admin
    route works on this cohort only, and the services answer 404 for ids outside
    it, so one organization can never see or change another's data.

    For a change, it also keeps the cohort as it is now, before anything is
    changed, so saved() can reply with only what changed and spot conflicts."""
    cohort = user_cohort(session, user)
    if cohort is None:
        raise HTTPException(status_code=503, detail="This account has no program yet. Ask a manager to add one.")
    if request.method not in READS and not request.url.path.endswith(LOOK_ONLY):
        header = request.headers.get(changes.VERSION_HEADER)
        session.info["before"] = changes.Before(
            cohort_id=cohort.id,
            version=cohort.version or 0,
            data=changes.dumped(with_statuses(session, cohort)),
            client_version=int(header) if header and header.isdigit() else None,
            user_id=user.id,
        )
    return cohort


def with_statuses(session: Session, cohort: m.Cohort) -> s.CohortData:
    """The cohort with every status worked out, which is how the frontend gets them."""
    data = build_snapshot(session, cohort)
    data.statuses = all_statuses(data)
    data.version = cohort.version or 0
    return data


def lock(session: Session, cohort: m.Cohort) -> None:
    """Holds the cohort's row until this request commits or rolls back, so two
    requests carrying the day forward (flow.sweep) take turns instead of both
    writing the same status change or follow-up. SQLite has no row locks and
    lets one writer in at a time anyway."""
    if session.get_bind().dialect.name == "postgresql":
        session.execute(select(m.Cohort.id).where(m.Cohort.id == cohort.id).with_for_update())
        session.refresh(cohort)


def resnapshot(session: Session, cohort: m.Cohort, data: s.CohortData) -> s.CohortData:
    """The cohort again after flow.sweep wrote to it. The sweep only adds links,
    status marks, follow-ups and history, none of which a status depends on, so
    the statuses already worked out still hold."""
    fresh = build_snapshot(session, cohort)
    fresh.statuses = data.statuses
    fresh.version = cohort.version or 0
    return fresh


def saved(session: Session, cohort: m.Cohort, whole: bool = False):
    """Saves a change and replies with it: only what changed when the browser
    can use that, otherwise the whole cohort (always, with `whole`). Refuses the
    change (409) if it would overwrite someone else's change to the same thing
    that this browser hadn't seen. See app/changes.py."""
    before = session.info.pop("before", None)
    if before is not None and before.cohort_id != cohort.id:
        before = None  # A different cohort, like a newly started one.
    session.flush()
    lock(session, cohort)
    after_data = with_statuses(session, cohort)
    # Status changes, resolved nudges and new links that this change caused.
    if flow.sweep(session, cohort, after_data):
        session.flush()
        after_data = resnapshot(session, cohort, after_data)
    after = changes.dumped(after_data)
    patch, touched = changes.diff(before.data, after) if before else ({}, set())
    if before is not None:
        clash = changes.conflict(session, before, touched)
        if clash:
            session.rollback()
            log.info("conflict on %s in %s", clash, cohort.id)
            raise changes.refuse(changes.conflict_message(clash))
    if touched or before is None:
        changes.record(session, cohort, touched, before.user_id if before else None)
    session.commit()
    # Events changed here go to the program's Google calendar, if it has one.
    google_calendar.sync_quietly(session, cohort.program_id)
    after_data.version = cohort.version
    if not whole and before is not None:
        small = changes.reply(before, before.version, after, patch, cohort.version)
        if small is not None:
            return small
    return after_data


def opened(session: Session, cohort: m.Cohort) -> s.CohortData:
    """The cohort as it's opened: the day carried forward first (see services/flow.py).

    Most opens have nothing to carry forward and write nothing. The first look
    only finds out whether there's something to do, without writing. If there
    is, it's done under a lock on the cohort, from a fresh look, so a second
    person opening it at the same moment waits and then finds it done. Should
    the database still refuse (SQLite turns away a second writer rather than
    queueing it), the cohort is shown as it is and the next open catches up."""
    data = with_statuses(session, cohort)
    with session.no_autoflush:
        to_do = flow.sweep(session, cohort, data)
    if to_do:
        session.rollback()
        try:
            lock(session, cohort)
            data = with_statuses(session, cohort)
            if flow.sweep(session, cohort, data):
                changes.record(session, cohort, set(), None)
                session.commit()
                data = resnapshot(session, cohort, data)
            else:
                session.rollback()
        except (OperationalError, IntegrityError):
            session.rollback()
            log.warning("Carrying cohort %s forward clashed with another request; showing it as it is", cohort.id)
            data = with_statuses(session, cohort)
    # Events changed outside the app's own saves, like a reloaded sample, reach Google too.
    google_calendar.sync_quietly(session, cohort.program_id)
    return data


def carry_forward(session: Session, cohort: m.Cohort) -> None:
    """After a change saved without staff, like a hand-in from a personal page:
    the same daily update an open does (see opened), so the status change lands
    on the timeline that day, a nudge it sorted closes, and Google hears of it,
    without waiting for someone on the staff to open the program."""
    opened(session, cohort)


def bump(session: Session, cohort: m.Cohort | None) -> None:
    """For changes saved outside saved(), like a check-in: moves the cohort's
    version on, so open browsers catch up with the whole cohort next time."""
    if cohort is not None:
        changes.record(session, cohort, set(), None)


def bump_organization(session: Session, organization_id: str) -> None:
    """The staff list shows in every program, so a staff change moves each one on."""
    for program_id in session.scalars(select(m.Program.id).where(m.Program.organization_id == organization_id)):
        bump(session, programs.latest_cohort(session, program_id))


# Responses leave out empty optional fields, like the frontend's optional types.
api = {"response_model_exclude_none": True}
