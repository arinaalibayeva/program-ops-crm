"""Organizations can't see or change each other's data.

Organization A is the demo organization with the sample cohort, signed in as
its manager (the `client` fixture). Organization B is a second customer set up
here with one of everything. Every attempt A makes on B's data must be refused
and leave B's data exactly as it was.
"""

import datetime as dt

import pytest
from fastapi.testclient import TestClient

from app import models as m
from app.auth import hash_password
from app.clock import today_in
from app.config import settings
from app.main import app
from app.services import team
from app.snapshot import build_snapshot
from tests.conftest import PASSWORD

ORG_B = "org-b"
SECRET = "ORG-B-SECRET"  # in B's names and notes, so a leak is easy to spot
B_EMAIL = "bea@orgb.example"
B_FORM_TOKEN = "orgbformtoken1234567"


@pytest.fixture
def org_b(session_factory):
    """A second organization with a participant, team, partner, event, note,
    requirement, field, records, calculation, rule, form and staff. Its cohort
    starts after A's, so "the newest cohort in the database" would be B's."""
    today = today_in("UTC")  # B is on UTC, and uses the real date
    with session_factory() as s:
        s.add(m.Organization(id=ORG_B, name=f"Org B {SECRET}"))
        s.add(m.Program(id="orgb-prog", organization_id=ORG_B, name=f"B Program {SECRET}"))
        s.add(m.Cohort(id="orgb-cohort", program_id="orgb-prog", name="Spring 2027",
                       start_date=dt.date(2027, 1, 10), end_date=dt.date(2027, 5, 1)))
        s.add(m.User(id="orgb-manager", organization_id=ORG_B, name=f"B Manager {SECRET}",
                     email="manager@orgb.example", role="manager", password_hash=hash_password(PASSWORD)))
        s.add(m.User(id="orgb-staff", organization_id=ORG_B, name=f"B Staff {SECRET}",
                     email="staff@orgb.example", role="admin"))
        s.add(m.Person(id="orgb-person", organization_id=ORG_B, name=f"Bea {SECRET}", email=B_EMAIL))
        s.add(m.Enrollment(id="orgb-enr", person_id="orgb-person", cohort_id="orgb-cohort",
                           status="active", joined_at=dt.date(2027, 1, 10), fields={}))
        s.add(m.FieldDefinition(id="orgb-field", program_id="orgb-prog", label=f"B field {SECRET}", type="text"))
        s.add(m.Partner(id="orgb-partner", program_id="orgb-prog", name=f"B Partner {SECRET}", owner_id="orgb-staff"))
        s.add(m.PartnerContact(id="orgb-contact", partner_id="orgb-partner", name=f"B Contact {SECRET}"))
        s.add(m.Project(id="orgb-project", cohort_id="orgb-cohort", title=f"B Project {SECRET}",
                        partner_id="orgb-partner"))
        s.add(m.Team(id="orgb-team", cohort_id="orgb-cohort", name=f"B Team {SECRET}",
                     project_id="orgb-project", owner_id="orgb-staff"))
        s.flush()
        s.add(m.TeamMembership(enrollment_id="orgb-enr", team_id="orgb-team", start_date=dt.date(2027, 1, 10)))
        # On the demo's "today", so its check-in link is open.
        s.add(m.Event(id="orgb-event", cohort_id="orgb-cohort", title=f"B Event {SECRET}", category="workshop",
                      date=today, checkin_token="chk-orgb"))
        s.add(m.Requirement(id="orgb-req", cohort_id="orgb-cohort", name=f"B Req {SECRET}", scope="participant",
                            type="complete_by", params={"dueDate": "2027-03-01"}))
        s.add(m.Note(id="orgb-note", subject_type="participant", subject_id="orgb-enr", body=f"B note {SECRET}"))
        s.add(m.Nudge(id="orgb-nudge", cohort_id="orgb-cohort", requirement_id="orgb-req", subject_id="orgb-enr",
                      sent_on=today))
        s.add(m.RecordType(id="orgb-rt", program_id="orgb-prog", name=f"B Meetings {SECRET}", singular="Meeting"))
        s.flush()
        s.add(m.RecordField(id="orgb-rf-team", type_id="orgb-rt", label="Team", type="link", link_to="team"))
        s.add(m.RecordField(id="orgb-rf-date", type_id="orgb-rt", label="Date", type="date", position=1))
        s.add(m.RecordField(id="orgb-rf-text", type_id="orgb-rt", label="Summary", type="text", position=2))
        s.flush()
        s.add(m.CustomRecord(id="orgb-rec", type_id="orgb-rt", cohort_id="orgb-cohort",
                             values={"orgb-rf-team": "orgb-team", "orgb-rf-date": "2026-10-01",
                                     "orgb-rf-text": SECRET}))
        s.add(m.Calculation(id="orgb-calc", program_id="orgb-prog", label="Days since meeting", on="team",
                            kind="days_since", source_type_id="orgb-rt", via_field_id="orgb-rf-team",
                            date_field_id="orgb-rf-date"))
        s.flush()
        s.add(m.Rule(id="orgb-rule", calculation_id="orgb-calc", op="gt", value=21, status="at_risk",
                     message=f"B rule {SECRET}"))
        s.add(m.RecordForm(id="orgb-form", type_id="orgb-rt", title=f"B Form {SECRET}", field_ids=["orgb-rf-text"],
                           token=B_FORM_TOKEN, roster=True))
        s.add(m.Attendance(event_id="orgb-event", enrollment_id="orgb-enr", source="manual"))
        s.add(m.Completion(requirement_id="orgb-req", subject_id="orgb-enr", completed_at=today))
        s.commit()


def b_state(session_factory) -> str:
    """Everything B can see: its whole cohort, its staff and its accounts."""
    with session_factory() as s:
        cohort = s.get(m.Cohort, "orgb-cohort")
        users = sorted(
            (u.id, u.name, u.email, u.role)
            for u in s.query(m.User).filter(m.User.organization_id == ORG_B)
        )
        return "\n".join([
            build_snapshot(s, cohort).model_dump_json(),
            repr([x.model_dump() for x in team.members(s, ORG_B)]),
            repr(users),
        ])


def sign_in(email: str) -> TestClient:
    browser = TestClient(app)
    assert browser.post("/api/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200
    return browser


def a_ids(client) -> dict:
    data = client.get("/api/cohort").json()
    enrollment = next(e for e in data["enrollments"] if e["status"] == "active")
    return {
        "enrollment": enrollment,
        "team": data["teams"][0]["id"],
        "project": data["projects"][0]["id"],
        "partner": data["partners"][0]["id"],
        "event": data["events"][0]["id"],
        # The sample's hand-in deadlines are for teams.
        "requirement": next(r["id"] for r in data["requirements"] if r["type"] == "complete_by"),
    }


def draft(enrollment: dict, **changes) -> dict:
    """A participant edit that changes nothing unless told to."""
    return {
        "name": "Renamed", "email": "renamed@example.edu", "fields": enrollment.get("fields") or {},
        "teamId": None, "attendedEventIds": [], "completions": {}, "exemptions": {}, **changes,
    }


# ---- Reading ----


def test_a_sees_only_its_own_cohort(client, org_b):
    # B's cohort is the newest, which is what everyone used to get.
    response = client.get("/api/cohort")
    assert response.status_code == 200
    assert response.json()["program"]["id"] == "prog-civic"
    assert SECRET not in response.text and "orgb-" not in response.text


def test_a_sees_no_statuses_or_staff_from_b(client, org_b):
    statuses = client.get("/api/statuses")
    assert statuses.status_code == 200
    assert "orgb-" not in statuses.text
    staff = client.get("/api/team")
    assert staff.status_code == 200
    assert "orgb-" not in staff.text and SECRET not in staff.text
    assert "admin@example.edu" in staff.text


def test_b_sees_only_its_own_cohort(session_factory, client, org_b):
    b = sign_in("manager@orgb.example")
    data = b.get("/api/cohort").json()
    assert data["program"]["id"] == "orgb-prog"
    assert [e["id"] for e in data["enrollments"]] == ["orgb-enr"]
    assert {u["id"] for u in data["staff"]} == {"orgb-manager", "orgb-staff"}
    assert {u["id"] for u in b.get("/api/team").json()} == {"orgb-manager", "orgb-staff"}


# ---- Changing or deleting B's things by id ----

# (description, method, path, body). `a` holds A's own ids for attempts that
# mix A's things with B's, like moving A's participant onto B's team.
ATTEMPTS = [
    # Participants
    ("edit B's participant", "PUT", "/api/participants/orgb-enr", lambda a: draft(a["enrollment"])),
    ("put A's participant on B's team", "PUT", "/api/participants/{enrollment_id}",
     lambda a: draft(a["enrollment"], teamId="orgb-team")),
    ("give A's participant B's event", "PUT", "/api/participants/{enrollment_id}",
     lambda a: draft(a["enrollment"], attendedEventIds=["orgb-event"])),
    ("mark B's participant at B's event", "POST", "/api/attendance/toggle",
     lambda a: {"eventId": "orgb-event", "enrollmentId": "orgb-enr"}),
    ("mark B's participant at A's event", "POST", "/api/attendance/toggle",
     lambda a: {"eventId": a["event"], "enrollmentId": "orgb-enr"}),
    ("tick B's requirement", "POST", "/api/completions/toggle",
     lambda a: {"requirementId": "orgb-req", "subjectId": "orgb-enr"}),
    ("tick A's requirement for B's team", "POST", "/api/completions/toggle",
     lambda a: {"requirementId": a["requirement"], "subjectId": "orgb-team"}),
    # Notes and reminders
    ("edit B's note", "PATCH", "/api/notes/orgb-note", lambda a: {"body": "changed"}),
    ("delete B's note", "DELETE", "/api/notes/orgb-note", None),
    ("note on B's participant", "POST", "/api/notes",
     lambda a: {"subjectType": "participant", "subjectId": "orgb-enr", "body": "hi"}),
    ("note on B's team", "POST", "/api/notes", lambda a: {"subjectType": "team", "subjectId": "orgb-team", "body": "hi"}),
    ("note on B's partner", "POST", "/api/notes",
     lambda a: {"subjectType": "partner", "subjectId": "orgb-partner", "body": "hi"}),
    ("remind B's participant", "POST", "/api/nudges", lambda a: {"subjectId": "orgb-enr"}),
    ("remind about B's requirement", "POST", "/api/nudges",
     lambda a: {"requirementId": "orgb-req", "subjectId": "orgb-enr"}),
    # Events
    ("edit B's event", "PATCH", "/api/events/orgb-event", lambda a: {"title": "changed"}),
    ("delete B's event", "DELETE", "/api/events/orgb-event", None),
    ("new event with B's partner", "POST", "/api/events",
     lambda a: {"title": "Visit", "category": "partner", "date": "2026-11-01", "partnerId": "orgb-partner"}),
    ("move A's event to B's partner", "PATCH", "/api/events/{event_id}", lambda a: {"partnerId": "orgb-partner"}),
    # Partners and contacts
    ("edit B's partner", "PATCH", "/api/partners/orgb-partner", lambda a: {"name": "changed"}),
    ("add a contact to B's partner", "POST", "/api/partners/orgb-partner/contacts", lambda a: {"name": "Spy"}),
    ("delete B's contact", "DELETE", "/api/partner-contacts/orgb-contact", None),
    ("new partner looked after by B's staff", "POST", "/api/partners",
     lambda a: {"name": "New Partner", "ownerId": "orgb-staff"}),
    ("give A's partner to B's staff", "PATCH", "/api/partners/{partner_id}", lambda a: {"ownerId": "orgb-staff"}),
    # Projects and teams
    ("change B's project's partner", "PUT", "/api/projects/orgb-project/partner", lambda a: {"partnerId": None}),
    ("give A's project B's partner", "PUT", "/api/projects/{project_id}/partner", lambda a: {"partnerId": "orgb-partner"}),
    ("change B's team's owner", "PUT", "/api/teams/orgb-team/owner", lambda a: {"ownerId": None}),
    ("give A's team to B's staff", "PUT", "/api/teams/{team_id}/owner", lambda a: {"ownerId": "orgb-staff"}),
    # Participant fields
    ("edit B's field", "PATCH", "/api/fields/orgb-field", lambda a: {"label": "changed"}),
    ("move B's field", "POST", "/api/fields/orgb-field/move", lambda a: {"toIndex": 0}),
    ("delete B's field", "DELETE", "/api/fields/orgb-field", None),
    # Requirements
    ("edit B's requirement", "PUT", "/api/requirements/orgb-req",
     lambda a: {"name": "changed", "scope": "participant", "type": "complete_by", "params": {"dueDate": "2027-03-01"}}),
    ("delete B's requirement", "DELETE", "/api/requirements/orgb-req", None),
    # Record types, fields and records
    ("rename B's record type", "PATCH", "/api/record-types/orgb-rt", lambda a: {"name": "changed"}),
    ("delete B's record type", "DELETE", "/api/record-types/orgb-rt", None),
    ("add a field to B's record type", "POST", "/api/record-types/orgb-rt/fields",
     lambda a: {"label": "Extra", "type": "text"}),
    ("edit B's record field", "PATCH", "/api/record-fields/orgb-rf-text", lambda a: {"label": "changed"}),
    ("move B's record field", "POST", "/api/record-fields/orgb-rf-text/move", lambda a: {"toIndex": 0}),
    ("delete B's record field", "DELETE", "/api/record-fields/orgb-rf-text", None),
    ("add a record of B's type", "POST", "/api/records", lambda a: {"typeId": "orgb-rt", "values": {}}),
    ("edit B's record", "PUT", "/api/records/orgb-rec", lambda a: {"values": {}}),
    ("delete B's record", "DELETE", "/api/records/orgb-rec", None),
    # Tracked numbers, warning rules and forms
    ("track a number from B's records", "POST", "/api/calculations",
     lambda a: {"label": "Count", "on": "team", "kind": "count", "sourceTypeId": "orgb-rt",
                "viaFieldId": "orgb-rf-team"}),
    ("delete B's tracked number", "DELETE", "/api/calculations/orgb-calc", None),
    ("add a rule to B's tracked number", "POST", "/api/rules",
     lambda a: {"calculationId": "orgb-calc", "op": "gt", "value": 1, "status": "at_risk", "message": "x"}),
    ("delete B's rule", "DELETE", "/api/rules/orgb-rule", None),
    ("make a form for B's record type", "POST", "/api/forms",
     lambda a: {"typeId": "orgb-rt", "title": "Form", "fieldIds": ["orgb-rf-text"]}),
    ("edit B's form", "PATCH", "/api/forms/orgb-form", lambda a: {"title": "changed"}),
    ("delete B's form", "DELETE", "/api/forms/orgb-form", None),
    # B's staff accounts
    ("make a sign-in link for B's staff", "POST", "/api/team/orgb-staff/link", None),
    ("change B's staff's role", "PATCH", "/api/team/orgb-staff", lambda a: {"role": "manager"}),
    ("remove B's staff", "DELETE", "/api/team/orgb-staff", None),
    ("make a sign-in link for B's manager", "POST", "/api/team/orgb-manager/link", None),
]


@pytest.mark.parametrize(("method", "path", "body"), [a[1:] for a in ATTEMPTS], ids=[a[0] for a in ATTEMPTS])
def test_a_cannot_touch_b(client, session_factory, org_b, method, path, body):
    before = b_state(session_factory)
    a = a_ids(client)
    url = path.format(
        enrollment_id=a["enrollment"]["id"], event_id=a["event"], partner_id=a["partner"],
        project_id=a["project"], team_id=a["team"],
    )
    response = client.request(method, url, json=body(a) if body else None)
    assert response.status_code == 404, response.text
    assert b_state(session_factory) == before


def test_a_cannot_link_its_records_to_bs_things(client, session_factory, org_b):
    """Link values in a record are checked too. They're refused as bad input."""
    before = b_state(session_factory)
    data = client.get("/api/cohort").json()
    record_type, field = next(
        (t, f) for t in data["recordTypes"] for f in t["fields"] if f["type"] == "link" and f.get("linkTo") == "team"
    )
    response = client.post("/api/records", json={"typeId": record_type["id"], "values": {field["id"]: "orgb-team"}})
    assert response.status_code == 400
    assert "doesn't exist" in response.json()["detail"]
    assert b_state(session_factory) == before


# ---- Invites, demo mode, reset and public links ----


def test_invites_join_the_inviters_organization(client, session_factory, org_b):
    link = client.post("/api/team/invites", json={"name": "New Person", "email": "new@example.edu"}).json()
    with session_factory() as s:
        assert s.get(m.User, link["member"]["id"]).organization_id == m.DEMO_ORG_ID
    b = sign_in("manager@orgb.example")
    assert "new@example.edu" not in b.get("/api/team").text
    # The link page names the program the person was invited to.
    client.post("/api/auth/logout")
    assert client.get(f"/api/invites/{link['token']}").json()["programName"] == "Civic Projects"


def test_b_invites_join_b(session_factory, client, org_b):
    b = sign_in("manager@orgb.example")
    link = b.post("/api/team/invites", json={"name": "B Hire", "email": "hire@orgb.example"}).json()
    with session_factory() as s:
        assert s.get(m.User, link["member"]["id"]).organization_id == ORG_B
    assert "hire@orgb.example" not in client.get("/api/team").text
    assert client.get(f"/api/invites/{link['token']}").json()["programName"] == f"B Program {SECRET}"


def test_demo_mode_uses_the_demo_organization(anonymous, monkeypatch, org_b):
    # B's manager has a password and sorts first by id, which used to make them the demo user.
    monkeypatch.setattr(settings, "require_sign_in", False)
    data = anonymous.get("/api/cohort")
    assert data.status_code == 200
    assert data.json()["program"]["id"] == "prog-civic"
    assert SECRET not in data.text
    assert anonymous.patch("/api/notes/orgb-note", json={"body": "changed"}).status_code == 404


def test_only_the_demo_organization_can_reset_and_it_leaves_b_alone(client, session_factory, org_b):
    before = b_state(session_factory)
    b = sign_in("manager@orgb.example")
    assert b.post("/api/reset").status_code == 403
    assert client.post("/api/reset").status_code == 200
    assert b_state(session_factory) == before


def test_check_in_only_finds_people_in_the_events_cohort(anonymous, session_factory, org_b):
    with session_factory() as s:
        a_email = s.query(m.Person).filter(m.Person.organization_id == m.DEMO_ORG_ID).first().email
    # A's participant isn't found at B's event; B's own participant is (already marked present).
    assert anonymous.post("/api/checkin/chk-orgb", json={"email": a_email}).json()["status"] == "not_found"
    assert anonymous.post("/api/checkin/chk-orgb", json={"email": B_EMAIL}).json()["status"] == "already_checked_in"


def test_public_forms_save_into_their_own_organization(anonymous, session_factory, org_b):
    info = anonymous.get(f"/api/f/{B_FORM_TOKEN}")
    assert info.status_code == 200
    assert info.json()["programName"] == f"B Program {SECRET}"
    with session_factory() as s:
        a_email = s.query(m.Person).filter(m.Person.organization_id == m.DEMO_ORG_ID).first().email
    submit = {"values": {"orgb-rf-text": "From the form"}}
    assert anonymous.post(f"/api/f/{B_FORM_TOKEN}", json={**submit, "email": a_email}).json()["status"] == "not_found"
    assert anonymous.post(f"/api/f/{B_FORM_TOKEN}", json={**submit, "email": B_EMAIL}).json()["status"] == "saved"
    with session_factory() as s:
        saved = s.query(m.CustomRecord).filter(m.CustomRecord.type_id == "orgb-rt").all()
        assert {r.cohort_id for r in saved} == {"orgb-cohort"}
        assert len(saved) == 2


def test_same_email_in_two_organizations_stays_two_people(client, session_factory, org_b):
    """A importing someone B already has makes A its own record, so A's edits never reach B."""
    added = client.post("/api/participants", json={"rows": [{"name": "Bea in A", "email": B_EMAIL}]})
    assert added.status_code == 200 and added.json()["added"] == 1
    enrollment = next(
        e for e in added.json()["data"]["enrollments"]
        if next(p for p in added.json()["data"]["people"] if p["id"] == e["personId"])["email"] == B_EMAIL
    )
    assert client.put(
        f"/api/participants/{enrollment['id']}",
        json=draft(enrollment, name="Changed by A", email=B_EMAIL),
    ).status_code == 200
    with session_factory() as s:
        people = {p.organization_id: p.name for p in s.query(m.Person).filter(m.Person.email == B_EMAIL)}
    assert people == {m.DEMO_ORG_ID: "Changed by A", ORG_B: f"Bea {SECRET}"}


# ---- A's own data still works ----


def test_a_can_still_use_its_own_data(client, org_b):
    a = a_ids(client)
    enrollment_id = a["enrollment"]["id"]

    data = client.post("/api/notes", json={"subjectType": "participant", "subjectId": enrollment_id, "body": "Hi"})
    assert data.status_code == 200
    note = next(n for n in data.json()["notes"] if n["body"] == "Hi")
    assert client.patch(f"/api/notes/{note['id']}", json={"body": "Edited"}).status_code == 200
    assert client.delete(f"/api/notes/{note['id']}").status_code == 200

    assert client.post("/api/attendance/toggle", json={"eventId": a["event"], "enrollmentId": enrollment_id}).status_code == 200
    assert client.post(
        "/api/completions/toggle", json={"requirementId": a["requirement"], "subjectId": a["team"]}
    ).status_code == 200
    assert client.patch(f"/api/events/{a['event']}", json={"title": "Renamed event"}).status_code == 200
    assert client.patch(f"/api/partners/{a['partner']}", json={"ownerId": "user-admin"}).status_code == 200
    assert client.put(f"/api/teams/{a['team']}/owner", json={"ownerId": "user-admin"}).status_code == 200
    assert client.put(f"/api/projects/{a['project']}/partner", json={"partnerId": a["partner"]}).status_code == 200
    assert client.post("/api/partners", json={"name": "A New Partner", "ownerId": "user-admin"}).status_code == 200

    data = client.get("/api/cohort").json()
    assert next(e for e in data["events"] if e["id"] == a["event"])["title"] == "Renamed event"
    assert next(t for t in data["teams"] if t["id"] == a["team"])["ownerId"] == "user-admin"
    assert any(p["name"] == "A New Partner" for p in data["partners"])
