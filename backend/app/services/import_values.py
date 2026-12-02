"""Reading imported values, shared by every kind of import: yes/no, numbers,
dates in any common spelling, choices, and guessing a new field's type from
a column. Also the row and plan every importer fills in."""

import datetime as dt
import re
import unicodedata
from dataclasses import dataclass, field
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from .. import schemas as s
from .actions import organization_of

FIELD_TYPES = ("text", "long_text", "number", "date", "select", "multi_select", "checkbox", "url")
BUILT_IN = ("name", "first_name", "last_name", "email", "team", "skip")

YES = {"yes", "y", "true", "1", "x", "✓", "✔", "checked", "done"}
NO = {"no", "n", "false", "0", "", "unchecked", "-"}


def _plain(text: str) -> str:
    """A header as plain words: "Prénom" → "prenom", "E-Mail" → "e mail"."""
    folded = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", folded).strip()


SYNONYMS = {
    "email": ["email", "e mail", "email address", "e mail address", "mail", "student email", "school email",
              "work email", "contact email", "personal email", "university email",
              # in German, French, Spanish, Portuguese and Dutch lists
              "courriel", "adresse email", "correo", "correo electronico", "email adres"],
    "first_name": ["first name", "firstname", "first", "given name", "forename",
                   "vorname", "prenom", "nombre", "nome", "primeiro nome", "voornaam"],
    "last_name": ["last name", "lastname", "last", "surname", "family name",
                  "nachname", "familienname", "nom", "nom de famille", "apellido", "apellidos", "sobrenome",
                  "achternaam"],
    "name": ["name", "full name", "fullname", "participant", "participant name", "student", "student name",
             "fellow", "fellow name", "person", "contact", "contact name", "applicant", "applicant name",
             "member", "member name", "intern", "intern name", "volunteer", "volunteer name", "attendee"],
    "team": ["team", "team name", "group", "group name", "squad", "pod", "project team",
             "gruppe", "equipe", "equipo", "groupe", "grupo"],
}
# Bookkeeping columns that Airtable and Notion add to their exports.
NOISE = {"created time", "created", "last edited time", "last modified", "created by", "last edited by",
         "record id", "id", "airtable id", "notion id", "all day event", "private"}
# Columns that name a project, which is a team when there's no team column.
PROJECT_WORDS = ["project", "project name", "project title", "project names"]


# ---- Reading values ----


def _date(text: str, order: str) -> str | None:
    text = text.strip()
    iso = re.match(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?:[ T].*)?$", text)
    try:
        if iso:
            y, mo, d = map(int, iso.groups())
            return dt.date(y, mo, d).isoformat()
        nums = re.match(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{2}|\d{4})(?:\s.*)?$", text)
        if nums:
            a, b, y = map(int, nums.groups())
            y = y + 2000 if y < 100 else y
            mo, d = (a, b) if order == "mdy" else (b, a)
            return dt.date(y, mo, d).isoformat()
    except ValueError:
        return None
    clean = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", text).replace(",", "")
    clean = re.sub(r"\s+\d{1,2}:\d{2}.*$", "", clean).strip()
    for fmt in ("%b %d %Y", "%B %d %Y", "%d %b %Y", "%d %B %Y", "%A %B %d %Y", "%a %b %d %Y", "%d-%b-%Y", "%d-%b-%y"):
        try:
            return dt.datetime.strptime(clean, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def date_order(values: list[str], default: str) -> str:
    """Whether a column writes 03/04 as month/day or day/month, from its values."""
    for v in values:
        match = re.match(r"^\s*(\d{1,2})[-/.](\d{1,2})[-/.]\d{2,4}", v)
        if match:
            a, b = map(int, match.groups())
            if a > 12:
                return "dmy"
            if b > 12:
                return "mdy"
    return default


def _number(text: str) -> float | int | None:
    t = text.strip().replace(",", "").replace(" ", "")
    t = re.sub(r"^[$€£]", "", t)
    try:
        n = float(t.rstrip("%"))
    except ValueError:
        return None
    return int(n) if n == int(n) and "." not in t else n


def _split(text: str) -> list[str]:
    """Choices in one cell: Airtable writes "Design,Research", Notion "Design, Research"."""
    return [p.strip() for p in re.split(r"[;\n,]", text) if p.strip()]


def _option(options: list[str], text: str) -> str | None:
    return next((o for o in options if o.lower() == text.lower()), None)


def read_value(f, text: str, order: str, new_options: dict[str, list[str]]) -> tuple[object, str | None]:
    """A cell as the field's type: (value, problem). A choice that isn't one
    yet is added to the field's choices (collected in new_options)."""
    text = (text or "").strip()
    if f.type == "checkbox":
        low = text.lower()
        if low in YES:
            return True, None
        if low in NO:
            return False, None
        return None, f"“{text}” isn't yes or no for {f.label}"
    if not text:
        return None, None
    if f.type == "number":
        n = _number(text)
        return (n, None) if n is not None else (None, f"“{text}” isn't a number for {f.label}")
    if f.type == "date":
        d = _date(text, order)
        return (d, None) if d else (None, f"“{text}” isn't a date for {f.label}")
    if f.type in ("select", "multi_select"):
        known = list(f.options or []) + new_options.setdefault(f.id, [])
        parts = _split(text) if f.type == "multi_select" else [text]
        values = []
        for part in parts:
            option = _option(known, part)
            if option is None:
                new_options[f.id].append(part)
                known.append(part)
                option = part
            if option not in values:
                values.append(option)
        return (values if f.type == "multi_select" else values[0]), None
    if f.type == "url" and not re.match(r"^https?://", text):
        return f"https://{text}" if "." in text and " " not in text else text, None
    return text, None


# Columns people write sentences in, whatever is in them so far.
FREE_TEXT = {"notes", "note", "comments", "comment", "description", "bio", "about", "remarks", "feedback"}


def infer_type(values: list[str], header: str = "") -> tuple[str, list[str] | None]:
    """A new field's type, and its choices, from what's in the column."""
    filled = [v.strip() for v in values if v.strip()]
    if _plain(header) in FREE_TEXT:
        return "long_text", None
    if not filled:
        return "text", None
    lows = {v.lower() for v in filled}
    if lows <= YES | NO and lows & YES:
        return "checkbox", None
    if all(_number(v) is not None for v in filled):
        return "number", None
    if all(_date(v, "mdy") or _date(v, "dmy") for v in filled):
        return "date", None
    if all(re.match(r"^https?://\S+$", v) for v in filled):
        return "url", None
    if any("\n" in v for v in filled) or sum(map(len, filled)) / len(filled) > 60:
        return "long_text", None
    many = [v for v in filled if ";" in v]
    if not many:
        # Separated by commas, as Notion and Airtable export several choices:
        # only when a choice on its own somewhere is also one of several
        # elsewhere, so "Oslo, Norway" stays text.
        pieces = [[x.strip().lower() for x in v.split(",") if x.strip()] for v in filled]
        alone = {p[0] for p in pieces if len(p) == 1}
        among = {x for p in pieces if len(p) > 1 for x in p}
        if alone & among and all(len(x) <= 30 for p in pieces for x in p):
            many = [v for v in filled if "," in v]
    if len(filled) >= 4 and len(many) >= max(1, len(filled) // 4):
        items = list(dict.fromkeys(p for v in filled for p in _split(v)))
        if len(items) <= 25:
            return "multi_select", items
    distinct = list(dict.fromkeys(filled))
    if len(filled) >= 4 and len(distinct) <= 12 and len(distinct) <= 0.75 * len(filled) and max(map(len, distinct)) <= 40:
        return "select", distinct
    return "text", None


def _show(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, list):
        return ", ".join(map(str, value))
    return str(value)


def setup_of(session: Session, cohort: m.Cohort) -> s.Setup:
    organization = session.get(m.Organization, organization_of(session, cohort))
    return s.Setup.model_validate(organization.setup or {})


def fields_of(session: Session, cohort: m.Cohort) -> list[m.FieldDefinition]:
    return session.scalars(
        select(m.FieldDefinition)
        .where(m.FieldDefinition.program_id == cohort.program_id, m.FieldDefinition.archived.is_(False))
        .order_by(m.FieldDefinition.position)
    ).all()


def same_name(a: str, b: str) -> bool:
    return " ".join(a.lower().split()) == " ".join(b.lower().split())


def key(text: str) -> str:
    return " ".join(text.lower().split())


def split_list(text: str) -> list[str]:
    """Names or emails in one cell: split on semicolons and new lines, and on
    commas when every part looks like a name or an email ("Ada L, Grace H")."""
    parts = [p.strip() for p in re.split(r"[;\n]", text) if p.strip()]
    if len(parts) == 1 and "," in parts[0]:
        pieces = [p.strip() for p in parts[0].split(",") if p.strip()]
        if len(pieces) > 1 and all(" " in p or "@" in p for p in pieces):
            parts = pieces
    return parts


def date_orders_for(headers: list[str], rows: list[list[str]], date_columns: list[int], default: str,
                    chosen: dict[str, str]) -> dict[str, str]:
    """How each date column writes dates: as chosen, else guessed from its values."""
    return {
        headers[i]: chosen.get(headers[i]) or date_order([r[i] for r in rows], default) for i in date_columns
    }


@dataclass
class Row:
    line: int
    title: str
    detail: str | None = None
    team: str | None = None
    values: dict[str, object] = field(default_factory=dict)
    shown: dict[str, str] = field(default_factory=dict)
    action: str = "add"
    problem: str | None = None
    notes: list[str] = field(default_factory=list)
    # Whatever the importer needs to carry from planning to running.
    data: dict = field(default_factory=dict)


@dataclass
class Plan:
    rows: list[Row]
    columns: list[str]
    date_orders: dict[str, str]
    new_fields: dict[int, SimpleNamespace] = field(default_factory=dict)
    new_options: dict[str, list[str]] = field(default_factory=dict)


def skip(row: Row, problem: str) -> None:
    row.action, row.problem = "skip", problem


def width(rows: list[list[str]], n: int) -> list[list[str]]:
    return [(r + [""] * n)[:n] for r in rows]
