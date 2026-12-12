"""Handing off the next step without anyone passing it on.

A prototype of one hand-off: when a team or person hands work in from their
own page, whoever looks after them gets a to-do on their Today list to look at
it. That's the team's staff member, or the program's managers when nobody
looks after the team. Handing in again while the to-do is still open doesn't
add another; it says what came in since.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..clock import cohort_today
from ..config import settings
from .actions import new_id, organization_of


def _who_reviews(session: Session, cohort: m.Cohort, team: m.Team | None) -> list[m.User]:
    if team is not None and team.owner_id:
        owner = session.get(m.User, team.owner_id)
        if owner is not None:
            return [owner]
    return list(session.scalars(
        select(m.User).where(m.User.organization_id == organization_of(session, cohort), m.User.role == "manager")
    ))


def after_hand_in(session: Session, cohort: m.Cohort, req: m.Requirement, subject_id: str, who: str,
                  team: m.Team | None, by: str | None, url: str | None, text: str | None) -> None:
    """Adds "Review Team Ember's Project brief" to the reviewer's to-dos."""
    body = f"Review {who}'s {req.name}"
    d = cohort_today(session, cohort)
    day = f"{d:%b} {d.day}"
    detail = f"Handed in {day}" + (f" by {by}" if by else "") + "."
    if url:
        detail += f" {url}"
    if text:
        detail += f" “{text[:300]}{'…' if len(text) > 300 else ''}”"
    # Where to look: the team's or person's page, which the to-do list opens.
    page = f"/admin/teams/{subject_id}" if req.scope == "team" else f"/admin/participants/{subject_id}"
    detail += f"\n{settings.site_url.rstrip('/')}{page}"
    for user in _who_reviews(session, cohort, team):
        open_item = session.scalars(select(m.PersonalItem).where(
            m.PersonalItem.user_id == user.id, m.PersonalItem.kind == "todo",
            m.PersonalItem.body == body, m.PersonalItem.done.is_(False),
        )).first()
        if open_item is not None:
            # The page link is already in the new detail, so it's taken off what came earlier.
            earlier = (open_item.description or "").replace(f"\n{settings.site_url.rstrip('/')}{page}", "")
            open_item.description = f"{detail}\n\nEarlier: {earlier}".strip()[:2000]
            continue
        session.add(m.PersonalItem(id=new_id("item"), user_id=user.id, kind="todo", body=body[:2000],
                                   description=detail[:2000]))
