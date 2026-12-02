"""Importing participants from the lists people already keep."""

import io
import json
import zipfile

import pytest

from app.services import spreadsheets
from app.services.import_values import _date, date_order, infer_type

V = {"Content-Type": "application/octet-stream"}


def read(client, name: str, data: bytes):
    return client.post(f"/api/import/read?name={name}", content=data, headers=V)


def xlsx(rows: list[list], date_cells: set[tuple[int, int]] = frozenset()) -> bytes:
    """A small workbook like Excel writes: shared strings, numbers and a date style."""
    strings: list[str] = []
    sheet_rows = []
    for r, row in enumerate(rows, start=1):
        cells = []
        for c, value in enumerate(row):
            ref = f"{chr(65 + c)}{r}"
            if isinstance(value, str):
                strings.append(value)
                cells.append(f'<c r="{ref}" t="s"><v>{len(strings) - 1}</v></c>')
            elif value is not None:
                style = ' s="1"' if (r, c) in date_cells else ""
                cells.append(f'<c r="{ref}"{style}><v>{value}</v></c>')
        sheet_rows.append(f'<row r="{r}">{"".join(cells)}</row>')
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    rel = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook {ns} {rel}><sheets><sheet name="Roster" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/sharedStrings.xml", f"<sst {ns}>" + "".join(f"<si><t>{s}</t></si>" for s in strings) + "</sst>")
        z.writestr("xl/styles.xml", f'<styleSheet {ns}><cellXfs><xf numFmtId="0"/><xf numFmtId="14"/></cellXfs></styleSheet>')
        z.writestr("xl/worksheets/sheet1.xml", f"<worksheet {ns}><sheetData>{''.join(sheet_rows)}</sheetData></worksheet>")
    return out.getvalue()


MESSY = (
    "﻿First Name;Last Name;Email Address;Group;Start Date;Major;Paid;Record ID\n"
    "Ada;Lovelace;ada@example.edu;Harbor;03/14/2026;Math;yes;rec1\n"
    "Grace;Hopper;grace@example.edu;Kestrel;03/15/2026;CS;no;rec2\n"
    "Alan;Turing;alan@example.edu;Harbor;03/16/2026;Math;yes;rec3\n"
    "Katherine;Johnson;kj@example.edu;New Team;03/17/2026;Physics;yes;rec4\n"
).encode()


# ---- Reading files ----


def test_a_semicolon_csv_with_a_bom_and_its_own_headers(client):
    sheet = read(client, "roster.csv", MESSY).json()["sheets"][0]
    assert sheet["headers"][0] == "First Name" and len(sheet["rows"]) == 4
    assert sheet["kind"] == "participants"
    assert sheet["guesses"]["participants"] == ["first_name", "last_name", "email", "team", "new:date", "new:select", "new:checkbox", "skip"]


def test_pasted_tab_separated_text(client):
    pasted = "Name\tEmail\tCity\nAda L\tada@x.edu\tParis\n".encode()
    sheet = read(client, "pasted.tsv", pasted).json()["sheets"][0]
    assert sheet["guesses"]["participants"] == ["name", "email", "new:text"]


def test_an_excel_workbook_with_dates(client):
    data = xlsx([["Full name", "E-mail", "Joined", "Score"], ["Ada L", "ada@x.edu", 46096, 9.5]], {(2, 2)})
    sheet = read(client, "roster.xlsx", data).json()["sheets"][0]
    assert sheet["name"] == "Roster"
    assert sheet["rows"] == [["Ada L", "ada@x.edu", "2026-03-15", "9.5"]]
    assert sheet["guesses"]["participants"][:2] == ["name", "email"]


def test_an_airtable_json_export(client):
    data = json.dumps({"records": [{"id": "rec1", "fields": {"Name": "Ada L", "Email": "ada@x.edu", "Tags": ["a", "b"]}}]})
    sheet = read(client, "export.json", data.encode()).json()["sheets"][0]
    assert sheet["headers"] == ["Name", "Email", "Tags"] and sheet["rows"] == [["Ada L", "ada@x.edu", "a; b"]]


def test_files_that_cant_be_read_say_what_to_do(client):
    assert "Save As" in read(client, "old.xls", b"\xd0\xcf\x11\xe0").json()["detail"]
    assert read(client, "empty.csv", b"").status_code == 400
    assert read(client, "bad.xlsx", b"PK not really").status_code == 400


def test_reading_saves_nothing(client):
    before = client.get("/api/cohort").json()["version"]
    read(client, "roster.csv", MESSY)
    assert client.get("/api/cohort").json()["version"] == before


# ---- Values ----


def test_dates_in_many_spellings():
    assert _date("2026-03-04", "mdy") == "2026-03-04"
    assert _date("03/04/2026", "mdy") == "2026-03-04"
    assert _date("03/04/2026", "dmy") == "2026-04-03"
    assert _date("October 5, 2026", "mdy") == "2026-10-05"
    assert _date("5 Oct 2026", "mdy") == "2026-10-05"
    assert _date("March 3rd, 2026", "mdy") == "2026-03-03"
    assert date_order(["03/04/2026", "25/04/2026"], "mdy") == "dmy"


def test_new_field_types_come_from_the_values():
    assert infer_type(["1", "2,500", "3"]) == ("number", None)
    assert infer_type(["yes", "no", "x", ""]) == ("checkbox", None)
    assert infer_type(["A", "B", "A", "B", "A"]) == ("select", ["A", "B"])
    assert infer_type(["a; b", "b", "c; a", "a"]) == ("multi_select", ["a", "b", "c"])
    assert infer_type(["https://x.org", "https://y.org"]) == ("url", None)


# ---- Preview and import ----


def request_for(client, data=MESSY, name="roster.csv", **extra):
    sheet = read(client, name, data).json()["sheets"][0]
    return {"headers": sheet["headers"], "rows": sheet["rows"], "columns": sheet["guesses"]["participants"], **extra}


def test_the_preview_shows_what_will_happen(client):
    body = request_for(client)
    body["rows"].append(["Ada", "Again", "ADA@example.edu", "", "", "", "", ""])
    body["rows"].append(["No", "Email", "", "", "", "", "", ""])
    body["rows"].append(["", "", "", "", "", "", "", ""])
    p = client.post("/api/import/preview", json=body).json()
    assert (p["added"], p["skipped"]) == (5, 2)
    assert p["rows"][4]["problem"] == "Same email as row 2" and p["rows"][6]["problem"] == "Empty row"
    # Without an email someone is still added, with a note.
    assert p["rows"][5]["action"] == "add" and "can't check in by email" in p["rows"][5]["notes"][0]
    assert p["rows"][0]["title"] == "Ada Lovelace" and p["rows"][0]["values"]["Start Date"] == "2026-03-14"
    assert {f["label"]: f["type"] for f in p["newFields"]} == {"Start Date": "date", "Major": "select", "Paid": "checkbox"}
    assert any("New team" in n for n in p["rows"][3]["notes"])


def test_importing_adds_people_fields_and_teams(client):
    result = client.post("/api/import/run", json=request_for(client)).json()
    assert (result["added"], result["updated"]) == (4, 0)
    data = result["data"]
    major = next(f for f in data["fields"] if f["label"] == "Major")
    assert major["type"] == "select" and set(major["options"]) == {"Math", "CS", "Physics"}
    ada = next(p for p in data["people"] if p["email"] == "ada@example.edu")
    enrollment = next(e for e in data["enrollments"] if e["personId"] == ada["id"])
    assert enrollment["fields"][major["id"]] == "Math"
    assert any(t["name"] == "New Team" for t in data["teams"])


def test_importing_again_updates_instead_of_duplicating(client):
    client.post("/api/import/run", json=request_for(client))
    changed = MESSY.replace(b"Grace;Hopper;grace@example.edu;Kestrel;03/15/2026;CS", b"Grace;Hopper;grace@example.edu;Harbor;03/15/2026;")
    body = request_for(client, changed)
    preview = client.post("/api/import/preview", json=body).json()
    assert (preview["added"], preview["updated"], preview["unchanged"]) == (0, 1, 3)
    grace = next(r for r in preview["rows"] if r.get("detail") == "grace@example.edu")
    assert any("Kestrel → Harbor" in n for n in grace["notes"])
    result = client.post("/api/import/run", json=body).json()
    data = result["data"]
    # An empty cell (Major) didn't erase Grace's major.
    major = next(f for f in data["fields"] if f["label"] == "Major")
    assert len([f for f in data["fields"] if f["label"] == "Major"]) == 1
    person = next(p for p in data["people"] if p["email"] == "grace@example.edu")
    enrollment = next(e for e in data["enrollments"] if e["personId"] == person["id"])
    assert enrollment["fields"][major["id"]] == "CS"


def test_people_already_here_can_be_left_alone(client):
    client.post("/api/import/run", json=request_for(client))
    p = client.post("/api/import/preview", json=request_for(client, update=False)).json()
    assert p["skipped"] == 4 and p["rows"][0]["problem"] == "Already in this cohort"


def test_a_name_column_is_needed(client):
    body = request_for(client)
    body["columns"] = ["skip"] * len(body["headers"])
    assert client.post("/api/import/preview", json=body).status_code == 400


# ---- Google Sheets ----


SHEET = "https://docs.google.com/spreadsheets/d/abc123/edit#gid=7"


@pytest.fixture
def google(monkeypatch):
    sheet = {"text": MESSY.decode("utf-8-sig").replace(";", ","), "kind": "text/csv"}
    calls = []

    def download(url):
        calls.append(url)
        return sheet["text"].encode(), sheet["kind"]

    monkeypatch.setattr(spreadsheets, "_download", download)
    return sheet, calls


def test_a_google_sheet_link_is_read(client, google):
    _, calls = google
    sheet = client.post("/api/import/sheet", json={"url": SHEET}).json()["sheets"][0]
    assert len(sheet["rows"]) == 4
    assert calls == ["https://docs.google.com/spreadsheets/d/abc123/export?format=csv&gid=7"]


def test_only_google_sheets_links_are_fetched(client, google):
    assert client.post("/api/import/sheet", json={"url": "http://localhost:8010/api/me"}).status_code == 400
    assert google[1] == []


def test_a_private_sheet_says_how_to_share_it(client, google):
    google[0]["kind"] = "text/html"
    assert "Anyone with the link" in client.post("/api/import/sheet", json={"url": SHEET}).json()["detail"]


def test_a_synced_sheet_picks_up_changes(client, google):
    sheet, _ = google
    read_ = client.post("/api/import/sheet", json={"url": SHEET}).json()["sheets"][0]
    body = {"headers": read_["headers"], "rows": read_["rows"], "columns": read_["guesses"]["participants"], "syncUrl": SHEET, "syncName": "Roster"}
    first = client.post("/api/import/run", json=body).json()
    assert first["added"] == 4 and first["source"]["name"] == "Roster"
    [source] = client.get("/api/import/sources").json()

    # Someone adds a person and a column in the sheet.
    sheet["text"] = sheet["text"].replace("Record ID\n", "Record ID,Phone\n") + "Mary,Jackson,mary@example.edu,Kestrel,03/18/2026,Math,yes,rec5,555\n"
    synced = client.post(f"/api/import/sources/{source['id']}/sync").json()
    assert (synced["added"], synced["unchanged"]) == (1, 4)
    assert synced["newColumns"] == ["Phone"]
    assert any(p["email"] == "mary@example.edu" for p in synced["data"]["people"])

    assert client.delete(f"/api/import/sources/{source['id']}").status_code == 204
    assert client.get("/api/import/sources").json() == []
