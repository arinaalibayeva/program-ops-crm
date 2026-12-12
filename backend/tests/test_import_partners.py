"""Importing partners: a row per contact or per organization, stages, staff,
contacts and the teams that work with them."""

from tests.test_import_kinds import body, preview, read, run

# Kept the usual way: a row per contact, the organization repeated.
CONTACTS = """Organization,Website,Stage,Staff,Contact name,Title,Email,Phone,Team
River Trust,rivertrust.org,Signed,Test Admin,Ana Ruiz,Director,ana@rivertrust.org,555-0100,Harbor
River Trust,,,,Ben Ode,Volunteer lead,ben@rivertrust.org,,
Hill Garden,https://hillgarden.org,lead,,Cy Park,,not-an-email,,Nowhere Team
"""


def test_a_partner_list_is_recognised(client):
    sheet = read(client, CONTACTS)
    assert sheet["kind"] == "partners"
    assert sheet["guesses"]["partners"] == [
        "partner_name", "website", "stage", "owner", "contact_name", "contact_title", "contact_email",
        "contact_phone", "team",
    ]


def test_rows_for_one_organization_become_one_partner_with_its_contacts(client):
    b = body(read(client, CONTACTS), "partners")
    p = preview(client, b)
    rows = [r for r in p["rows"] if r["action"] != "skip"]
    assert [r["title"] for r in rows] == ["River Trust", "Hill Garden"]
    river = rows[0]
    assert river["detail"] == "2 contacts"
    notes = " | ".join(river["notes"])
    assert "Stage: Confirmed" in notes and "New contacts: Ana Ruiz, Ben Ode" in notes and "Harbor" in notes
    hill = " | ".join(rows[1]["notes"])
    assert "“not-an-email” isn't an email address" in hill and "No team “Nowhere Team” here" in hill

    data = run(client, b)["data"]
    partner = next(x for x in data["partners"] if x["name"] == "River Trust")
    assert partner["website"] == "https://rivertrust.org"
    assert partner["stage"] == "confirmed" and partner["ownerId"] == "user-admin"
    assert {c["name"] for c in partner["contacts"]} == {"Ana Ruiz", "Ben Ode"}
    ana = next(c for c in partner["contacts"] if c["name"] == "Ana Ruiz")
    assert (ana["title"], ana["email"], ana["phone"]) == ("Director", "ana@rivertrust.org", "555-0100")
    harbor = next(t for t in data["teams"] if t["name"] == "Harbor")
    project = next(x for x in data["projects"] if x["id"] == harbor["projectId"])
    assert project["partnerId"] == partner["id"]
    hill = next(x for x in data["partners"] if x["name"] == "Hill Garden")
    assert hill["stage"] == "prospect"
    # The contact without a valid email is kept, by name.
    assert [c["name"] for c in hill["contacts"]] == ["Cy Park"] and "email" not in hill["contacts"][0]


def test_importing_again_adds_nothing_twice(client):
    run(client, body(read(client, CONTACTS), "partners"))
    again = preview(client, body(read(client, CONTACTS), "partners"))
    assert again["added"] == 0 and again["unchanged"] == 2


def test_partners_already_here_are_updated_not_doubled(client):
    data = client.get("/api/cohort").json()
    existing = data["partners"][0]
    sheet = read(client, f"Partner,Stage,Contact,Email\n{existing['name']},Wrapping up,New Person,new@x.org\n")
    assert sheet["kind"] == "partners"
    p = preview(client, body(sheet, "partners"))
    assert p["updated"] == 1 and p["added"] == 0
    after = run(client, body(sheet, "partners"))["data"]
    partner = next(x for x in after["partners"] if x["id"] == existing["id"])
    assert partner["stage"] == "wrapping_up"
    assert len([x for x in after["partners"] if x["name"] == existing["name"]]) == 1
    assert "New Person" in {c["name"] for c in partner["contacts"]}
    # A stage changed by import is on the partner's timeline, like one changed by hand.
    assert any(a["subjectId"] == existing["id"] and a["kind"] == "stage" for a in after["activities"])


def test_without_update_partners_already_here_are_skipped(client):
    name = client.get("/api/cohort").json()["partners"][0]["name"]
    p = preview(client, body(read(client, f"Partner,Website\n{name},example.org\n"), "partners", update=False))
    assert p["skipped"] == 1


def test_a_partner_list_needs_the_name_column(client):
    sheet = read(client, CONTACTS)
    b = body(sheet, "partners")
    b["columns"] = ["skip" if c == "partner_name" else c for c in b["columns"]]
    assert client.post("/api/import/preview", json=b).status_code == 400


def test_unknown_stage_and_staff_are_noted(client):
    p = preview(client, body(read(client, "Partner,Stage,Owner\nDelta Co,Maybe someday,Nobody Here\n"), "partners"))
    notes = " | ".join(p["rows"][0]["notes"])
    assert "“Maybe someday” isn't a stage" in notes and "No staff member “Nobody Here”" in notes


def test_people_with_a_company_column_stay_people(client):
    sheet = read(client, "Name,Email,Company\nAda L,ada@x.edu,Acme\n")
    assert sheet["kind"] == "participants"


def test_a_team_list_with_its_partner_stays_teams(client):
    sheet = read(client, "Team,Members,Partner\nOtters,Ada L; Grace H,City Water\n")
    assert sheet["kind"] == "teams"


def test_a_partner_list_can_be_kept_in_sync(client, monkeypatch):
    """Remembered like other synced sheets, with partners as its kind."""
    from app.services import spreadsheets

    sheet_text = {"text": CONTACTS}
    monkeypatch.setattr(spreadsheets, "_download", lambda url: (sheet_text["text"].encode(), "text/csv"))
    url = "https://docs.google.com/spreadsheets/d/partners1/edit"
    sheet = client.post("/api/import/sheet", json={"url": url}).json()["sheets"][0]
    assert sheet["kind"] == "partners"
    run(client, {**body(sheet, "partners"), "syncUrl": url, "syncName": "Partners"})
    [source] = client.get("/api/import/sources").json()
    assert source["kind"] == "partners"

    sheet_text["text"] += "Bay Arts,bayarts.org,active,,Dee Lane,,dee@bayarts.org,,\n"
    r = client.post(f"/api/import/sources/{source['id']}/sync")
    assert r.status_code == 200, r.text
    assert "Bay Arts" in {x["name"] for x in client.get("/api/cohort").json()["partners"]}
