"""Writes the sample cohort's statuses to app/sample/expected_statuses.json.

The tests compare the rules against this file, so a change to the rules shows
up as a change to review here. Run it after changing a rule on purpose:
    .venv/bin/python -m app.export_statuses
"""

import json
from pathlib import Path

from .seed import load_sample
from .services.requirements import participant_summary, team_summary

OUT = Path(__file__).parent / "sample" / "expected_statuses.json"


def main() -> None:
    data = load_sample()

    def dump(status):
        return status.model_dump(mode="json", by_alias=True, exclude_none=True)

    statuses = {
        "participants": {e.id: dump(participant_summary(data, e.id)) for e in data.enrollments if e.status == "active"},
        "teams": {t.id: dump(team_summary(data, t)) for t in data.teams},
    }
    OUT.write_text(json.dumps(statuses, indent=2, ensure_ascii=False) + "\n")
    print(f"Wrote {len(statuses['participants'])} participants and {len(statuses['teams'])} teams to {OUT}")


if __name__ == "__main__":
    main()
