"""Starter templates for sign-up: requirements and participant fields that suit
a kind of program, so a new organization doesn't start from nothing. Everything
can be changed or deleted afterwards. Due dates count from the cohort's start."""

import datetime as dt
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from .. import models as m
from .actions import new_id


@dataclass
class Field:
    label: str
    type: str
    options: list[str] | None = None
    show_in_list: bool = False


@dataclass
class Rule:
    name: str
    scope: str
    type: str
    params: dict
    # For deadlines: weeks after the start, or before the end when negative.
    due_week: int | None = None


@dataclass
class Template:
    fields: list[Field] = field(default_factory=list)
    requirements: list[Rule] = field(default_factory=list)


TEMPLATES: dict[str, Template] = {
    "blank": Template(),
    "fellowship": Template(
        fields=[
            Field("Organization", "text", show_in_list=True),
            Field("Pronouns", "text"),
            Field("Phone", "text"),
            Field("LinkedIn", "url"),
        ],
        requirements=[
            Rule("Attend 3 workshops", "participant", "attendance_min", {"category": "workshop", "minCount": 3}),
            Rule("Meet a mentor twice", "participant", "attendance_min", {"category": "mentoring", "minCount": 2}),
            Rule("Team of at least 3", "team", "team_min_size", {"minActive": 3}),
            Rule("Project proposal", "team", "complete_by", {"description": "A one-page plan, agreed with your partner."}, due_week=4),
            Rule("Final presentation", "team", "complete_by", {"description": "Slides and a short demo for the showcase."}, due_week=-1),
        ],
    ),
    "hackathon": Template(
        fields=[
            Field("Skills", "multi_select", ["Design", "Frontend", "Backend", "Data", "Hardware", "Product"], show_in_list=True),
            Field("T-shirt size", "select", ["XS", "S", "M", "L", "XL", "XXL"]),
            Field("Dietary needs", "text"),
        ],
        requirements=[
            Rule("Come to the kickoff", "participant", "attendance_min", {"category": "orientation", "minCount": 1}),
            Rule("Team of at least 2", "team", "team_min_size", {"minActive": 2}),
            Rule("Register your project", "team", "complete_by", {"description": "Team name, idea and repository link."}, due_week=1),
            Rule("Submit your project", "team", "complete_by", {"description": "A demo video and the code."}, due_week=-1),
        ],
    ),
    "course": Template(
        fields=[
            Field("Student ID", "text", show_in_list=True),
            Field("Section", "select", ["A", "B", "C"], show_in_list=True),
            Field("Major", "text"),
        ],
        requirements=[
            Rule("Visit office hours twice", "participant", "attendance_min", {"category": "office-hours", "minCount": 2}),
            Rule("Midterm project", "participant", "complete_by", {}, due_week=8),
            Rule("Team of at least 3", "team", "team_min_size", {"minActive": 3}),
            Rule("Final project", "team", "complete_by", {}, due_week=-1),
        ],
    ),
}


def apply(session: Session, cohort: m.Cohort, name: str, teams: bool = True) -> None:
    """Adds the template's fields and requirements. A program without teams gets
    its team deadlines as individual ones, and no team size rules."""
    template = TEMPLATES.get(name, TEMPLATES["blank"])
    rules = template.requirements
    if not teams:
        rules = [
            Rule(r.name, "participant", r.type, r.params, r.due_week)
            for r in rules
            if r.type != "team_min_size"
        ]
    for i, f in enumerate(template.fields):
        session.add(
            m.FieldDefinition(
                id=new_id("field"), program_id=cohort.program_id, label=f.label, type=f.type, options=f.options,
                show_in_list=f.show_in_list, position=i,
            )
        )
    for i, r in enumerate(rules):
        params = dict(r.params)
        if r.due_week is not None:
            due = (
                cohort.start_date + dt.timedelta(weeks=r.due_week)
                if r.due_week >= 0
                else cohort.end_date + dt.timedelta(weeks=r.due_week)
            )
            params["dueDate"] = due.isoformat()
        session.add(
            m.Requirement(
                id=new_id("req"), cohort_id=cohort.id, name=r.name, scope=r.scope, type=r.type, params=params,
                position=i,
            )
        )
