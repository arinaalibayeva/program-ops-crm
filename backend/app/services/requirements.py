"""Requirement and rule evaluation: the only place statuses are worked out.

The frontend doesn't compute statuses; every response that carries a cohort
also carries all_statuses() for it, and the frontend only shows them.

Every function is pure: it reads a CohortData snapshot and returns a status,
so it's easy to test.
"""

import datetime as dt
import math

from ..schemas import (
    Calculation,
    Flag,
    ProgramIssue,
    CohortData,
    Condition,
    CustomRecord,
    Rule,
    Enrollment,
    Requirement,
    RequirementResult,
    RuleResult,
    Status,
    Statuses,
    SubjectStatus,
    Team,
    WeekPoint,
)

STATUS_RANK: dict[str, int] = {
    "met": 0, "excused": 0, "not_judged": 0, "on_track": 1, "at_risk": 2, "late": 3, "cant_meet": 4,
}
FLAGGED = ("at_risk", "late", "cant_meet")

# A deadline due within this many days counts as at risk.
DUE_SOON_DAYS = 7
# The same problem for at least this share of participants or teams (and at
# least PROGRAM_WIDE_MIN of them) is shown once, as a program-wide issue.
PROGRAM_WIDE_SHARE = 0.6
PROGRAM_WIDE_MIN = 3


def worst_status(statuses: list[Status]) -> Status:
    worst: Status = "met"
    for s in statuses:
        if STATUS_RANK[s] > STATUS_RANK[worst]:
            worst = s
    return worst


def plain_date(value: object) -> str:
    """A date as people say it, e.g. "Oct 23"."""
    d = _as_date(value)
    return f"{d:%b} {d.day}"


def days(n: int) -> str:
    return f"{n} day{'' if n == 1 else 's'}"


def needs_attention(status: Status) -> bool:
    return status in FLAGGED


def category_plural(category: str) -> str:
    """Lowercase plural for sentences, e.g. "workshops", "office hours"."""
    words = category.replace("-", " ", 1)
    return words if words.endswith("s") else f"{words}s"


def category_singular(category: str) -> str:
    return category.replace("-", " ", 1)


def _ended(event) -> dt.date:
    return event.end_date or event.date


def recorded_event_ids(data: CohortData) -> set[str]:
    """Events whose attendance counts: staff said it's taken, or someone was marked."""
    return {a.event_id for a in data.attendance} | {e.id for e in data.events if e.attendance_taken}


def _result(req: Requirement, status: Status, reason: str, next_step: str | None = None, **extra) -> RequirementResult:
    return RequirementResult(
        requirement_id=req.id, status=status, reason=reason,
        next_step=next_step if status in FLAGGED or status == "not_judged" else None, **extra,
    )


# ---- Membership helpers ----


def current_team_id(data: CohortData, enrollment_id: str) -> str | None:
    for m in data.memberships:
        if m.enrollment_id == enrollment_id and m.end_date is None:
            return m.team_id
    return None


def active_members(data: CohortData, team_id: str) -> list[Enrollment]:
    ids = {m.enrollment_id for m in data.memberships if m.team_id == team_id and m.end_date is None}
    return [e for e in data.enrollments if e.id in ids and e.status == "active"]


# ---- Evaluators ----


def _attendance_min(data: CohortData, req: Requirement, enrollment_id: str) -> RequirementResult:
    """Counts only events whose attendance was recorded. A past event nobody
    took attendance for isn't held against anyone: it's still open, and
    staff are asked to take it (see program_issues)."""
    category = req.params["category"]
    min_count = req.params["minCount"]
    label = category_plural(category)
    events = [e for e in data.events if e.category == category]
    if not events:
        return _result(req, "not_judged", f"No {label} scheduled yet",
                       f"Add the {label} to the calendar, or change {req.name}.")
    if len(events) < min_count:
        return _result(req, "not_judged", f"Only {len(events)} {label} scheduled, {min_count} needed",
                       f"Add more {label} to the calendar, or lower the minimum in {req.name}.")
    recorded = recorded_event_ids(data)
    attended_ids = {a.event_id for a in data.attendance if a.enrollment_id == enrollment_id}
    attended = sum(1 for e in events if e.id in attended_ids)
    counted = [e for e in events if _ended(e) < data.today and e.id in recorded]
    missed = sum(1 for e in counted if e.id not in attended_ids)
    unrecorded = sum(1 for e in events if _ended(e) < data.today and e.id not in recorded)
    # Still to come, happening today, or not recorded yet.
    open_ = len(events) - attended - missed
    still_needed = min_count - attended
    one = category_singular(category)

    if attended >= min_count:
        return _result(req, "met", f"Attended {attended} {label} (needs {min_count})")
    if attended + open_ < min_count:
        return _result(
            req, "cant_meet", f"Missed {missed} of {len(counted)} {label}, can no longer reach {min_count}",
            "Agree a make-up or excuse them; otherwise they can't complete this.",
        )
    if missed > 0 and still_needed >= open_:
        reason = (
            f"Missed {missed} of {len(counted)} {label}, must attend the last one"
            if open_ == 1
            else f"Missed {missed} of {len(counted)} {label}, must attend all {open_} remaining"
        )
        return _result(req, "at_risk", reason, f"Remind them about the next {one}.")
    reason = f"Attended {attended} of {len(counted)} {label} so far"
    if unrecorded:
        reason += f", {unrecorded} not recorded yet"
    return _result(req, "on_track", reason)


def _deadline(data: CohortData, req: Requirement, due: dt.date, what: str | None = None) -> RequirementResult:
    """Not handed in yet: on track, at risk when it's close, late once it's
    past (still fixable), and can't be met only once the program is over.
    `what` says how far along it is, like "1 of 2 logged"."""
    days_left = (due - data.today).days
    extra = f", {what}" if what else ""
    if days_left < 0:
        if data.today > data.cohort.end_date:
            return _result(req, "cant_meet", f"{req.name} never handed in{extra}",
                           "Decide with them whether to excuse it.")
        return _result(req, "late", f"{req.name} overdue by {days(-days_left)}{extra}",
                       "Nudge them, or accept it late if it came in another way.")
    if days_left <= DUE_SOON_DAYS:
        when = "today" if days_left == 0 else "tomorrow" if days_left == 1 else f"in {days(days_left)}"
        return _result(req, "at_risk", f"{req.name} due {when}{extra or ', not in yet'}",
                       f"Remind them before {plain_date(due)}.")
    return _result(req, "on_track", f"{req.name} due {plain_date(due)}{extra}")


def _complete_by(data: CohortData, req: Requirement, subject_id: str) -> RequirementResult:
    done = next(
        (c for c in data.completions if c.requirement_id == req.id and c.subject_id == subject_id),
        None,
    )
    due = req.params.get("dueDate")
    if done:
        late = (done.completed_at - _as_date(due)).days if due else 0
        how = "handed in" if done.source == "submission" else "done"
        reason = f"{req.name} {how} on {plain_date(done.completed_at)}"
        if late > 0:
            reason += f", {days(late)} late"
        return _result(req, "met", reason, done_on=done.completed_at)
    if not due:
        return _result(req, "not_judged", f"{req.name} has no due date", f"Set a due date for {req.name}.")
    return _deadline(data, req, _as_date(due))


def linked_ids(value: object) -> list[str]:
    if isinstance(value, list):
        return value
    return [value] if isinstance(value, str) and value else []


def _linked_records(data: CohortData, req: Requirement, subject_id: str) -> list[CustomRecord]:
    p = req.params
    # An optional filter, e.g. only meeting reports whose Month is October.
    condition = Condition.model_validate(p["filter"]) if p.get("filter") else None
    return [
        r for r in data.records
        if r.type_id == p["typeId"]
        and subject_id in linked_ids(r.values.get(p["viaFieldId"]))
        and (condition is None or _matches(r, condition))
    ]


def _record_progress(data: CohortData, req: Requirement, subject_id: str) -> str:
    """on_time, late, missing (past due without enough records) or pending."""
    p = req.params
    records = _linked_records(data, req, subject_id)
    if len(records) < p["minCount"]:
        return "missing" if (_as_date(p["dueDate"]) - data.today).days < 0 else "pending"
    date_field = p.get("dateFieldId")
    dates = sorted(v for v in (r.values.get(date_field) for r in records) if isinstance(v, str) and v) if date_field else []
    # Late when the record that met the minimum came after the due date.
    late = len(dates) >= p["minCount"] and dates[p["minCount"] - 1] > str(p["dueDate"])
    return "late" if late else "on_time"


def _handed_in(data: CohortData, record: CustomRecord, date_field: str | None) -> dt.date:
    value = record.values.get(date_field) if date_field else None
    if isinstance(value, str) and value:
        return _as_date(value[:10])
    created = record.created_at
    if created.tzinfo is not None:
        created = created.astimezone(dt.timezone.utc)
    return created.date()


def _record_by(data: CohortData, req: Requirement, subject_id: str) -> RequirementResult:
    p = req.params
    count = len(_linked_records(data, req, subject_id))
    logged = f"{count} of {p['minCount']} logged"
    progress = _record_progress(data, req, subject_id)
    if progress in ("on_time", "late"):
        # Handed in on the earliest record's own date, or the day it was entered.
        done_on = min(_handed_in(data, r, p.get("dateFieldId")) for r in _linked_records(data, req, subject_id))
        reason = (
            f"{req.name} logged ({count})"
            if progress == "on_time"
            else f"{req.name} logged late, after {plain_date(p['dueDate'])}"
        )
        return _result(req, "met", reason, done_on=done_on)
    return _deadline(data, req, _as_date(p["dueDate"]), logged)


def _team_min_size(data: CohortData, req: Requirement, team_id: str) -> RequirementResult:
    """Met at the minimum. Below it, a team that has lost members is behind
    (still fixable by adding someone), and one still being put together is
    at risk, or on track while empty."""
    active = active_members(data, team_id)
    count = len(active)
    min_active = req.params["minActive"]
    if count >= min_active:
        return _result(req, "met", f"{count} active members")
    active_ids = {e.id for e in active}
    lost_members = any(m.team_id == team_id and m.enrollment_id not in active_ids for m in data.memberships)
    if lost_members:
        return _result(req, "late", f"Down to {count} active members (min {min_active})",
                       "Add a member, or merge with another team.")
    if count == 0:
        return _result(req, "on_track", f"No members yet (needs {min_active})")
    return _result(req, "at_risk", f"{count} of {min_active} members so far", "Add the missing members.")


def _shown(value: object) -> str:
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, list):
        return ", ".join(str(v) for v in value)
    return str(value)


def _field_check(data: CohortData, req: Requirement, enrollment_id: str) -> RequirementResult:
    """A participant field that must be filled in, ticked or set to one value."""
    p = req.params
    field = next((f for f in data.fields if f.id == p.get("fieldId") and not f.archived), None)
    if field is None:
        return _result(req, "not_judged", f"{req.name} checks a field that was removed",
                       f"Edit {req.name} to check another field, or remove it.")
    enrollment = next((e for e in data.enrollments if e.id == enrollment_id), None)
    value = (enrollment.fields or {}).get(field.id) if enrollment else None
    check = p.get("check", "filled")
    if check == "checked":
        ok = value is True
    elif check == "is":
        wanted = str(p.get("value") or "").lower()
        ok = any(_as_text(v) == wanted for v in (value if isinstance(value, list) else [value]))
    else:
        ok = not (_is_empty(value) or value is False)
    if ok:
        return _result(req, "met", f"{field.label}: {_shown(value)}")
    default = {
        "checked": f"{field.label} not ticked",
        "is": f"{field.label} isn't {p.get('value')}",
    }.get(check, f"{field.label} not filled in")
    status = p.get("status") if p.get("status") in FLAGGED else "at_risk"
    return _result(req, status, p.get("message") or default, f"Ask them about it, then update {field.label}.")


def _exemption(data: CohortData, req: Requirement, subject_id: str) -> RequirementResult | None:
    """An excused requirement never flags the subject, until the excuse's last day has passed."""
    ex = next(
        (x for x in data.exemptions if x.requirement_id == req.id and x.subject_id == subject_id),
        None,
    )
    if ex is None or (ex.until and ex.until < data.today):
        return None
    reason = "Excused"
    if ex.until:
        reason += f" until {plain_date(ex.until)}"
    if ex.reason:
        reason += f": {ex.reason}"
    return _result(req, "excused", reason, excused=True)


def _as_date(value: dt.date | str) -> dt.date:
    return value if isinstance(value, dt.date) else dt.date.fromisoformat(value)


# ---- Subject-level status ----


def _flag(result: RequirementResult | RuleResult) -> Flag:
    return Flag(
        status=result.status, reason=result.reason, next_step=result.next_step or "Look into it and follow up.",
        requirement_id=getattr(result, "requirement_id", None), rule_id=getattr(result, "rule_id", None),
    )


def _summarize(results: list[RequirementResult], rules: list[RuleResult] | None = None) -> SubjectStatus:
    """The worst of what counts against this subject. Results that are part
    of a program-wide issue are kept for detail but don't count here."""
    own = [r for r in results if not r.program_wide]
    own_rules = [r for r in rules or [] if not r.program_wide]
    flagged = [r for r in own if needs_attention(r.status)] + [r for r in own_rules if needs_attention(r.status)]
    statuses = [r.status for r in own] + [r.status for r in own_rules]
    worst = worst_status(statuses)
    if worst in ("excused", "not_judged"):
        worst = "on_track"
    return SubjectStatus(
        status=worst,
        results=results,
        rule_results=rules or None,
        flags=[r.reason for r in flagged],
        issues=[_flag(r) for r in flagged],
    )


def participant_results(data: CohortData, enrollment_id: str) -> list[RequirementResult]:
    results: list[RequirementResult] = []
    for req in data.requirements:
        if req.scope != "participant":
            continue
        excused = _exemption(data, req, enrollment_id)
        if excused:
            results.append(excused)
        elif req.type == "attendance_min":
            results.append(_attendance_min(data, req, enrollment_id))
        elif req.type == "complete_by":
            results.append(_complete_by(data, req, enrollment_id))
        elif req.type == "record_by":
            results.append(_record_by(data, req, enrollment_id))
        elif req.type == "field_check":
            results.append(_field_check(data, req, enrollment_id))
    return results


def team_results(data: CohortData, team: Team) -> list[RequirementResult]:
    results: list[RequirementResult] = []
    for req in data.requirements:
        if req.scope != "team":
            continue
        excused = _exemption(data, req, team.id)
        if excused:
            results.append(excused)
        elif req.type == "team_min_size":
            results.append(_team_min_size(data, req, team.id))
        elif req.type == "complete_by":
            results.append(_complete_by(data, req, team.id))
        elif req.type == "record_by":
            results.append(_record_by(data, req, team.id))
    return results


def participant_status(data: CohortData, enrollment_id: str) -> SubjectStatus:
    return _summarize(participant_results(data, enrollment_id))


def _with_members(summary: SubjectStatus, behind: int) -> SubjectStatus:
    """If members are behind, the team is at least at risk, so its staff
    member sees it, but one member can't make the whole team late."""
    if behind:
        reason = f"{behind} member{'s' if behind > 1 else ''} behind"
        summary.flags.append(reason)
        summary.issues.append(Flag(status="at_risk", reason=reason, next_step="Check which members are behind and why."))
        summary.status = worst_status([summary.status, "at_risk"])
    return summary


def team_status(data: CohortData, team: Team, members: dict[str, SubjectStatus] | None = None) -> SubjectStatus:
    """A team's own requirements, with members who are behind rolled up."""
    summary = _summarize(team_results(data, team))
    statuses = members if members is not None else {}
    behind = sum(
        1 for e in active_members(data, team.id)
        if (statuses[e.id] if e.id in statuses else participant_status(data, e.id)).status in ("late", "cant_meet")
    )
    return _with_members(summary, behind)


# ---- Calculations and rules ----


def _is_empty(value: object) -> bool:
    if value is None or value == []:
        return True
    return isinstance(value, str) and value.strip() == ""


def _as_text(value: object) -> str:
    if isinstance(value, bool):
        return "yes" if value else "no"
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value).lower()


def _matches(record: CustomRecord, condition: Condition) -> bool:
    value = record.values.get(condition.field_id)
    if condition.op == "is_empty":
        return _is_empty(value) or value is False
    if condition.op == "is_not_empty":
        return not (_is_empty(value) or value is False)
    wanted = (condition.value or "").lower()
    hit = any(_as_text(v) == wanted for v in (value if isinstance(value, list) else [value]))
    return hit if condition.op == "is" else not hit


def calculate(data: CohortData, calc: Calculation, subject_id: str) -> int | str | None:
    """A number for count, percent and days_since; a date for latest; None when there's nothing to go on."""
    records = [
        r for r in data.records
        if r.type_id == calc.source_type_id and subject_id in linked_ids(r.values.get(calc.via_field_id))
    ]
    matching = [r for r in records if _matches(r, calc.filter)] if calc.filter else records
    if calc.kind == "count":
        return len(matching)
    if calc.kind == "percent":
        # Half rounds up, as in JavaScript.
        return math.floor(100 * len(matching) / len(records) + 0.5) if records else None
    dates = sorted(v for v in (r.values.get(calc.date_field_id or "") for r in matching) if isinstance(v, str) and v)
    if not dates:
        return None
    return dates[-1] if calc.kind == "latest" else (data.today - _as_date(dates[-1])).days


def _crosses(op: str, value: float, threshold: float) -> bool:
    return {
        "gt": value > threshold,
        "gte": value >= threshold,
        "lt": value < threshold,
        "lte": value <= threshold,
        "eq": value == threshold,
    }[op]


def _record_title(data: CohortData, record: CustomRecord) -> str | None:
    """What a record is called: its first text-like field, as the website shows it."""
    kind = next((t for t in data.record_types if t.id == record.type_id), None)
    field = next((f for f in kind.fields if f.type not in ("link", "checkbox")), None) if kind else None
    value = record.values.get(field.id) if field else None
    if isinstance(value, list):
        value = ", ".join(str(v) for v in value)
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        return None
    return str(value).strip() or None


def _named(data: CohortData, calc: Calculation, rule: Rule, subject_id: str, message: str) -> str:
    """A rule that fires on too many of something says which: "Has an open
    issue: Partner hasn't replied". Up to two, then how many more."""
    if calc.kind != "count" or rule.op not in ("gt", "gte"):
        return message
    records = [
        r for r in data.records
        if r.type_id == calc.source_type_id and subject_id in linked_ids(r.values.get(calc.via_field_id))
        and (not calc.filter or _matches(r, calc.filter))
    ]
    titles = [t for t in (_record_title(data, r) for r in records) if t]
    if not titles:
        return message
    shown = "; ".join(f"“{t[:80]}”" for t in titles[:2])
    more = f" and {len(titles) - 2} more" if len(titles) > 2 else ""
    return f"{message}: {shown}{more}"


def evaluate_rules(data: CohortData, on: str, subject_id: str) -> list[RuleResult]:
    """Rules that flag this subject. `on` is participant, team or a record type id."""
    results: list[RuleResult] = []
    for rule in data.rules:
        calc = next((c for c in data.calculations if c.id == rule.calculation_id), None)
        if calc is None or calc.on != on or calc.kind == "latest":
            continue
        value = calculate(data, calc, subject_id)
        flagged = rule.when_empty if value is None else _crosses(rule.op, float(value), rule.value)
        if flagged:
            reason = rule.message if value is None else _named(data, calc, rule, subject_id, rule.message)
            results.append(RuleResult(rule_id=rule.id, status=rule.status, reason=reason,
                                      next_step=f"Check {calc.label} and follow up."))
    return results


def with_rules(status: SubjectStatus, rules: list[RuleResult]) -> SubjectStatus:
    """Adds rule flags to a requirement-based status. Rules that are part of a
    program-wide issue are kept for detail but don't count here."""
    if not rules:
        return status
    own = [r for r in rules if not r.program_wide]
    return SubjectStatus(
        status=worst_status([status.status, *[r.status for r in own]]),
        results=status.results,
        rule_results=rules,
        flags=[*status.flags, *[r.reason for r in own]],
        issues=[*status.issues, *[_flag(r) for r in own]],
        trend=status.trend,
    )


def participant_summary(data: CohortData, enrollment_id: str) -> SubjectStatus:
    """Everything that decides a participant's status: requirements and rules."""
    return with_rules(participant_status(data, enrollment_id), evaluate_rules(data, "participant", enrollment_id))


def team_summary(data: CohortData, team: Team) -> SubjectStatus:
    """Everything that decides a team's status: requirements and rules."""
    return with_rules(team_status(data, team), evaluate_rules(data, "team", team.id))


# ---- Everything the frontend shows ----


def _calculation_subjects(data: CohortData, on: str) -> list[str]:
    """The ids a calculation on `on` is worked out for: participant, team or a record type id."""
    if on == "participant":
        return [e.id for e in data.enrollments if e.status == "active"]
    if on == "team":
        return [t.id for t in data.teams]
    return [r.id for r in data.records if r.type_id == on]


def _terms(data: CohortData) -> tuple[str, str, str, str]:
    """Participant and team words, one and many, in lowercase for sentences."""
    terms = data.organization.setup.terms if data.organization else None
    if terms is None:
        return "participant", "participants", "team", "teams"
    return terms.participant.one.lower(), terms.participant.many.lower(), terms.team.one.lower(), terms.team.many.lower()


def _program_wide(data: CohortData, req: Requirement, results: list[RequirementResult]) -> ProgramIssue | None:
    """One issue for a requirement most subjects fail, instead of an alarm for each."""
    judged = [r for r in results if r.status not in ("excused", "not_judged")]
    failing = [r for r in judged if needs_attention(r.status)]
    if len(failing) < PROGRAM_WIDE_MIN or len(failing) < PROGRAM_WIDE_SHARE * len(judged):
        return None
    _, people, _, teams = _terms(data)
    who = teams if req.scope == "team" else people
    count, total = len(failing), len(judged)
    status = max((r.status for r in failing), key=lambda x: STATUS_RANK[x])
    due = req.params.get("dueDate")
    if req.type in ("complete_by", "record_by"):
        verb = "logged" if req.type == "record_by" else "handed in"
        when = f", due {plain_date(due)}" if due else ""
        if count == total:
            reason = f"None of the {who} have {verb} {req.name} yet{when}"
        else:
            reason = f"{count} of {total} {who} haven't {verb} {req.name} yet{when}"
        next_step = (
            "Check the deadline and how they hand it in, then remind everyone at once."
            if status != "at_risk"
            else "Send one reminder to everyone before it's due."
        )
    elif req.type == "attendance_min":
        label = category_plural(req.params["category"])
        reason = f"{count} of {total} {who} are behind on {label}"
        next_step = f"Check that attendance was taken at every one of the {label}, and that the minimum is right."
    elif req.type == "team_min_size":
        reason = f"{count} of {total} {who} are below {req.params['minActive']} members"
        next_step = "Check the team sizes, or lower the minimum."
    else:
        reason = f"{count} of {total} {who}: {failing[0].reason}"
        next_step = "Check the field is filled in for everyone, or that the rule is right."
    return ProgramIssue(
        id=f"program:{req.id}", kind="program_wide", status=status, title=req.name, reason=reason,
        next_step=next_step, requirement_id=req.id, count=count, total=total,
    )


def _setup_issue(req: Requirement, results: list[RequirementResult]) -> ProgramIssue | None:
    """A rule that can't be judged yet is the program's to fix, not anyone's failure."""
    blocked = next((r for r in results if r.status == "not_judged"), None)
    if blocked is None:
        return None
    return ProgramIssue(
        id=f"setup:{req.id}", kind="setup", status="at_risk", title=req.name, reason=blocked.reason,
        next_step=blocked.next_step or f"Check how {req.name} is set up.", requirement_id=req.id,
    )


def attendance_to_take(data: CohortData) -> list:
    """Past events that count for something and have no attendance yet: the
    required ones, and any a requirement counts. Deadlines aren't events people attend."""
    counted = {r.params.get("category") for r in data.requirements if r.type == "attendance_min"}
    recorded = recorded_event_ids(data)
    return [
        e for e in data.events
        if _ended(e) < data.today and e.date >= data.cohort.start_date and e.id not in recorded
        and e.category not in ("deadline",) and (e.is_required or e.category in counted)
    ]


def _attendance_issue(data: CohortData, event) -> ProgramIssue:
    return ProgramIssue(
        id=f"attendance:{event.id}", kind="attendance", status="at_risk", title=f"Take attendance: {event.title}",
        reason=f"{event.title} was on {plain_date(event.date)} and no attendance is recorded. Until it is, nobody is marked absent.",
        next_step="Open the event and tick who came, or mark attendance as taken.", event_id=event.id,
    )


def _bucket(status: Status) -> int:
    return {"at_risk": 1, "late": 2, "cant_meet": 3}.get(status, 0)


def _raw(data: CohortData) -> tuple[dict[str, list[RequirementResult]], dict[str, list[RequirementResult]]]:
    people = {e.id: participant_results(data, e.id) for e in data.enrollments if e.status == "active"}
    teams = {t.id: team_results(data, t) for t in data.teams}
    return people, teams


def _mark_program_wide(data: CohortData, people: dict, teams: dict) -> list[ProgramIssue]:
    issues: list[ProgramIssue] = []
    for req in data.requirements:
        pool = people if req.scope == "participant" else teams
        results = [r for rs in pool.values() for r in rs if r.requirement_id == req.id]
        setup = _setup_issue(req, results)
        if setup:
            issues.append(setup)
            continue
        wide = _program_wide(data, req, results)
        if wide:
            issues.append(wide)
            for r in results:
                if needs_attention(r.status):
                    r.program_wide = True
    return issues


def _rules_program_wide(data: CohortData, by_subject: dict[str, list[RuleResult]], on: str) -> list[ProgramIssue]:
    """A tracked-number rule that flags most participants or teams is one program-wide issue."""
    issues: list[ProgramIssue] = []
    total = len(by_subject)
    _, people, _, teams = _terms(data)
    for rule in data.rules:
        hits = [r for rs in by_subject.values() for r in rs if r.rule_id == rule.id]
        if len(hits) < PROGRAM_WIDE_MIN or len(hits) < PROGRAM_WIDE_SHARE * total:
            continue
        for r in hits:
            r.program_wide = True
        calc = next((c for c in data.calculations if c.id == rule.calculation_id), None)
        issues.append(ProgramIssue(
            id=f"rule:{rule.id}", kind="program_wide", status=hits[0].status, title=rule.message,
            reason=f"{len(hits)} of {total} {teams if on == 'team' else people}: {rule.message}",
            next_step=f"Check whether {calc.label if calc else 'this number'} is being logged, or whether the rule is right.",
            count=len(hits), total=total,
        ))
    return issues


def _summaries(data: CohortData) -> tuple[dict[str, SubjectStatus], dict[str, SubjectStatus], list[ProgramIssue]]:
    raw_people, raw_teams = _raw(data)
    issues = _mark_program_wide(data, raw_people, raw_teams)
    people_rules = {eid: evaluate_rules(data, "participant", eid) for eid in raw_people}
    team_rules = {t.id: evaluate_rules(data, "team", t.id) for t in data.teams}
    issues += _rules_program_wide(data, people_rules, "participant") + _rules_program_wide(data, team_rules, "team")
    participants = {
        eid: with_rules(_summarize(results), people_rules[eid])
        for eid, results in raw_people.items()
    }
    teams = {}
    for t in data.teams:
        summary = _with_members(
            _summarize(raw_teams[t.id]),
            sum(1 for e in active_members(data, t.id) if e.id in participants and participants[e.id].status in ("late", "cant_meet")),
        )
        teams[t.id] = with_rules(summary, team_rules[t.id])
    return participants, teams, issues


def all_statuses(data: CohortData) -> Statuses:
    """Every status, rule flag and calculated number, so the frontend only shows them."""
    participants, teams, issues = _summaries(data)
    issues += [_attendance_issue(data, e) for e in attendance_to_take(data)]

    # Better or worse than a week ago, judged the same way.
    week_ago = data.today - dt.timedelta(days=7)
    if week_ago >= data.cohort.start_date:
        then_people, then_teams, _ = _summaries(data_as_of(data, week_ago))
        for now, then in ((participants, then_people), (teams, then_teams)):
            for sid, st in now.items():
                if sid in then:
                    before, after = _bucket(then[sid].status), _bucket(st.status)
                    st.trend = "worse" if after > before else "better" if after < before else None

    record_types = {c.on for c in data.calculations} - {"participant", "team"}
    records: dict[str, list[RuleResult]] = {}
    for r in data.records:
        if r.type_id in record_types:
            flags = evaluate_rules(data, r.type_id, r.id)
            if flags:
                records[r.id] = flags
    calculations = {
        c.id: {subject: calculate(data, c, subject) for subject in _calculation_subjects(data, c.on)}
        for c in data.calculations
    }
    return Statuses(
        participants=participants, teams=teams, records=records, calculations=calculations,
        program_issues={i.id: i for i in issues},
    )


# ---- Status over time ----
#
# History is worked out, not stored: the rules are re-run "as of" earlier dates
# using only the attendance, completions, records and memberships that existed
# by then. Rules are judged as they are written today.


def week_of(data: CohortData, date: dt.date) -> int:
    return (date - data.cohort.start_date).days // 7 + 1


def record_date(data: CohortData, record: CustomRecord) -> dt.date:
    """The record's own date (a meeting's date), or the day it was entered if it has none."""
    record_type = next((t for t in data.record_types if t.id == record.type_id), None)
    field = next((f for f in record_type.fields if f.type == "date"), None) if record_type else None
    return _handed_in(data, record, field.id if field else None)


def data_as_of(data: CohortData, date: dt.date) -> CohortData:
    """The program as it stood at the end of `date`."""
    enrollments = [
        # Someone who left after this date was still active then.
        e.model_copy(update={"status": "active"}) if e.status == "withdrawn" and e.left_at and e.left_at > date else e
        for e in data.enrollments
        if e.joined_at <= date
    ]
    memberships = [
        m.model_copy(update={"end_date": None}) if m.end_date and m.end_date > date else m
        for m in data.memberships
        if m.start_date <= date
    ]
    return data.model_copy(
        update={
            "today": date,
            "enrollments": enrollments,
            "memberships": memberships,
            "completions": [c for c in data.completions if c.completed_at <= date],
            "records": [r for r in data.records if record_date(data, r) <= date],
        }
    )


def _is_ok(status: Status) -> bool:
    return not needs_attention(status)


def weekly_history(data: CohortData) -> list[WeekPoint]:
    """One point per finished week, plus today. Empty in the first week."""
    current = week_of(data, data.today)
    if current < 2:
        return []
    dates = [data.cohort.start_date + dt.timedelta(days=w * 7 - 1) for w in range(1, current)]
    dates.append(data.today)
    points: list[WeekPoint] = []
    for i, date in enumerate(dates):
        then = data_as_of(data, date)
        by_rule: dict[str, list[bool]] = {r.id: [] for r in then.requirements}
        fine = people = 0
        for e in then.enrollments:
            if e.status != "active":
                continue
            s = participant_status(then, e.id)
            people += 1
            if all(_is_ok(r.status) for r in s.results):
                fine += 1
            for r in s.results:
                by_rule.setdefault(r.requirement_id, []).append(_is_ok(r.status))
        for t in then.teams:
            # Only the team's own rules; the member roll-up is shown separately.
            for r in team_status(then, t).results:
                by_rule.setdefault(r.requirement_id, []).append(_is_ok(r.status))
        points.append(
            WeekPoint(
                week=i + 1,
                date=date,
                people_on_track=fine / people if people else 1,
                rules={rid: (sum(oks) / len(oks) if oks else 1) for rid, oks in by_rule.items()},
            )
        )
    return points
