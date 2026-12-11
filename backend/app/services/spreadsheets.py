"""Reading the tables people already keep, whatever they're in, into plain rows.

Handles CSV and other text tables (any common separator, with or without a
byte-order mark, UTF-8 or Windows encoding), Excel workbooks (.xlsx, every
sheet, with dates read as dates), JSON exports (a list of objects, or
Airtable's {"records": [{"fields": ...}]}), and Google Sheets links.

Notion and Airtable export CSV, and copying a table from Google Sheets, Excel,
Notion, Airtable or Google Docs pastes as tab-separated text, so those all
arrive as text tables. Only the Python standard library is used.
"""

import csv
import datetime as dt
import io
import json
import re
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass, field
from xml.etree import ElementTree

from .actions import bad_request

MAX_BYTES = 10 * 1024 * 1024
MAX_ROWS = 5000
MAX_COLUMNS = 200
# Unzipped size allowed for a workbook, so a tiny file can't unpack into gigabytes.
MAX_UNZIPPED = 80 * 1024 * 1024


@dataclass
class Sheet:
    name: str
    headers: list[str]
    rows: list[list[str]] = field(default_factory=list)


# ---- Tidying a table ----


def _tidy(name: str, table: list[list[str]]) -> Sheet:
    """The header is the first row that spans most of the table: titles above
    it, like the table name Numbers puts there, are left out. Empty rows and
    columns go, blank headers get a name, repeated ones a number, and every
    row is as wide as the header."""
    table = [[(c or "").strip() for c in row] for row in table]
    table = [row for row in table if any(row)]
    if not table:
        return Sheet(name=name, headers=[])
    widest = max(sum(1 for c in row if c) for row in table[:50])
    if widest >= 3:
        start = next(i for i, row in enumerate(table) if sum(1 for c in row if c) * 2 >= widest)
        table = table[start:]
    width = min(max(len(r) for r in table), MAX_COLUMNS)
    table = [(row + [""] * width)[:width] for row in table]
    used = [i for i in range(width) if any(row[i] for row in table)]
    table = [[row[i] for i in used] for row in table]
    header, *rows = table
    headers: list[str] = []
    seen: dict[str, int] = {}
    for i, h in enumerate(header):
        h = h or f"Column {i + 1}"
        key = h.lower()
        seen[key] = seen.get(key, 0) + 1
        headers.append(h if seen[key] == 1 else f"{h} ({seen[key]})")
    if len(rows) > MAX_ROWS:
        raise bad_request(f"That's {len(rows):,} rows; import up to {MAX_ROWS:,} at a time.")
    return Sheet(name=name, headers=headers, rows=rows)


# ---- Text tables ----


def _decode(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-16"):
        try:
            text = data.decode(encoding)
            if encoding == "utf-16" and not data[:2] in (b"\xff\xfe", b"\xfe\xff"):
                continue
            return text
        except UnicodeDecodeError:
            continue
    return data.decode("cp1252", errors="replace")


def _separator(text: str) -> str:
    """The separator that splits the first lines most evenly: tabs (pasted),
    commas, semicolons (European Excel) or pipes."""
    lines = [line for line in text.splitlines() if line.strip()][:20]
    best, score = ",", -1.0
    for sep in ("\t", ",", ";", "|"):
        counts = [len(next(csv.reader([line], delimiter=sep))) for line in lines]
        if not counts or max(counts) < 2:
            continue
        # Many columns, the same number on most lines.
        common = max(set(counts), key=counts.count)
        s = common * counts.count(common) / len(counts)
        if s > score:
            best, score = sep, s
    return best


def read_text(name: str, text: str) -> Sheet:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return _tidy(name, list(csv.reader(io.StringIO(text), delimiter=_separator(text))))


# ---- JSON ----


def _cell(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, list):
        return "; ".join(_cell(v) for v in value)
    if isinstance(value, dict):
        # Linked records and attachments: their name, else the whole thing.
        for key in ("name", "title", "email", "url", "text"):
            if key in value:
                return _cell(value[key])
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def read_json(name: str, data: bytes) -> Sheet:
    try:
        parsed = json.loads(_decode(data))
    except ValueError:
        raise bad_request("That JSON file couldn't be read.")
    if isinstance(parsed, dict):
        parsed = parsed.get("records") or parsed.get("results") or parsed.get("data") or [parsed]
    if not isinstance(parsed, list) or not all(isinstance(r, dict) for r in parsed):
        raise bad_request("The JSON file needs a list of rows, like [{\"Name\": ...}, ...].")
    # Airtable keeps each row's columns under "fields"; Notion's API under "properties".
    rows = [r.get("fields") or r.get("properties") or r for r in parsed]
    headers: list[str] = []
    for row in rows:
        headers += [k for k in row if k not in headers]
    return _tidy(name, [headers] + [[_cell(row.get(h)) for h in headers] for row in rows])


# ---- Excel ----


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _xml(book: zipfile.ZipFile, path: str) -> ElementTree.Element | None:
    try:
        data = book.read(path)
    except KeyError:
        return None
    # Workbooks never need a DOCTYPE; refusing one rules out entity tricks.
    if b"<!DOCTYPE" in data[:2000].upper():
        raise bad_request("That workbook couldn't be read.")
    return ElementTree.fromstring(data)


BUILT_IN_DATES = set(range(14, 23)) | {45, 46, 47}


def _date_styles(book: zipfile.ZipFile) -> set[int]:
    """Which cell styles show numbers as dates: Excel stores dates as numbers."""
    styles = _xml(book, "xl/styles.xml")
    if styles is None:
        return set()
    custom = {}
    for el in styles.iter():
        if _local(el.tag) == "numFmt":
            code = re.sub(r'"[^"]*"|\[[^\]]*\]', "", el.get("formatCode", "")).lower()
            custom[int(el.get("numFmtId", 0))] = bool(re.search(r"[dy]|m{3,}", code))
    dates, index = set(), 0
    for el in styles.iter():
        if _local(el.tag) == "cellXfs":
            for xf in el:
                fmt = int(xf.get("numFmtId", 0))
                if fmt in BUILT_IN_DATES or custom.get(fmt):
                    dates.add(index)
                index += 1
            break
    return dates


def _column(ref: str) -> int:
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group():
        n = n * 26 + ord(ch) - 64
    return n - 1


def _excel_date(serial: float, base_1904: bool) -> str:
    start = dt.datetime(1904, 1, 1) if base_1904 else dt.datetime(1899, 12, 30)
    moment = start + dt.timedelta(days=serial, seconds=0.5)  # rounded to the second
    if serial < 1:  # a time on its own is stored as part of a day
        return moment.strftime("%H:%M")
    return moment.date().isoformat() if serial == int(serial) else moment.strftime("%Y-%m-%d %H:%M")


def _number(text: str) -> str:
    try:
        n = float(text)
    except ValueError:
        return text
    return str(int(n)) if n == int(n) and abs(n) < 1e15 else repr(n)


def read_xlsx(name: str, data: bytes) -> list[Sheet]:
    try:
        book = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise bad_request("That Excel file couldn't be read. Try saving it again, or as CSV.")
    if sum(i.file_size for i in book.infolist()) > MAX_UNZIPPED:
        raise bad_request("That workbook is too big to import.")
    workbook = _xml(book, "xl/workbook.xml")
    if workbook is None:
        raise bad_request("That doesn't look like an Excel workbook.")
    base_1904 = any(_local(el.tag) == "workbookPr" and el.get("date1904") in ("1", "true") for el in workbook.iter())
    rels = _xml(book, "xl/_rels/workbook.xml.rels")
    targets = {el.get("Id"): el.get("Target") for el in (rels.iter() if rels is not None else []) if el.get("Id")}
    shared: list[str] = []
    strings = _xml(book, "xl/sharedStrings.xml")
    if strings is not None:
        for si in strings:
            shared.append("".join(t.text or "" for t in si.iter() if _local(t.tag) == "t"))
    dates = _date_styles(book)

    sheets = []
    for el in workbook.iter():
        if _local(el.tag) != "sheet" or el.get("state") == "hidden":
            continue
        rid = next((v for k, v in el.attrib.items() if _local(k) == "id"), None)
        target = (targets.get(rid) or "").lstrip("/")
        path = target if target.startswith("xl/") else f"xl/{target}"
        sheet = _xml(book, path)
        if sheet is None:
            continue
        table: list[list[str]] = []
        for row in sheet.iter():
            if _local(row.tag) != "row":
                continue
            cells: dict[int, str] = {}
            for i, c in enumerate(x for x in row if _local(x.tag) == "c"):
                kind = c.get("t", "n")
                v = next((x.text or "" for x in c if _local(x.tag) == "v"), "")
                if kind == "s":
                    value = shared[int(v)] if v.isdigit() and int(v) < len(shared) else ""
                elif kind == "inlineStr":
                    value = "".join(t.text or "" for t in c.iter() if _local(t.tag) == "t")
                elif kind == "b":
                    value = "yes" if v == "1" else "no"
                elif kind in ("str", "e"):
                    value = v if kind == "str" else ""
                elif v and int(c.get("s", 0)) in dates:
                    value = _excel_date(float(v), base_1904)
                else:
                    value = _number(v) if v else ""
                ref = c.get("r")
                cells[_column(ref) if ref else i] = value
            if len(table) > MAX_ROWS + 50:
                break
            r = int(row.get("r", len(table) + 1)) - 1
            while len(table) < r:
                table.append([])
            width = max(cells, default=-1) + 1
            table.append([cells.get(i, "") for i in range(min(width, MAX_COLUMNS))])
        tidy = _tidy(el.get("name") or name, table)
        if tidy.headers:
            sheets.append(tidy)
    if not sheets:
        raise bad_request("That workbook has no filled-in sheets.")
    return sheets


# ---- Any file ----


def read_file(name: str, data: bytes) -> list[Sheet]:
    """Every table in a file, by its name and contents."""
    if not data:
        raise bad_request("That file is empty.")
    if len(data) > MAX_BYTES:
        raise bad_request("That file is too big; import up to 10 MB at a time.")
    ext = name.lower().rsplit(".", 1)[-1] if "." in name else ""
    if ext in ("xlsx", "xlsm") or (data[:2] == b"PK" and ext not in ("csv", "tsv", "txt", "json")):
        return read_xlsx(name, data)
    if ext == "xls":
        raise bad_request("Older .xls files can't be read. In Excel, choose File → Save As → .xlsx or CSV.")
    if ext in ("numbers", "ods"):
        raise bad_request("Export it as .xlsx or CSV first (File → Export To).")
    if ext == "json":
        return [read_json(name, data)]
    sheet = read_text(name, _decode(data))
    if not sheet.headers:
        raise bad_request("No table was found in that file.")
    return [sheet]


# ---- Google Sheets ----

GOOGLE_SHEET = re.compile(r"^https://docs\.google\.com/spreadsheets/d/(e/)?([A-Za-z0-9_-]+)")


def google_csv_url(url: str) -> str:
    """The CSV download of a Google Sheet's tab, from its normal link."""
    match = GOOGLE_SHEET.match(url.strip())
    if not match:
        raise bad_request("Paste the link of a Google Sheet, starting with https://docs.google.com/spreadsheets/.")
    published, key = match.groups()
    gid = re.search(r"[#&?]gid=(\d+)", url)
    tab = f"&gid={gid.group(1)}" if gid else ""
    if published:
        return f"https://docs.google.com/spreadsheets/d/e/{key}/pub?output=csv{tab}"
    return f"https://docs.google.com/spreadsheets/d/{key}/export?format=csv{tab}"


def _download(url: str) -> tuple[bytes, str]:
    request = urllib.request.Request(url, headers={"User-Agent": "ProgramOps-Import/1.0"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read(MAX_BYTES + 1), response.headers.get("Content-Type", "")


NOT_SHARED = (
    "That sheet couldn't be opened. In Google Sheets, choose Share → General access → "
    "“Anyone with the link” (Viewer), then try again."
)


def read_google_sheet(url: str) -> Sheet:
    """Only docs.google.com links are fetched, so this can't be pointed at anything else."""
    try:
        data, kind = _download(google_csv_url(url))
    except urllib.error.HTTPError:
        raise bad_request(NOT_SHARED)
    except (urllib.error.URLError, TimeoutError):
        raise bad_request("Google Sheets didn't answer. Check the connection and try again.")
    if "html" in kind.lower():
        raise bad_request(NOT_SHARED)
    if len(data) > MAX_BYTES:
        raise bad_request("That sheet is too big; import up to 10 MB at a time.")
    sheet = read_text("Google Sheet", _decode(data))
    if not sheet.headers:
        raise bad_request("That sheet is empty.")
    return sheet
