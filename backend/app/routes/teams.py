"""Teams, partners and their contacts, and the projects that join them."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import models as m
from .. import schemas as s
from ..auth import require_admin
from ..clock import cohort_today
from ..db import get_session
from ..deps import api, cohort_dep, saved
from ..services import actions

admin = APIRouter(dependencies=[Depends(require_admin)])


# ---- Partners and owners ----


@admin.post("/api/partners", response_model=s.CohortData, **api)
def add_partner(
    body: s.PartnerCreate, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)
):
    actions.add_partner(session, cohort, body)
    return saved(session, cohort)


@admin.patch("/api/partners/{partner_id}", response_model=s.CohortData, **api)
def update_partner(
    partner_id: str, body: s.PartnerPatch, session: Session = Depends(get_session),
    cohort: m.Cohort = Depends(cohort_dep),
):
    actions.update_partner(session, cohort, partner_id, body)
    return saved(session, cohort)


@admin.post("/api/partners/{partner_id}/contacts", response_model=s.CohortData, **api)
def add_contact(
    partner_id: str, body: s.PartnerContactCreate, session: Session = Depends(get_session),
    cohort: m.Cohort = Depends(cohort_dep),
):
    actions.add_contact(session, cohort, partner_id, body)
    return saved(session, cohort)


@admin.delete("/api/partner-contacts/{contact_id}", response_model=s.CohortData, **api)
def delete_contact(contact_id: str, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    actions.delete_contact(session, cohort, contact_id)
    return saved(session, cohort)


@admin.put("/api/projects/{project_id}/partner", response_model=s.CohortData, **api)
def set_project_partner(
    project_id: str, body: s.ProjectPartner, session: Session = Depends(get_session),
    cohort: m.Cohort = Depends(cohort_dep),
):
    actions.set_project_partner(session, cohort, project_id, body.partner_id)
    return saved(session, cohort)


@admin.post("/api/teams", response_model=s.CohortData, **api)
def add_team(body: s.TeamCreate, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    actions.add_team(session, cohort, body)
    return saved(session, cohort)


@admin.patch("/api/teams/{team_id}", response_model=s.CohortData, **api)
def rename_team(
    team_id: str, body: s.TeamRename, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)
):
    actions.rename_team(session, cohort, team_id, body.name)
    return saved(session, cohort)


@admin.put("/api/teams/{team_id}/members", response_model=s.CohortData, **api)
def set_team_members(
    team_id: str, body: s.TeamMembers, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)
):
    actions.set_team_members(session, cohort, team_id, body.enrollment_ids, cohort_today(session, cohort))
    return saved(session, cohort)


@admin.delete("/api/teams/{team_id}", response_model=s.CohortData, **api)
def delete_team(team_id: str, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    actions.delete_team(session, cohort, team_id)
    return saved(session, cohort)


@admin.put("/api/teams/{team_id}/owner", response_model=s.CohortData, **api)
def set_team_owner(
    team_id: str, body: s.TeamOwner, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)
):
    actions.set_team_owner(session, cohort, team_id, body.owner_id)
    return saved(session, cohort)
