"""Custom record types, their fields and records, calculations, rules and forms."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import models as m
from .. import schemas as s
from ..auth import require_admin
from ..db import get_session
from ..deps import api, cohort_dep, saved
from ..services import records

admin = APIRouter(dependencies=[Depends(require_admin)])


# ---- Custom record types ----


@admin.post("/api/record-types", response_model=s.CohortData, **api)
def add_record_type(
    body: s.RecordTypeCreate, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)
):
    records.add_type(session, cohort, body)
    return saved(session, cohort)


@admin.patch("/api/record-types/{type_id}", response_model=s.CohortData, **api)
def update_record_type(
    type_id: str, body: s.RecordTypePatch, session: Session = Depends(get_session),
    cohort: m.Cohort = Depends(cohort_dep),
):
    records.update_type(session, cohort, type_id, body)
    return saved(session, cohort)


@admin.delete("/api/record-types/{type_id}", response_model=s.CohortData, **api)
def delete_record_type(type_id: str, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    records.delete_type(session, cohort, type_id)
    return saved(session, cohort)


@admin.post("/api/record-types/{type_id}/fields", response_model=s.CohortData, **api)
def add_record_field(
    type_id: str, body: s.RecordFieldCreate, session: Session = Depends(get_session),
    cohort: m.Cohort = Depends(cohort_dep),
):
    records.add_field(session, cohort, type_id, body)
    return saved(session, cohort)


@admin.patch("/api/record-fields/{field_id}", response_model=s.CohortData, **api)
def update_record_field(
    field_id: str, body: s.RecordFieldPatch, session: Session = Depends(get_session),
    cohort: m.Cohort = Depends(cohort_dep),
):
    records.update_field(session, cohort, field_id, body)
    return saved(session, cohort)


@admin.post("/api/record-fields/{field_id}/move", response_model=s.CohortData, **api)
def move_record_field(
    field_id: str, body: s.MoveField, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)
):
    records.move_field(session, cohort, field_id, body.to_index)
    return saved(session, cohort)


@admin.delete("/api/record-fields/{field_id}", response_model=s.CohortData, **api)
def delete_record_field(field_id: str, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    records.delete_field(session, cohort, field_id)
    return saved(session, cohort)


@admin.post("/api/records", response_model=s.CohortData, **api)
def add_record(body: s.RecordCreate, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    records.add_record(session, cohort, body)
    return saved(session, cohort)


@admin.put("/api/records/{record_id}", response_model=s.CohortData, **api)
def update_record(
    record_id: str, body: s.RecordValues, session: Session = Depends(get_session),
    cohort: m.Cohort = Depends(cohort_dep),
):
    records.update_record(session, cohort, record_id, body.values)
    return saved(session, cohort)


@admin.delete("/api/records/{record_id}", response_model=s.CohortData, **api)
def delete_record(record_id: str, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    records.delete_record(session, cohort, record_id)
    return saved(session, cohort)


@admin.post("/api/calculations", response_model=s.CohortData, **api)
def add_calculation(
    body: s.CalculationCreate, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)
):
    records.add_calculation(session, cohort, body)
    return saved(session, cohort)


@admin.delete("/api/calculations/{calc_id}", response_model=s.CohortData, **api)
def delete_calculation(calc_id: str, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    records.delete_calculation(session, cohort, calc_id)
    return saved(session, cohort)


@admin.post("/api/rules", response_model=s.CohortData, **api)
def add_rule(body: s.RuleCreate, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    records.add_rule(session, cohort, body)
    return saved(session, cohort)


@admin.delete("/api/rules/{rule_id}", response_model=s.CohortData, **api)
def delete_rule(rule_id: str, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    records.delete_rule(session, cohort, rule_id)
    return saved(session, cohort)


@admin.post("/api/forms", response_model=s.CohortData, **api)
def add_form(body: s.RecordFormCreate, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    records.add_form(session, cohort, body)
    return saved(session, cohort)


@admin.patch("/api/forms/{form_id}", response_model=s.CohortData, **api)
def update_form(
    form_id: str, body: s.RecordFormPatch, session: Session = Depends(get_session),
    cohort: m.Cohort = Depends(cohort_dep),
):
    records.update_form(session, cohort, form_id, body)
    return saved(session, cohort)


@admin.delete("/api/forms/{form_id}", response_model=s.CohortData, **api)
def delete_form(form_id: str, session: Session = Depends(get_session), cohort: m.Cohort = Depends(cohort_dep)):
    records.delete_form(session, cohort, form_id)
    return saved(session, cohort)
