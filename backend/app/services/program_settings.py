"""Program settings a manager can change after sign-up: names, the cohort's dates,
the time zone the program runs in, and the sign-up answers (words and features). Always the manager's own organization."""

from sqlalchemy.orm import Session

from .. import models as m
from .. import schemas as s
from ..clock import valid_timezone
from .actions import bad_request

MAX_NAME = 200


def _name(value: str | None, what: str) -> str:
    value = (value or "").strip()
    if not value:
        raise bad_request(f"Enter {what}.")
    if len(value) > MAX_NAME:
        raise bad_request(f"Keep {what} under {MAX_NAME} characters.")
    return value


def update(session: Session, cohort: m.Cohort, patch: s.SettingsPatch) -> None:
    """Checks every change first, so a bad one leaves the rest unsaved too."""
    program = session.get(m.Program, cohort.program_id)
    organization = session.get(m.Organization, program.organization_id)
    sent = patch.model_fields_set

    changes: dict[object, dict[str, object]] = {organization: {}, program: {}, cohort: {}}
    if "organization_name" in sent:
        changes[organization]["name"] = _name(patch.organization_name, "your organization's name")
    if "program_name" in sent:
        changes[program]["name"] = _name(patch.program_name, "your program's name")
    if "cohort_name" in sent:
        changes[cohort]["name"] = _name(patch.cohort_name, "a name for this cohort")
    if "timezone" in sent:
        if not valid_timezone(patch.timezone):
            raise bad_request("Choose a time zone from the list.")
        changes[organization]["timezone"] = patch.timezone
    if "setup" in sent and patch.setup is not None:
        changes[organization]["setup"] = patch.setup.model_dump(by_alias=True)

    start = patch.start_date if "start_date" in sent else cohort.start_date
    end = patch.end_date if "end_date" in sent else cohort.end_date
    if start is None or end is None:
        raise bad_request("Choose a start and an end date.")
    if end <= start:
        raise bad_request("The end date must be after the start date.")
    changes[cohort].update(start_date=start, end_date=end)

    for record, values in changes.items():
        for name, value in values.items():
            setattr(record, name, value)
