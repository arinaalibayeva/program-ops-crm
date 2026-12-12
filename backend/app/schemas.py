"""API shapes. Field names are camelCase on the wire to match frontend/lib/types.ts."""

import datetime as dt
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel

EventCategory = Literal[
    "workshop", "talk", "panel", "meeting", "all-hands", "office-hours", "mentoring",
    "orientation", "showcase", "partner", "networking", "social", "deadline", "other",
]
FieldType = Literal["text", "long_text", "number", "date", "select", "multi_select", "checkbox", "url"]
FieldValue = str | int | float | bool | list[str]
# met: done. on_track: fine so far. at_risk: could slip, act now. late: past
# due but still fixable. cant_meet: can no longer be met, which is rare.
# excused: let off, with a reason. not_judged: can't be judged yet, like a
# rule counting sessions that aren't scheduled; that's a setup problem for
# staff, never a mark against anyone.
Status = Literal["met", "on_track", "at_risk", "late", "cant_meet", "excused", "not_judged"]
FlagStatus = Literal["at_risk", "late", "cant_meet"]


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


# ---- Cohort data, as the frontend uses it ----


MAX_TERM = 40

ProgramKind = Literal[
    "fellowship", "internship", "accelerator", "hackathon", "course", "bootcamp", "volunteer", "other"
]


class Term(CamelModel):
    """What an organization calls something, like "Fellow" and "Fellows"."""

    one: str = Field(min_length=1, max_length=MAX_TERM)
    many: str = Field(min_length=1, max_length=MAX_TERM)

    @field_validator("one", "many")
    @classmethod
    def _trimmed(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Enter a word.")
        return value


class Terms(CamelModel):
    participant: Term = Term(one="Participant", many="Participants")
    team: Term = Term(one="Team", many="Teams")
    staff: Term = Term(one="Staff member", many="Staff")
    partner: Term = Term(one="Partner", many="Partners")


class Features(CamelModel):
    """Parts of the app an organization can leave out. Off hides them; nothing is deleted."""

    teams: bool = True
    partners: bool = True
    forms: bool = True


class Setup(CamelModel):
    """How an organization runs its program, from the questions at sign-up."""

    kind: ProgramKind = "other"
    terms: Terms = Terms()
    features: Features = Features()
    time_format: Literal["12h", "24h"] = "12h"


class Organization(CamelModel):
    id: str
    name: str
    timezone: str
    setup: Setup = Setup()


class Program(CamelModel):
    id: str
    name: str


class Cohort(CamelModel):
    id: str
    program_id: str
    name: str
    start_date: dt.date
    end_date: dt.date


class Person(CamelModel):
    id: str
    name: str
    # Missing for people imported from a list without emails.
    email: str | None = None


class Enrollment(CamelModel):
    id: str
    person_id: str
    cohort_id: str
    status: Literal["active", "withdrawn"]
    joined_at: dt.date
    left_at: dt.date | None = None
    fields: dict[str, FieldValue] | None = None
    # Their own page's link token (see /p/<token>). Staff only.
    access_token: str | None = None


class FieldDefinitionIn(CamelModel):
    label: str
    type: FieldType
    options: list[str] | None = None
    placeholder: str | None = None
    required: bool = False
    show_in_list: bool = False
    visible_to_participant: bool = False
    archived: bool | None = None


class FieldDefinition(FieldDefinitionIn):
    id: str


class Project(CamelModel):
    id: str
    cohort_id: str
    title: str
    partner_id: str | None = None
    description: str | None = None


class PartnerContactIn(CamelModel):
    name: str
    title: str | None = None
    email: str | None = None
    phone: str | None = None


class PartnerContactCreate(PartnerContactIn):
    id: str | None = None


class PartnerContact(PartnerContactIn):
    id: str


class PartnerCreate(CamelModel):
    id: str | None = None
    name: str
    website: str | None = None
    description: str | None = None
    owner_id: str | None = None


PartnerStage = Literal["prospect", "confirmed", "active", "wrapping_up"]


class PartnerPatch(CamelModel):
    """Only the fields sent are changed; send null to clear one."""

    name: str | None = None
    website: str | None = None
    description: str | None = None
    owner_id: str | None = None
    stage: PartnerStage | None = None
    # Checklist items done, by key; only the keys sent change.
    checklist: dict[str, bool] | None = None


class Partner(CamelModel):
    id: str
    program_id: str
    name: str
    website: str | None = None
    description: str | None = None
    owner_id: str | None = None
    contacts: list[PartnerContact] = []
    stage: PartnerStage = "active"
    checklist: dict[str, bool] = {}


class ProjectPartner(CamelModel):
    partner_id: str | None = None


class TeamOwner(CamelModel):
    owner_id: str | None = None


class Team(CamelModel):
    id: str
    cohort_id: str
    name: str
    project_id: str | None = None
    owner_id: str | None = None
    access_token: str | None = None


class TeamMembership(CamelModel):
    enrollment_id: str
    team_id: str
    start_date: dt.date
    end_date: dt.date | None = None


class EventLink(CamelModel):
    label: str
    url: str


class EventIn(CamelModel):
    title: str
    category: EventCategory
    date: dt.date
    end_date: dt.date | None = None
    start_time: str | None = None
    end_time: str | None = None
    location: str | None = None
    host: str | None = None
    description: str | None = None
    links: list[EventLink] | None = None
    is_required: bool = True
    partner_id: str | None = None


class EventPatch(CamelModel):
    """Only the fields sent are changed; send null to clear one."""

    title: str | None = None
    category: EventCategory | None = None
    date: dt.date | None = None
    end_date: dt.date | None = None
    start_time: str | None = None
    end_time: str | None = None
    location: str | None = None
    host: str | None = None
    description: str | None = None
    links: list[EventLink] | None = None
    is_required: bool | None = None
    partner_id: str | None = None
    completed: bool | None = None


class ProgramEvent(EventIn):
    id: str
    cohort_id: str
    checkin_token: str
    completed: bool | None = None
    checkin_code: str | None = None
    attendance_taken: bool | None = None


class Attendance(CamelModel):
    event_id: str
    enrollment_id: str
    source: Literal["link", "manual"]


class RequirementIn(CamelModel):
    name: str
    scope: Literal["participant", "team"]
    # field_check: a participant field must be filled in, ticked or a set value,
    # e.g. "Paid deposit" ticked. Params: fieldId, check (filled | checked | is),
    # value (for "is"), status (at_risk | late) and message.
    type: Literal["attendance_min", "complete_by", "team_min_size", "record_by", "field_check"]
    params: dict[str, Any]


class Requirement(RequirementIn):
    id: str


class Completion(CamelModel):
    requirement_id: str
    subject_id: str
    completed_at: dt.date
    source: Literal["staff", "submission"] | None = None


class Exemption(CamelModel):
    requirement_id: str
    subject_id: str
    reason: str | None = None
    until: dt.date | None = None


class Submission(CamelModel):
    id: str
    requirement_id: str
    subject_id: str
    url: str | None = None
    text: str | None = None
    submitted_by: str | None = None
    submitted_on: dt.date


class Activity(CamelModel):
    id: str
    subject_type: Literal["participant", "team", "partner", "event", "program"]
    subject_id: str
    kind: str
    text: str
    tone: Literal["good", "bad"] | None = None
    actor: str | None = None
    on: dt.date


NoteSubject = Literal["participant", "team", "partner"]


class Note(CamelModel):
    id: str
    subject_type: NoteSubject
    subject_id: str
    body: str
    author: str | None = None
    follow_up_date: dt.date | None = None
    follow_up_done: bool = False
    created_at: dt.datetime
    updated_at: dt.datetime | None = None


class Nudge(CamelModel):
    id: str
    requirement_id: str | None = None
    subject_id: str
    sent_by: str | None = None
    sent_on: dt.date
    follow_up_on: dt.date | None = None
    resolved_on: dt.date | None = None
    # resolved: sorted. escalated: still open past its follow-up date.
    # replaced: a newer nudge about the same thing took over.
    outcome: Literal["resolved", "escalated", "replaced"] | None = None


class NudgeIn(CamelModel):
    id: str | None = None
    requirement_id: str | None = None
    subject_id: str
    # When to check it worked; three days on when left out.
    follow_up_on: dt.date | None = None


class NudgeClose(CamelModel):
    """Closing a nudge by hand: it worked, or it's being let go."""

    outcome: Literal["resolved"] = "resolved"


class NoteCreate(CamelModel):
    id: str | None = None
    subject_type: NoteSubject
    subject_id: str
    body: str
    follow_up_date: dt.date | None = None


class NotePatch(CamelModel):
    """Only the fields sent are changed; send a null followUpDate to clear it."""

    body: str | None = None
    follow_up_date: dt.date | None = None
    follow_up_done: bool | None = None


# ---- Custom record types ----

RecordFieldType = Literal["text", "long_text", "number", "date", "select", "multi_select", "checkbox", "url", "link"]
CalculationKind = Literal["count", "latest", "days_since", "percent"]
ConditionOp = Literal["is", "is_not", "is_empty", "is_not_empty"]
RuleOp = Literal["gt", "gte", "lt", "lte", "eq"]


class RecordFieldIn(CamelModel):
    label: str
    type: RecordFieldType
    options: list[str] | None = None
    required: bool = False
    link_to: str | None = None
    multiple: bool | None = None


class RecordFieldCreate(RecordFieldIn):
    id: str | None = None


class RecordFieldPatch(CamelModel):
    label: str | None = None
    options: list[str] | None = None
    required: bool | None = None
    multiple: bool | None = None


class RecordField(RecordFieldIn):
    id: str


class RecordTypeIn(CamelModel):
    name: str
    singular: str


class RecordTypeCreate(RecordTypeIn):
    id: str | None = None


class RecordTypePatch(CamelModel):
    name: str | None = None
    singular: str | None = None


class RecordType(RecordTypeIn):
    id: str
    program_id: str
    fields: list[RecordField]


class RecordCreate(CamelModel):
    id: str | None = None
    type_id: str
    values: dict[str, FieldValue]


class RecordValues(CamelModel):
    values: dict[str, FieldValue]


class CustomRecord(CamelModel):
    id: str
    type_id: str
    cohort_id: str
    values: dict[str, FieldValue]
    created_at: dt.datetime
    updated_at: dt.datetime | None = None


class Condition(CamelModel):
    field_id: str
    op: ConditionOp
    value: str | None = None


class CalculationIn(CamelModel):
    label: str
    on: str
    kind: CalculationKind
    source_type_id: str
    via_field_id: str
    date_field_id: str | None = None
    filter: Condition | None = None


class CalculationCreate(CalculationIn):
    id: str | None = None


class Calculation(CalculationIn):
    id: str
    program_id: str


class RuleIn(CamelModel):
    calculation_id: str
    op: RuleOp
    value: float
    when_empty: bool = False
    # "missing" is what "late" was called before; it's read as "late".
    status: Literal["at_risk", "late", "cant_meet"]
    message: str

    @field_validator("status", mode="before")
    @classmethod
    def _old_name(cls, value: object) -> object:
        return "late" if value == "missing" else value


class RuleCreate(RuleIn):
    id: str | None = None


class Rule(RuleIn):
    id: str


class RecordFormIn(CamelModel):
    type_id: str
    title: str
    description: str | None = None
    field_ids: list[str]
    roster: bool = True
    is_open: bool = True


class RecordFormCreate(RecordFormIn):
    id: str | None = None
    token: str | None = None


class RecordFormPatch(CamelModel):
    title: str | None = None
    description: str | None = None
    field_ids: list[str] | None = None
    roster: bool | None = None
    is_open: bool | None = None


class RecordForm(RecordFormIn):
    id: str
    token: str


class PublicForm(CamelModel):
    """What someone filling in a form sees: no ids beyond the fields it asks for."""

    title: str
    description: str | None = None
    program_name: str
    roster: bool
    fields: list[RecordField]


class FormSubmission(CamelModel):
    email: str | None = None
    values: dict[str, FieldValue]


class FormResult(CamelModel):
    status: Literal["saved", "not_found", "closed"]
    name: str | None = None


class StaffMember(CamelModel):
    """Someone who can sign in to the CRM and look after teams and partners."""

    id: str
    name: str
    email: str
    role: str
    job_title: str | None = None


class CohortData(CamelModel):
    # Left out of the sample file; the backend always sends it.
    organization: Organization | None = None
    # Goes up with every saved change; the browser sends it back with its
    # changes (see app/changes.py). Left out of the sample file and exports.
    version: int | None = None
    program: Program
    cohort: Cohort
    today: dt.date
    # Days a nudge waits before it's checked, unless given its own date (services/flow.py).
    nudge_follow_up_days: int | None = None
    # Set only for the demo organization, whose sample data can be reloaded.
    demo: bool | None = None
    # Every status, worked out on the server. Left out of the sample file and exports.
    statuses: "Statuses | None" = None
    people: list[Person]
    enrollments: list[Enrollment]
    projects: list[Project]
    teams: list[Team]
    memberships: list[TeamMembership]
    events: list[ProgramEvent]
    attendance: list[Attendance]
    requirements: list[Requirement]
    completions: list[Completion]
    exemptions: list[Exemption]
    fields: list[FieldDefinition]
    partners: list[Partner] = []
    staff: list[StaffMember] = []
    notes: list[Note] = []
    nudges: list[Nudge] = []
    record_types: list[RecordType] = []
    records: list[CustomRecord] = []
    calculations: list[Calculation] = []
    rules: list[Rule] = []
    forms: list[RecordForm] = []
    submissions: list[Submission] = []
    # The last few weeks of activity; older entries stay in the database.
    activities: list[Activity] = []


# ---- Computed status ----


class RequirementResult(CamelModel):
    requirement_id: str
    status: Status
    reason: str
    # What to do about it, in plain words, when it needs doing.
    next_step: str | None = None
    excused: bool | None = None
    # For deadlines that are done: the day it was handed in.
    done_on: dt.date | None = None
    # Most of the program has the same problem with this requirement, so it's
    # shown once as a program-wide issue and doesn't count against anyone here.
    program_wide: bool | None = None


class RuleResult(CamelModel):
    rule_id: str
    status: Status
    reason: str
    next_step: str | None = None
    program_wide: bool | None = None


class Flag(CamelModel):
    """One reason a participant or team needs attention, wherever they're shown."""

    status: FlagStatus
    reason: str
    next_step: str
    requirement_id: str | None = None
    rule_id: str | None = None


class SubjectStatus(CamelModel):
    status: Status
    results: list[RequirementResult]
    rule_results: list[RuleResult] | None = None
    flags: list[str]
    # The same as flags, with what to do next for each.
    issues: list[Flag] = []
    # Compared with a week ago: better or worse. Left out when it's the same.
    trend: Literal["better", "worse"] | None = None


class ProgramIssue(CamelModel):
    """A problem with the program rather than one person or team: the same
    requirement failing for most of them, a rule that can't be judged yet, or
    an event whose attendance hasn't been taken."""

    id: str
    kind: Literal["program_wide", "setup", "attendance"]
    status: FlagStatus
    title: str
    reason: str
    next_step: str
    requirement_id: str | None = None
    event_id: str | None = None
    # How many participants or teams it covers, of how many.
    count: int | None = None
    total: int | None = None


class Statuses(CamelModel):
    """Worked out on the server from the cohort it comes with; the frontend only shows these."""

    participants: dict[str, SubjectStatus]
    teams: dict[str, SubjectStatus]
    # Record id -> flags from rules on its record type (records with none are left out).
    records: dict[str, list[RuleResult]] = {}
    # Calculation id -> subject id -> value; None when there's nothing to go on.
    calculations: dict[str, dict[str, int | str | None]] = {}
    # Problems with the whole program, each shown once, by issue id.
    program_issues: dict[str, ProgramIssue] = {}


class WeekPoint(CamelModel):
    """How the program stood at the end of one week."""

    week: int
    date: dt.date
    # Share of participants on track for every participant requirement.
    people_on_track: float
    # Requirement id -> share of its participants or teams on track.
    rules: dict[str, float]


# CohortData mentions Statuses before it's defined.
CohortData.model_rebuild()


# ---- Requests ----


class AttendanceToggle(CamelModel):
    event_id: str
    enrollment_id: str


class CompletionToggle(CamelModel):
    requirement_id: str
    subject_id: str


class ExemptionSet(CamelModel):
    requirement_id: str
    subject_id: str
    excused: bool
    reason: str | None = None
    # The last day it applies; empty for good.
    until: dt.date | None = None


class ParticipantDraft(CamelModel):
    """Everything edited at once in the participant page's edit mode."""

    name: str
    # Can be left empty, for people imported from a list without emails.
    email: str | None = None
    fields: dict[str, FieldValue]
    team_id: str | None = None
    attended_event_ids: list[str]
    completions: dict[str, dt.date]
    exemptions: dict[str, str]


class NewParticipant(CamelModel):
    name: str
    email: str
    team: str | None = None
    fields: dict[str, FieldValue] | None = None


class AddParticipants(CamelModel):
    rows: list[NewParticipant]


class AddParticipantsResult(CamelModel):
    added: int
    data: CohortData


class MoveField(CamelModel):
    to_index: int


class FieldPatch(CamelModel):
    label: str | None = None
    type: FieldType | None = None
    options: list[str] | None = None
    placeholder: str | None = None
    required: bool | None = None
    show_in_list: bool | None = None
    visible_to_participant: bool | None = None
    archived: bool | None = None


# ---- Public check-in ----


class CalendarLink(CamelModel):
    """Where a program's calendar feed is, on this site: /api/calendar/<token>.ics."""

    path: str


class GoogleStatus(CamelModel):
    """Whether the program's events go to a Google calendar, and how that's going."""

    # False until the site has Google's keys (GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET).
    configured: bool
    connected: bool
    email: str | None = None
    calendar_name: str | None = None
    connected_by: str | None = None
    synced_at: dt.datetime | None = None
    problem: str | None = None
    needs_reconnect: bool = False


class GoogleConnect(CamelModel):
    url: str


class CheckinInfo(CamelModel):
    """What the public check-in page shows. Contains nothing about participants."""

    program_name: str
    cohort_name: str
    today: dt.date
    event: ProgramEvent


class CheckinRequest(CamelModel):
    email: str


class CheckinResult(CamelModel):
    status: Literal["checked_in", "already_checked_in", "not_found", "not_open", "closed"]
    first_name: str | None = None


class CheckinCode(CamelModel):
    token: str


class AttendanceTaken(CamelModel):
    event_id: str
    taken: bool = True


# ---- A participant's or team's own page ----


class PersonalDeadline(CamelModel):
    requirement_id: str
    name: str
    description: str | None = None
    due: dt.date | None = None
    status: Status
    reason: str
    next_step: str | None = None
    # Handed in from this page: a link or a short text.
    can_submit: bool = False
    submitted: Submission | None = None


class PersonalEvent(CamelModel):
    id: str
    title: str
    category: str
    date: dt.date
    end_date: dt.date | None = None
    start_time: str | None = None
    end_time: str | None = None
    location: str | None = None
    is_required: bool = True
    # Open only on the event's day(s).
    can_check_in: bool = False
    checked_in: bool = False


class PersonalPage(CamelModel):
    kind: Literal["participant", "team"]
    name: str
    program: str
    organization: str
    terms: Terms
    today: dt.date
    team: str | None = None
    # A team page lists its members by first name.
    members: list[str] = []
    status: Status
    issues: list[Flag]
    deadlines: list[PersonalDeadline]
    events: list[PersonalEvent]
    # A newer cohort has replaced this one: the page is only for looking back.
    ended: bool = False


class PersonalSubmit(CamelModel):
    requirement_id: str
    url: str | None = None
    text: str | None = None
    # On a team page, which member is handing it in.
    name: str | None = None


class PersonalCheckin(CamelModel):
    event_id: str


# ---- Signed-in user ----


class ProfileIn(CamelModel):
    name: str
    email: str
    job_title: str | None = None
    pronouns: str | None = None
    phone: str | None = None


class Profile(ProfileIn):
    id: str
    role: str
    email_verified: bool = True


class PersonalItem(CamelModel):
    id: str
    kind: Literal["todo", "note"]
    body: str
    description: str | None = None
    done: bool
    created_at: dt.datetime


class PersonalItemIn(CamelModel):
    id: str | None = None
    kind: Literal["todo", "note"]
    body: str
    description: str | None = None


class PersonalItemPatch(CamelModel):
    body: str | None = None
    description: str | None = None
    done: bool | None = None


TeamRole = Literal["manager", "admin"]


class TeamMember(CamelModel):
    id: str
    name: str
    email: str
    role: str
    status: Literal["active", "invited", "expired"]
    # False while they haven't confirmed their email; left out once they have.
    email_verified: bool | None = None


class InviteCreate(CamelModel):
    name: str
    email: str
    role: TeamRole = "admin"


class InviteLink(CamelModel):
    """The token is only ever returned here; the database keeps a hash."""

    member: TeamMember
    token: str


class RoleChange(CamelModel):
    role: TeamRole


class InviteInfo(CamelModel):
    name: str
    email: str
    program_name: str | None = None
    is_reset: bool
    invited_by: str | None = None


class SetPassword(CamelModel):
    password: str


class LoginRequest(CamelModel):
    email: str
    password: str


class SettingsPatch(CamelModel):
    """Program settings a manager can change. Only the fields sent are changed."""

    organization_name: str | None = None
    program_name: str | None = None
    cohort_name: str | None = None
    start_date: dt.date | None = None
    end_date: dt.date | None = None
    timezone: str | None = None
    setup: Setup | None = None


class TeamCreate(CamelModel):
    id: str | None = None
    name: str


class TeamRename(CamelModel):
    name: str


class TeamMembers(CamelModel):
    """Who's on a team now. Anyone left out leaves it; anyone added leaves their old team."""

    enrollment_ids: list[str]


class NewCohort(CamelModel):
    """The next cohort of the program. Fields, partners and record types belong to
    the program, so they carry over by themselves; these say what else to bring."""

    name: str
    start_date: dt.date
    end_date: dt.date
    copy_requirements: bool = True
    copy_events: bool = False
    # Enroll everyone still active in the current cohort.
    carry_participants: bool = False


class CohortSummary(CamelModel):
    id: str
    name: str
    start_date: dt.date
    end_date: dt.date
    # The one the app shows and changes; the rest can only be looked at.
    current: bool


class ForgotPassword(CamelModel):
    email: str


class Handover(CamelModel):
    user_id: str


class DeleteOrganization(CamelModel):
    """Both must match, so it can't happen by accident."""

    organization_name: str
    password: str


class AuthOptions(CamelModel):
    """What the sign-in and sign-up pages can offer."""

    public_demo: bool


Template = Literal["blank", "fellowship", "hackathon", "course"]


class ProgramSummary(CamelModel):
    """One of an organization's programs, for switching between them."""

    id: str
    name: str
    cohort_name: str
    start_date: dt.date
    end_date: dt.date
    participants: int
    # The program this person is working in.
    current: bool


class NewProgram(CamelModel):
    name: str
    template: Template = "blank"
    # Missing: today where the organization is, and about a semester long.
    start_date: dt.date | None = None
    end_date: dt.date | None = None


class SignupRequest(CamelModel):
    """A new organization: its first program, and the manager who runs it."""

    organization_name: str
    program_name: str
    name: str
    email: str
    password: str
    # The browser's time zone, like "America/Los_Angeles". Missing or unknown means UTC.
    timezone: str | None = None
    # Starting requirements and participant fields; blank means none.
    template: Template = "blank"
    # Answers to the sign-up questions; missing means the defaults.
    setup: Setup | None = None


# ---- Importing ----


ImportKind = Literal["participants", "teams", "events", "partners"]


class ImportSheet(CamelModel):
    """One table from a file or sheet, with where each column most likely goes
    for each kind of list, and which kind it most likely is."""

    name: str
    headers: list[str]
    rows: list[list[str]]
    # Per kind, per column: a target such as name, email, team, title, date,
    # field:<id> (an existing field), new:<type> (a field made from it) or skip.
    guesses: dict[str, list[str]]
    kind: ImportKind
    # False when the first row was data, so the headers are made up from the columns' contents.
    has_header: bool = True
    # Columns filled in from a group's first row, like a team written once for all its members.
    filled: list[str] = []


class ReadChoice(CamelModel):
    """How to read a table, when the automatic way got it wrong."""

    header: Literal["auto", "yes", "no"] = "auto"
    fill: bool = True


class ImportRead(CamelModel):
    sheets: list[ImportSheet]


class SheetLink(CamelModel):
    url: str
    read: ReadChoice = ReadChoice()


class ImportRequest(CamelModel):
    kind: ImportKind = "participants"
    headers: list[str]
    rows: list[list[str]]
    columns: list[str]
    # Update people already in the cohort; otherwise they're skipped.
    update: bool = True
    # A Google Sheet to keep in sync with, by re-importing it on request.
    sync_url: str | None = None
    sync_name: str | None = None
    # Date columns to read as "mdy" or "dmy" instead of the guess, by header.
    date_orders: dict[str, Literal["mdy", "dmy"]] = {}
    # How a synced sheet was read, so syncing reads it the same way.
    read: ReadChoice | None = None


class ImportPreviewRow(CamelModel):
    line: int
    # A person's name, a team's name or an event's title.
    title: str
    # Their email, or the event's date and time.
    detail: str | None = None
    team: str | None = None
    # What each column was read as, by header.
    values: dict[str, str]
    action: Literal["add", "update", "unchanged", "skip"]
    problem: str | None = None
    notes: list[str]


class NewImportField(CamelModel):
    label: str
    type: FieldType
    options: list[str] | None = None


class AddedOptions(CamelModel):
    label: str
    options: list[str]


class ImportPreview(CamelModel):
    rows: list[ImportPreviewRow]
    added: int
    updated: int
    unchanged: int
    skipped: int
    new_fields: list[NewImportField]
    added_options: list[AddedOptions]
    # How each date column writes dates: "mdy" or "dmy".
    date_orders: dict[str, str]


class ImportSource(CamelModel):
    id: str
    kind: ImportKind = "participants"
    name: str
    url: str
    last_synced_at: dt.datetime | None = None
    last_result: str | None = None


class ImportResult(CamelModel):
    added: int
    updated: int
    unchanged: int
    skipped: int
    # Columns of the sheet that weren't imported because they're new since last time.
    new_columns: list[str] = []
    source: ImportSource | None = None
    data: CohortData
