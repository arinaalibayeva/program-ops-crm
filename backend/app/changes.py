"""Saving a change: small replies, and no silent overwrites.

Each cohort has a version that goes up with every saved change. The browser
sends the version it's showing (the X-Cohort-Version header). When a change
is saved:

* Reply: if the browser was up to date, it gets only what changed (a patch)
  instead of the whole cohort. Otherwise, or if the patch wouldn't be smaller,
  it gets the whole cohort, which also catches it up.
* Conflicts: if someone else changed the same thing (the same team, event,
  attendance mark...) after the version the browser was showing, the change is
  refused with 409, so nobody saves over an edit they never saw. Changes to
  different things never conflict.

What changed is found by comparing the cohort as the browser would see it
before and after the change, so every route gets this without its own code.
The "before" is taken when a write request starts (see main.cohort_dep).
"""

import json
from dataclasses import dataclass
from typing import Any

from fastapi import HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from . import models as m

VERSION_HEADER = "x-cohort-version"
# Change records kept per cohort; older ones only matter to a browser that's
# been open through this many changes, and it then just gets the whole cohort.
KEEP_VERSIONS = 500
# A patch must be at most this share of the whole cohort to be worth sending.
WORTH_IT = 0.8
# Sent with the reply itself, or changing by themselves; never a clash.
NOT_TOUCHED = {"version", "today", "statuses"}


@dataclass
class Before:
    """The cohort as it was when a write request started."""

    cohort_id: str
    version: int
    data: dict
    client_version: int | None
    user_id: str | None


def dumped(data: Any) -> dict:
    """The cohort exactly as the API sends it."""
    return data.model_dump(mode="json", by_alias=True, exclude_none=True)


def _canonical(row: Any) -> str:
    return json.dumps(row, sort_keys=True, separators=(",", ":"))


def _has_ids(rows: list) -> bool:
    return all(isinstance(r, dict) and "id" in r for r in rows)


def _map_patch(old: dict, new: dict) -> dict | None:
    """Changed and removed entries of a map, like statuses by participant."""
    set_ = {k: v for k, v in new.items() if old.get(k) != v}
    remove = [k for k in old if k not in new]
    if not set_ and not remove:
        return None
    return {"set": set_, "remove": remove} if remove else {"set": set_}


def diff(old: dict, new: dict) -> tuple[dict, set[str]]:
    """The patch from `old` to `new`, and the keys of the things it touched,
    like "teams:team-3". Statuses follow from the data, so they're sent but
    never count as touched."""
    patch: dict[str, Any] = {}
    touched: set[str] = set()
    for key in old.keys() | new.keys():
        a, b = old.get(key), new.get(key)
        if a == b or key == "version":
            continue
        if key == "statuses" and isinstance(a, dict) and isinstance(b, dict):
            parts = {}
            for part in a.keys() | b.keys():
                p = _map_patch(a.get(part) or {}, b.get(part) or {})
                if p:
                    parts[part] = p
            patch[key] = {"statuses": parts}
            continue
        if isinstance(a, list) and isinstance(b, list) and _has_ids(a) and _has_ids(b):
            # Rows with ids: the new or changed ones, the removed ids, and the
            # order only when it isn't just "kept rows, then new ones".
            before = {r["id"]: r for r in a}
            after_ids = [r["id"] for r in b]
            upsert = [r for r in b if before.get(r["id"]) != r]
            remove = [i for i in before if i not in set(after_ids)]
            expected = [i for i in before if i not in remove] + [r["id"] for r in upsert if r["id"] not in before]
            p: dict[str, Any] = {"upsert": upsert}
            if remove:
                p["remove"] = remove
            if after_ids != expected:
                p["order"] = after_ids
            patch[key] = {"rows": p}
            touched |= {f"{key}:{r['id']}" for r in upsert} | {f"{key}:{i}" for i in remove}
            continue
        if isinstance(a, list) and isinstance(b, list):
            # Rows without ids, like attendance marks: matched whole.
            old_rows = {_canonical(r) for r in a}
            new_rows = {_canonical(r) for r in b}
            added = [r for r in b if _canonical(r) not in old_rows]
            dropped = [r for r in a if _canonical(r) not in new_rows]
            patch[key] = {"marks": {"add": added, "drop": dropped}}
            touched |= {f"{key}:{_canonical(r)}" for r in added + dropped}
            continue
        # Anything else (the cohort's name, today's date...) is replaced whole.
        patch[key] = {"value": b} if key in new else {"remove": True}
        if key not in NOT_TOUCHED:
            touched.add(key)
    return patch, touched


def conflict(session: Session, before: Before, touched: set[str]) -> str | None:
    """A thing this change touched that someone else changed after the version
    the browser was showing; None when there's no clash."""
    if before.client_version is None or before.client_version >= before.version or not touched:
        return None
    rows = session.execute(
        select(m.CohortChange.key, m.CohortChange.user_id).where(
            m.CohortChange.cohort_id == before.cohort_id,
            m.CohortChange.version > before.client_version,
        )
    )
    for key, user_id in rows:
        # Your own earlier changes (another tab, a quick second click) aren't a clash.
        if key in touched and user_id != before.user_id:
            return key
    return None


CONFLICT_WORDS = {
    "teams": "team",
    "enrollments": "participant",
    "people": "person",
    "events": "event",
    "requirements": "requirement",
    "partners": "partner",
    "notes": "note",
    "records": "record",
    "attendance": "attendance mark",
    "completions": "hand-in",
    "exemptions": "excuse",
    "memberships": "team membership",
}


def conflict_message(key: str) -> str:
    what = CONFLICT_WORDS.get(key.split(":", 1)[0], "item")
    return (
        f"Someone else changed this {what} while you had it open, so your change wasn't saved. "
        "The page now shows the latest version; make your change again if it's still needed."
    )


def record(session: Session, cohort: m.Cohort, touched: set[str], user_id: str | None) -> None:
    """Moves the cohort to its next version and notes what this change touched."""
    cohort.version = (cohort.version or 0) + 1
    session.add_all(
        m.CohortChange(cohort_id=cohort.id, version=cohort.version, key=key[:500], user_id=user_id)
        for key in touched
    )
    session.execute(
        delete(m.CohortChange).where(
            m.CohortChange.cohort_id == cohort.id,
            m.CohortChange.version <= cohort.version - KEEP_VERSIONS,
        )
    )


def reply(before: Before | None, base_version: int, after: dict, patch: dict, version: int) -> JSONResponse | None:
    """A patch reply when the browser can use one; None means send the whole cohort."""
    if before is None or before.client_version != base_version:
        return None
    body = {"patch": patch, "base": base_version, "version": version}
    if len(_canonical(body)) > WORTH_IT * len(_canonical(after)):
        return None
    return JSONResponse(body)


def refuse(message: str) -> HTTPException:
    return HTTPException(status_code=409, detail=message)
