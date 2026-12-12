"""The cohort's everyday data: attendance, requirements, notes,
participants, events and custom fields."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models as m
from .. import schemas as s
from ..auth import require_admin
from ..clock import cohort_today
from ..db import get_session
from ..deps import api, cohort_dep, opened, saved, with_statuses
from ..services import actions
from ..services.requirements import all_statuses, participant_summary, weekly_history
from ..snapshot import build_snapshot

admin = APIRouter(dependencies=[Depends(require_admin)])


@admin.get("/api/cohort", response_model=s.CohortData, **api)
def get_cohort(session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    return opened(session, cohort)


@admin.get("/api/statuses", response_model=s.Statuses, **api)
def get_statuses(session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    return all_statuses(build_snapshot(session, cohort))


@admin.get("/api/history", response_model=list[s.WeekPoint], **api)
def get_history(session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    """How the cohort stood at the end of each finished week, for the Requirements page's chart."""
    return weekly_history(build_snapshot(session, cohort))


# ---- Attendance and requirements ----


@admin.post("/api/attendance/toggle", response_model=s.CohortData, **api)
def toggle_attendance(
    body: s.AttendanceToggle, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)
):
    actions.toggle_attendance(session, cohort, body.event_id, body.enrollment_id)
    return saved(session, cohort)


@admin.post("/api/completions/toggle", response_model=s.CohortData, **api)
def toggle_completion(
    body: s.CompletionToggle, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)
):
    actions.toggle_completion(session, cohort, body.requirement_id, body.subject_id, cohort_today(session, cohort))
    return saved(session, cohort)


@admin.put("/api/exemptions", response_model=s.CohortData, **api)
def set_exemption(
    body: s.ExemptionSet, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep),
    user: m.User = Depends(require_admin),
):
    actions.set_exemption(session, cohort, body.requirement_id, body.subject_id, body.excused, body.reason,
                          until=body.until, actor=user.name, today=cohort_today(session, cohort))
    return saved(session, cohort)


@admin.post("/api/attendance/taken", response_model=s.CohortData, **api)
def set_attendance_taken(
    body: s.AttendanceTaken, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)
):
    """Attendance for an event is complete (or not, to take it back)."""
    actions.set_attendance_taken(session, cohort, body.event_id, body.taken)
    return saved(session, cohort)


@admin.post("/api/participants/{enrollment_id}/new-link", response_model=s.CohortData, **api)
def new_participant_link(
    enrollment_id: str, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)
):
    """Replaces a participant's personal page link, say after it was shared by mistake."""
    actions.new_link(session, cohort, "participant", enrollment_id)
    return saved(session, cohort)


@admin.post("/api/teams/{team_id}/new-link", response_model=s.CohortData, **api)
def new_team_link(team_id: str, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    """Replaces a team's page link."""
    actions.new_link(session, cohort, "team", team_id)
    return saved(session, cohort)


@admin.post("/api/events/{event_id}/new-code", response_model=s.CohortData, **api)
def new_event_code(event_id: str, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    """Replaces an event's check-in code and link."""
    actions.new_checkin_code(session, cohort, event_id)
    return saved(session, cohort)


@admin.post("/api/requirements", response_model=s.CohortData, **api)
def add_requirement(
    body: s.RequirementIn, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)
):
    actions.add_requirement(session, cohort, body)
    return saved(session, cohort)


@admin.put("/api/requirements/{requirement_id}", response_model=s.CohortData, **api)
def update_requirement(
    requirement_id: str,
    body: s.RequirementIn,
    session: Session = Depends(get_session),
    cohort: m.Cohort = Depends(cohort_dep),
):
    actions.update_requirement(session, cohort, requirement_id, body)
    return saved(session, cohort)


@admin.delete("/api/requirements/{requirement_id}", response_model=s.CohortData, **api)
def delete_requirement(
    requirement_id: str, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)
):
    actions.delete_requirement(session, cohort, requirement_id)
    return saved(session, cohort)


# ---- Notes ----


@admin.post("/api/nudges", response_model=s.CohortData, **api)
def add_nudge(
    body: s.NudgeIn,
    session: Session = Depends(get_session),
    cohort: m.Cohort = Depends(cohort_dep),
    user: m.User = Depends(require_admin),
):
    actions.add_nudge(session, cohort, body, user.name, cohort_today(session, cohort))
    return saved(session, cohort)


@admin.post("/api/nudges/{nudge_id}/close", response_model=s.CohortData, **api)
def close_nudge(
    nudge_id: str,
    session: Session = Depends(get_session),
    cohort: m.Cohort = Depends(cohort_dep),
    user: m.User = Depends(require_admin),
):
    actions.close_nudge(session, cohort, nudge_id, cohort_today(session, cohort), user.name)
    return saved(session, cohort)


@admin.post("/api/notes", response_model=s.CohortData, **api)
def add_note(
    body: s.NoteCreate,
    session: Session = Depends(get_session),
    cohort: m.Cohort = Depends(cohort_dep),
    user: m.User = Depends(require_admin),
):
    actions.add_note(session, cohort, body, user.name)
    return saved(session, cohort)


@admin.patch("/api/notes/{note_id}", response_model=s.CohortData, **api)
def update_note(
    note_id: str, body: s.NotePatch, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)
):
    actions.update_note(session, cohort, note_id, body)
    return saved(session, cohort)


@admin.delete("/api/notes/{note_id}", response_model=s.CohortData, **api)
def delete_note(note_id: str, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    actions.delete_note(session, cohort, note_id)
    return saved(session, cohort)


# ---- Participants ----


@admin.put("/api/participants/{enrollment_id}", response_model=s.CohortData, **api)
def update_participant(
    enrollment_id: str,
    body: s.ParticipantDraft,
    session: Session = Depends(get_session),
    cohort: m.Cohort = Depends(cohort_dep),
):
    actions.update_participant(session, cohort, enrollment_id, body, cohort_today(session, cohort))
    return saved(session, cohort)


@admin.post("/api/participants/{enrollment_id}/preview", response_model=s.SubjectStatus, **api)
def preview_participant(
    enrollment_id: str,
    body: s.ParticipantDraft,
    session: Session = Depends(get_session),
    cohort: m.Cohort = Depends(cohort_dep),
):
    """The participant's status if edit mode were saved now, without saving it."""
    enrollment = session.get(m.Enrollment, enrollment_id)
    if enrollment is None or enrollment.cohort_id != cohort.id:
        raise HTTPException(status_code=404, detail="Participant not found.")
    # Statuses don't depend on name, email or profile fields, so a half-typed
    # email doesn't stop the preview: those keep their saved values.
    person = session.get(m.Person, enrollment.person_id)
    body = body.model_copy(update={"name": person.name, "email": person.email, "fields": enrollment.fields or {}})
    try:
        actions.update_participant(session, cohort, enrollment_id, body, cohort_today(session, cohort))
        session.flush()
        return participant_summary(build_snapshot(session, cohort), enrollment_id)
    finally:
        session.rollback()


# ---- Events ----


@admin.post("/api/events", response_model=s.CohortData, **api)
def add_event(body: s.EventIn, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    actions.add_event(session, cohort, body)
    return saved(session, cohort)


@admin.delete("/api/events/{event_id}", response_model=s.CohortData, **api)
def delete_event(event_id: str, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    actions.delete_event(session, cohort, event_id)
    return saved(session, cohort)


@admin.patch("/api/events/{event_id}", response_model=s.CohortData, **api)
def update_event(
    event_id: str, body: s.EventPatch, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)
):
    actions.update_event(session, cohort, event_id, body)
    return saved(session, cohort)


# ---- Custom fields ----


@admin.post("/api/fields", response_model=s.CohortData, **api)
def add_field(
    body: s.FieldDefinitionIn, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)
):
    actions.add_field(session, cohort, body)
    return saved(session, cohort)


@admin.patch("/api/fields/{field_id}", response_model=s.CohortData, **api)
def update_field(
    field_id: str, body: s.FieldPatch, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)
):
    actions.update_field(session, cohort, field_id, body)
    return saved(session, cohort)


@admin.post("/api/fields/{field_id}/move", response_model=s.CohortData, **api)
def move_field(
    field_id: str, body: s.MoveField, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)
):
    actions.move_field(session, cohort, field_id, body.to_index)
    return saved(session, cohort)


@admin.delete("/api/fields/{field_id}", response_model=s.CohortData, **api)
def delete_field(field_id: str, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    actions.delete_field(session, cohort, field_id)
    return saved(session, cohort)
