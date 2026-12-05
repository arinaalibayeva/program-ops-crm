"""Lists laid out the ways people really keep them: without a header row,
grouped with a team written once for all its members, or with merged cells.
The names and emails are made up."""

import io
import zipfile

import pytest

from app.services import spreadsheets
from app.services.spreadsheets import ReadOptions, read_file, read_text

# Copied from a sheet with a merged cell for each team: no header row, and the
# number, team and mentor on the first member's row only.
GROUPED = (
    "1\tRiver Team\tAda Lovelace\tada@example.edu\tMoss\n"
    "\t\tGrace Hopper\tgrace@example.edu\t\n"
    "\t\tAlan Turing\talan@example.edu\t\n"
    "\t\tKaty Ng\tkaty@example.edu\n"
    "2\tForest Team\tLin Wei\tlin@example.edu\tPark\n"
    "\t\tSam Roy\tsam@example.edu\t\n"
)
SHEET = "https://docs.google.com/spreadsheets/d/grouped/edit#gid=0"


def test_a_list_without_headers_keeps_its_first_row_and_names_its_columns():
    sheet = read_text("pasted.tsv", GROUPED)
    assert not sheet.has_header
    assert sheet.headers == ["Group number", "Group", "Name", "Email", "Column 5"]
    assert sheet.rows[0] == ["1", "River Team", "Ada Lovelace", "ada@example.edu", "Moss"]
    assert len(sheet.rows) == 6


def test_a_merged_group_copied_onto_every_row_is_still_a_group():
    text = GROUPED.replace("\t\tGrace", "1\tRiver Team\tGrace").replace("\t\tAlan", "1\tRiver Team\tAlan")
    text = text.replace("\t\tKaty", "1\tRiver Team\tKaty").replace("\t\tSam", "2\tForest Team\tSam")
    sheet = read_text("pasted.tsv", text)
    assert sheet.headers[:4] == ["Group number", "Group", "Name", "Email"]


def test_a_group_written_once_is_filled_in_for_each_member_and_no_further():
    sheet = read_text("pasted.tsv", GROUPED)
    assert sheet.filled == ["Group number", "Group", "Column 5"]
    assert [r[1] for r in sheet.rows] == ["River Team"] * 4 + ["Forest Team"] * 2
    assert [r[4] for r in sheet.rows] == ["Moss"] * 4 + ["Park"] * 2


def test_the_same_list_with_headers_and_a_team_missing_its_mentor():
    text = "Team\tStudent\tEmail\tMentor\n" + "\n".join([
        "River\tAda Lovelace\tada@example.edu\tMoss",
        "\tGrace Hopper\tgrace@example.edu\t",
        "Lake\tLin Wei\tlin@example.edu\t",
        "\tSam Roy\tsam@example.edu\t",
    ])
    sheet = read_text("pasted.tsv", text)
    assert sheet.has_header and sheet.headers == ["Team", "Student", "Email", "Mentor"]
    assert [r[0] for r in sheet.rows] == ["River", "River", "Lake", "Lake"]
    # A group's own blank stays blank: Lake's members don't get River's mentor.
    assert [r[3] for r in sheet.rows] == ["Moss", "Moss", "", ""]


@pytest.mark.parametrize("text", [
    # Some people just have no team yet: the same team comes back further down.
    "Name,Email,Team\nAda Lovelace,ada@example.edu,River\nGrace Hopper,grace@example.edu,\n"
    "Alan Turing,alan@example.edu,River\nLin Wei,lin@example.edu,",
    # An optional notes column, filled now and then.
    "Name,Email,Notes\nAda Lovelace,ada@example.edu,Vegan\nGrace Hopper,grace@example.edu,\n"
    "Alan Turing,alan@example.edu,Late\nLin Wei,lin@example.edu,",
])
def test_columns_that_are_just_sometimes_blank_stay_blank(text):
    sheet = read_text("list.csv", text)
    assert sheet.filled == []
    assert sheet.rows[1][2] == ""


@pytest.mark.parametrize("text, column, expected", [
    # A team column at the end, written once per team.
    ("Student\tEmail\tTeam\nAda Lovelace\tada@example.edu\tRiver\nGrace Hopper\tgrace@example.edu\t\n"
     "Lin Wei\tlin@example.edu\tLake\nSam Roy\tsam@example.edu\t", 2, ["River", "River", "Lake", "Lake"]),
    # Each team as a heading row above its members.
    ("Name\tEmail\nRiver\t\nAda Lovelace\tada@example.edu\nGrace Hopper\tgrace@example.edu\n"
     "Lake\t\nLin Wei\tlin@example.edu", 0, ["River", "River", "Lake"]),
])
def test_teams_written_once_anywhere(text, column, expected):
    sheet = read_text("pasted.tsv", text)
    assert [r[column] for r in sheet.rows] == expected


def test_a_mentor_given_to_some_people_isnt_passed_on():
    text = ("Name,Email,Mentor\nAda Lovelace,ada@example.edu,Moss\nGrace Hopper,grace@example.edu,\n"
            "Alan Turing,alan@example.edu,Park\nLin Wei,lin@example.edu,")
    assert [r[2] for r in read_text("list.csv", text).rows] == ["Moss", "", "Park", ""]


def test_names_with_emails_totals_and_text_lined_up_with_spaces():
    mail = read_text("p.tsv", "To\nAda Lovelace <ada@example.edu>\n\"Hopper, Grace\" <grace@example.edu>")
    assert mail.headers == ["To", "Email"] and mail.rows[1] == ["Hopper, Grace", "grace@example.edu"]
    totals = read_text("list.csv", "Name,Email\nAda Lovelace,ada@example.edu\nTotal: 1,")
    assert len(totals.rows) == 1
    pdf = read_text("p.tsv", "Ada Lovelace    ada@example.edu    River\nLin Wei    lin@example.edu    Lake")
    assert pdf.headers == ["Name", "Email", "Column 3"] and pdf.rows[1] == ["Lin Wei", "lin@example.edu", "Lake"]


def test_a_header_row_stays_a_header_row():
    sheet = read_text("list.csv", "Name,Email,Start date\nAda Lovelace,ada@example.edu,2026-09-07")
    assert sheet.has_header and sheet.headers == ["Name", "Email", "Start date"]


def test_reading_can_be_told_otherwise():
    first_row_is_headers = read_text("pasted.tsv", GROUPED, ReadOptions(header="yes"))
    assert first_row_is_headers.has_header and len(first_row_is_headers.rows) == 5
    not_filled = read_text("pasted.tsv", GROUPED, ReadOptions(fill=False))
    assert not_filled.filled == [] and not_filled.rows[1][1] == ""
    headed = read_text("list.csv", "Name,Email\nAda Lovelace,ada@example.edu", ReadOptions(header="no"))
    assert not headed.has_header and headed.rows[0] == ["Name", "Email"]


def xlsx(rows: list[list[str]], merges: list[str]) -> bytes:
    """A small workbook with inline strings and merged ranges."""
    def cell(r, c, v):
        return f'<c r="{chr(65 + c)}{r + 1}" t="inlineStr"><is><t>{v}</t></is></c>' if v else ""
    sheet_rows = "".join(f'<row r="{r + 1}">' + "".join(cell(r, c, v) for c, v in enumerate(row)) + "</row>"
                         for r, row in enumerate(rows))
    merge = "".join(f'<mergeCell ref="{m}"/>' for m in merges)
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    rel = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook {ns} {rel}><sheets><sheet name="Roster" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet {ns}><sheetData>{sheet_rows}</sheetData>'
                   f'<mergeCells count="{len(merges)}">{merge}</mergeCells></worksheet>')
    return out.getvalue()


def test_merged_cells_in_excel_count_for_every_row_they_cover():
    data = xlsx([
        ["Roster", "", ""],
        ["Team", "Student", "Email"],
        ["River", "Ada Lovelace", "ada@example.edu"],
        ["", "Grace Hopper", "grace@example.edu"],
        ["Lake", "Lin Wei", "lin@example.edu"],
    ], ["A1:C1", "A3:A4"])
    (sheet,) = read_file("roster.xlsx", data, ReadOptions(fill=False))
    assert sheet.headers == ["Team", "Student", "Email"]
    assert [r[0] for r in sheet.rows] == ["River", "River", "Lake"]


# ---- Through the import ----


def test_last_first_names_and_several_emails_in_a_cell(client):
    text = 'Name,Email\n"Lovelace, Ada","ada@example.edu; ada@home.example"\n"Hopper, Grace",grace@example.edu\n'
    sheet = client.post("/api/import/read?name=list.csv", content=text.encode()).json()["sheets"][0]
    body = {"headers": sheet["headers"], "rows": sheet["rows"], "columns": sheet["guesses"]["participants"]}
    rows = client.post("/api/import/preview", json=body).json()["rows"]
    assert [(r["title"], r["detail"]) for r in rows] == [("Ada Lovelace", "ada@example.edu"), ("Grace Hopper", "grace@example.edu")]
    assert rows[0]["notes"] == ["Also listed: ada@home.example"]


def test_a_row_per_team_with_numbered_member_columns(client):
    text = "Team,Member 1,Member 2\nRiver,Ada Lovelace,Grace Hopper\nLake,Lin Wei,\n"
    sheet = client.post("/api/import/read?name=teams.csv", content=text.encode()).json()["sheets"][0]
    assert sheet["kind"] == "teams" and sheet["guesses"]["teams"] == ["team_name", "member", "member"]


def test_a_grouped_paste_imports_everyone_into_their_team(client):
    sheet = client.post("/api/import/read?name=pasted.tsv", content=GROUPED.encode()).json()["sheets"][0]
    assert sheet["hasHeader"] is False and sheet["filled"] == ["Group number", "Group", "Column 5"]
    columns = sheet["guesses"]["participants"]
    assert columns[1:4] == ["team", "name", "email"]
    body = {"headers": sheet["headers"], "rows": sheet["rows"], "columns": columns}
    done = client.post("/api/import/run", json=body).json()
    assert done["added"] == 6
    data = done["data"]
    teams = {t["id"]: t["name"] for t in data["teams"]}
    people = {p["id"]: p["email"] for p in data["people"]}
    team_of = {people[e["personId"]]: teams.get(m["teamId"]) for e in data["enrollments"]
               for m in data["memberships"] if m["enrollmentId"] == e["id"]}
    assert team_of["katy@example.edu"] == "River Team" and team_of["sam@example.edu"] == "Forest Team"


def test_reading_choices_go_through_the_read_and_are_kept_for_syncing(client, monkeypatch):
    text = {"csv": "1,River Team,Ada Lovelace,ada@example.edu\n,,Grace Hopper,grace@example.edu\n"}
    monkeypatch.setattr(spreadsheets, "_download", lambda url: (text["csv"].encode(), "text/csv"))

    unfilled = client.post("/api/import/read?name=p.tsv&fill=false", content=GROUPED.encode()).json()["sheets"][0]
    assert unfilled["filled"] == [] and unfilled["rows"][1][1] == ""
    as_headers = client.post("/api/import/sheet", json={"url": SHEET, "read": {"header": "yes"}}).json()["sheets"][0]
    assert as_headers["hasHeader"] and len(as_headers["rows"]) == 1

    sheet = client.post("/api/import/sheet", json={"url": SHEET, "read": {"header": "no"}}).json()["sheets"][0]
    body = {"headers": sheet["headers"], "rows": sheet["rows"], "columns": sheet["guesses"]["participants"],
            "syncUrl": SHEET, "syncName": "Teams", "read": {"header": "no", "fill": True}}
    assert client.post("/api/import/run", json=body).json()["added"] == 2
    [source] = client.get("/api/import/sources").json()

    text["csv"] += ",,Alan Turing,alan@example.edu\n"
    synced = client.post(f"/api/import/sources/{source['id']}/sync").json()
    # Read the same way as before: no new columns, and the new member lands in the team.
    assert (synced["added"], synced["unchanged"], synced["newColumns"]) == (1, 2, [])
