"""Database tables. They mirror the frontend's types in frontend/lib/types.ts."""

import datetime as dt

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, false, true
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base

# The organization the sample data and the no-sign-in demo belong to.
DEMO_ORG_ID = "org-demo"
DEMO_ORG_NAME = "Demo organization"


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


class Organization(Base):
    """A customer of the CRM. Its staff see only its own programs and everything in them."""

    __tablename__ = "organizations"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str]
    # Where the program runs, like "America/Los_Angeles". Its "today", deadlines
    # and event times all follow this, so everyone in it sees the same date.
    timezone: Mapped[str] = mapped_column(String, default="UTC", server_default="UTC")
    # Answers from sign-up: what kind of program it is, what it calls people and
    # groups, and which parts of the app it uses. See schemas.Setup; empty means
    # the defaults, as for organizations made before sign-up asked.
    setup: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)


class Program(Base):
    __tablename__ = "programs"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    name: Mapped[str]
    # The secret in the program's calendar feed link (/api/calendar/<token>.ics),
    # made the first time someone asks for it. Replacing it turns the old link off.
    calendar_token: Mapped[str | None] = mapped_column(String, unique=True, index=True)


class Cohort(Base):
    __tablename__ = "cohorts"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    program_id: Mapped[str] = mapped_column(ForeignKey("programs.id"))
    name: Mapped[str]
    start_date: Mapped[dt.date] = mapped_column(Date)
    end_date: Mapped[dt.date] = mapped_column(Date)
    # Goes up by one with every saved change, so a browser can tell whether
    # what it shows is current (see app/changes.py).
    version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # The program day the daily check last ran (services/sweep.py), so it runs once a day.
    swept_on: Mapped[dt.date | None] = mapped_column(Date)


class GoogleCalendar(Base):
    """A program's events kept in a Google calendar that the app made in someone's
    Google account, and updated whenever an event changes (services/google_calendar.py).
    The tokens are encrypted; without them the app can't reach the calendar."""

    __tablename__ = "google_calendars"

    program_id: Mapped[str] = mapped_column(ForeignKey("programs.id"), primary_key=True)
    google_email: Mapped[str]
    calendar_id: Mapped[str]
    refresh_token: Mapped[str] = mapped_column(Text)
    access_token: Mapped[str | None] = mapped_column(Text)
    access_expires_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    # A name, not a link to the account, so removing a staff member leaves this be.
    connected_by: Mapped[str]
    connected_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)
    synced_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    # The last thing that went wrong, shown to staff; cleared by the next sync that works.
    problem: Mapped[str | None]
    # Google stopped accepting the connection (it lapses after 7 days for an
    # unverified app, or was taken back), so someone has to connect again.
    needs_reconnect: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())


class GoogleEvent(Base):
    """One event as last sent to Google, so only events that changed are sent again."""

    __tablename__ = "google_events"

    program_id: Mapped[str] = mapped_column(ForeignKey("programs.id"), primary_key=True)
    # No foreign key: an event deleted here is still remembered until it's deleted in Google.
    event_id: Mapped[str] = mapped_column(String, primary_key=True)
    google_id: Mapped[str]
    fingerprint: Mapped[str]


class CohortChange(Base):
    """What one saved change touched, like "teams:team-3", and who made it. Lets
    the server notice when someone saves over a change they hadn't seen yet.
    Only recent versions are kept. No foreign keys, so deleting a cohort's data
    never trips over these."""

    __tablename__ = "cohort_changes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cohort_id: Mapped[str] = mapped_column(String, index=True)
    version: Mapped[int] = mapped_column(Integer)
    key: Mapped[str]
    user_id: Mapped[str | None]
    at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)


class Person(Base):
    """Long-lived CRM record for a human. Survives across cohorts within one organization.

    Each organization keeps its own record, so the same email can appear in two
    organizations without one of them being able to change the other's."""

    __tablename__ = "people"
    __table_args__ = (UniqueConstraint("organization_id", "email", name="uq_people_organization_email"),)

    id: Mapped[str] = mapped_column(String, primary_key=True)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    name: Mapped[str]
    # Missing for people imported from lists without emails; they're matched by name.
    email: Mapped[str | None] = mapped_column(String, index=True)
    # Lists keep the order records were added in.
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)


class Enrollment(Base):
    """A person's participation in one cohort."""

    __tablename__ = "enrollments"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    person_id: Mapped[str] = mapped_column(ForeignKey("people.id"), index=True)
    cohort_id: Mapped[str] = mapped_column(ForeignKey("cohorts.id"), index=True)
    status: Mapped[str] = mapped_column(String, default="active")  # active | withdrawn
    joined_at: Mapped[dt.date] = mapped_column(Date)
    left_at: Mapped[dt.date | None] = mapped_column(Date)
    # Custom field values keyed by field definition id.
    fields: Mapped[dict] = mapped_column(JSON, default=dict)
    # Opens their own page (deadlines, flags, submitting, checking in) without an account.
    access_token: Mapped[str | None] = mapped_column(String, unique=True, index=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)


class FieldDefinition(Base):
    """An admin-defined participant field, such as Phone or Organization."""

    __tablename__ = "field_definitions"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    program_id: Mapped[str] = mapped_column(ForeignKey("programs.id"), index=True)
    label: Mapped[str]
    type: Mapped[str]
    options: Mapped[list | None] = mapped_column(JSON)
    placeholder: Mapped[str | None]
    required: Mapped[bool] = mapped_column(Boolean, default=False)
    show_in_list: Mapped[bool] = mapped_column(Boolean, default=False)
    visible_to_participant: Mapped[bool] = mapped_column(Boolean, default=False)
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    # Display order in forms and profiles.
    position: Mapped[int] = mapped_column(Integer, default=0)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    cohort_id: Mapped[str] = mapped_column(ForeignKey("cohorts.id"), index=True)
    title: Mapped[str]
    partner_id: Mapped[str | None] = mapped_column(ForeignKey("partners.id"), index=True)
    description: Mapped[str | None]
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)


class Partner(Base):
    """An organization that gives teams projects. Belongs to the program, so it outlasts a cohort."""

    __tablename__ = "partners"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    program_id: Mapped[str] = mapped_column(ForeignKey("programs.id"), index=True)
    name: Mapped[str]
    website: Mapped[str | None]
    description: Mapped[str | None] = mapped_column(Text)
    # The staff member who looks after this relationship.
    owner_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), index=True)
    # Where the relationship stands: prospect, confirmed, active or wrapping_up (empty: active).
    stage: Mapped[str | None]
    # The stage checklists' items that are done, by item key.
    checklist: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)


class PartnerContact(Base):
    __tablename__ = "partner_contacts"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    partner_id: Mapped[str] = mapped_column(ForeignKey("partners.id"), index=True)
    name: Mapped[str]
    title: Mapped[str | None]
    email: Mapped[str | None]
    phone: Mapped[str | None]
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)


class Team(Base):
    __tablename__ = "teams"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    cohort_id: Mapped[str] = mapped_column(ForeignKey("cohorts.id"), index=True)
    name: Mapped[str]
    project_id: Mapped[str | None] = mapped_column(ForeignKey("projects.id"))
    # The staff member who looks after this team.
    owner_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), index=True)
    # Opens the team's own page without an account, like Enrollment.access_token.
    access_token: Mapped[str | None] = mapped_column(String, unique=True, index=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)


class Nudge(Base):
    """Reminder activity about a rule. Opening an email draft does not confirm delivery."""

    __tablename__ = "nudges"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    cohort_id: Mapped[str] = mapped_column(ForeignKey("cohorts.id"), index=True)
    # The rule it was about. Empty for flags from tracked numbers.
    requirement_id: Mapped[str | None] = mapped_column(String, index=True)
    # The participant, team or partner it was about.
    subject_id: Mapped[str] = mapped_column(String, index=True)
    sent_by: Mapped[str | None]
    # The program's date, so the demo's fixed "today" shows on it too.
    sent_on: Mapped[dt.date] = mapped_column(Date)
    # When to check whether it worked. The daily check closes it as resolved
    # once the problem is gone, or marks it escalated when the date passes.
    follow_up_on: Mapped[dt.date | None] = mapped_column(Date)
    resolved_on: Mapped[dt.date | None] = mapped_column(Date)
    outcome: Mapped[str | None]  # resolved | escalated | replaced


class Note(Base):
    """A note an admin wrote about a participant, team or partner."""

    __tablename__ = "notes"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    subject_type: Mapped[str] = mapped_column(String, index=True)  # participant | team | partner
    subject_id: Mapped[str] = mapped_column(String, index=True)  # enrollment, team or partner id
    body: Mapped[str] = mapped_column(Text)
    # Kept as a name so a note still shows who wrote it if the account goes away.
    author: Mapped[str | None]
    # Set to ask someone to come back to this by a date. It shows on Today until it's done.
    follow_up_date: Mapped[dt.date | None] = mapped_column(Date)
    follow_up_done: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


class TeamMembership(Base):
    """Dated team membership, so team changes keep their history."""

    __tablename__ = "team_memberships"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    enrollment_id: Mapped[str] = mapped_column(ForeignKey("enrollments.id"), index=True)
    team_id: Mapped[str] = mapped_column(ForeignKey("teams.id"), index=True)
    start_date: Mapped[dt.date] = mapped_column(Date)
    end_date: Mapped[dt.date | None] = mapped_column(Date)


class Event(Base):
    __tablename__ = "events"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    cohort_id: Mapped[str] = mapped_column(ForeignKey("cohorts.id"), index=True)
    title: Mapped[str]
    category: Mapped[str]
    date: Mapped[dt.date] = mapped_column(Date)
    end_date: Mapped[dt.date | None] = mapped_column(Date)
    start_time: Mapped[str | None] = mapped_column(String(5))  # "HH:MM"
    end_time: Mapped[str | None] = mapped_column(String(5))
    location: Mapped[str | None]
    host: Mapped[str | None]
    description: Mapped[str | None] = mapped_column(Text)
    links: Mapped[list | None] = mapped_column(JSON)  # [{label, url}]
    is_required: Mapped[bool] = mapped_column(Boolean, default=True)
    # The one partner this event is with. Empty partner sessions are for every partner.
    partner_id: Mapped[str | None] = mapped_column(ForeignKey("partners.id"), index=True)
    # Crossed off on the calendar. Mainly for deadlines.
    completed: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    checkin_token: Mapped[str] = mapped_column(String, unique=True, index=True)
    # A short code people can type to check in, like "K4P9QX".
    checkin_code: Mapped[str | None] = mapped_column(String, unique=True, index=True)
    # Staff said attendance is complete. Without it, an event counts as recorded
    # once anyone is marked; a past event with neither isn't held against anyone.
    attendance_taken: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())


class Attendance(Base):
    __tablename__ = "attendance"

    event_id: Mapped[str] = mapped_column(ForeignKey("events.id"), primary_key=True)
    enrollment_id: Mapped[str] = mapped_column(ForeignKey("enrollments.id"), primary_key=True)
    source: Mapped[str]  # link | manual
    recorded_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)


class Requirement(Base):
    __tablename__ = "requirements"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    cohort_id: Mapped[str] = mapped_column(ForeignKey("cohorts.id"), index=True)
    name: Mapped[str]
    scope: Mapped[str]  # participant | team
    type: Mapped[str]  # attendance_min | complete_by | team_min_size | record_by
    params: Mapped[dict] = mapped_column(JSON)
    position: Mapped[int] = mapped_column(Integer, default=0)


class Completion(Base):
    """Marks a complete_by requirement as done for a participant or team."""

    __tablename__ = "completions"

    requirement_id: Mapped[str] = mapped_column(ForeignKey("requirements.id"), primary_key=True)
    subject_id: Mapped[str] = mapped_column(String, primary_key=True)  # enrollment or team id
    completed_at: Mapped[dt.date] = mapped_column(Date)
    # staff (marked done) or submission (handed in from their own page).
    source: Mapped[str | None]


class Exemption(Base):
    """Excuses a participant or team from one requirement."""

    __tablename__ = "exemptions"

    requirement_id: Mapped[str] = mapped_column(ForeignKey("requirements.id"), primary_key=True)
    subject_id: Mapped[str] = mapped_column(String, primary_key=True)
    reason: Mapped[str | None]
    # The last day it applies. After it the requirement counts again. Empty: for good.
    until: Mapped[dt.date | None] = mapped_column(Date)


class User(Base):
    """Someone who runs programs and signs in to the admin side."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    name: Mapped[str]
    # Unique across organizations, since signing in is by email alone.
    email: Mapped[str] = mapped_column(String, unique=True, index=True)
    job_title: Mapped[str | None]
    pronouns: Mapped[str | None]
    phone: Mapped[str | None]
    # manager: everything, plus inviting people. admin: the whole CRM. participant: no CRM.
    role: Mapped[str] = mapped_column(String, default="admin")
    # The program they last opened; empty means the organization's most recent.
    # A plain id rather than a foreign key, so removing a program never blocks.
    current_program_id: Mapped[str | None]
    # False until they open the link emailed to them. Only people who signed up
    # themselves or changed their email start unconfirmed: an invite link
    # reaches their inbox, so accepting it confirms the address too.
    email_verified: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    # scrypt hash; None means the account can't sign in yet.
    password_hash: Mapped[str | None]
    failed_logins: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    locked_until: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)


class UserSession(Base):
    """A signed-in browser. The id is a hash of the token in its cookie."""

    __tablename__ = "user_sessions"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))


# ---- Custom record types ----
# Admin-defined kinds of records. Field values, including links, are stored as
# JSON on each record; the types, fields, calculations and rules describe them.


class RecordType(Base):
    __tablename__ = "record_types"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    program_id: Mapped[str] = mapped_column(ForeignKey("programs.id"), index=True)
    name: Mapped[str]
    singular: Mapped[str]
    position: Mapped[int] = mapped_column(Integer, default=0)


class RecordField(Base):
    __tablename__ = "record_fields"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    type_id: Mapped[str] = mapped_column(ForeignKey("record_types.id"), index=True)
    label: Mapped[str]
    type: Mapped[str]  # a participant field type, or link
    options: Mapped[list | None] = mapped_column(JSON)
    required: Mapped[bool] = mapped_column(Boolean, default=False)
    # Links: participant | team | event | a record type id.
    link_to: Mapped[str | None]
    multiple: Mapped[bool] = mapped_column(Boolean, default=False)
    position: Mapped[int] = mapped_column(Integer, default=0)


class CustomRecord(Base):
    __tablename__ = "records"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    type_id: Mapped[str] = mapped_column(ForeignKey("record_types.id"), index=True)
    cohort_id: Mapped[str] = mapped_column(ForeignKey("cohorts.id"), index=True)
    # Field id -> value; links hold a record id, or a list of ids.
    values: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


class Calculation(Base):
    """A number or date worked out from linked records, shown on what it's `on`."""

    __tablename__ = "calculations"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    program_id: Mapped[str] = mapped_column(ForeignKey("programs.id"), index=True)
    label: Mapped[str]
    on: Mapped[str]  # participant | team | a record type id
    kind: Mapped[str]  # count | latest | days_since | percent
    source_type_id: Mapped[str] = mapped_column(ForeignKey("record_types.id"))
    via_field_id: Mapped[str] = mapped_column(ForeignKey("record_fields.id"))
    date_field_id: Mapped[str | None] = mapped_column(ForeignKey("record_fields.id"))
    filter: Mapped[dict | None] = mapped_column(JSON)  # {fieldId, op, value}
    position: Mapped[int] = mapped_column(Integer, default=0)


class Rule(Base):
    """Flags whatever a calculation is on when its value crosses a threshold."""

    __tablename__ = "rules"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    calculation_id: Mapped[str] = mapped_column(ForeignKey("calculations.id"), index=True)
    op: Mapped[str]  # gt | gte | lt | lte | eq
    value: Mapped[float]
    when_empty: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str]  # at_risk | missing
    message: Mapped[str]
    position: Mapped[int] = mapped_column(Integer, default=0)


class RecordForm(Base):
    """A shareable link that creates records of one type."""

    __tablename__ = "record_forms"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    type_id: Mapped[str] = mapped_column(ForeignKey("record_types.id"), index=True)
    title: Mapped[str]
    description: Mapped[str | None] = mapped_column(Text)
    field_ids: Mapped[list] = mapped_column(JSON)
    token: Mapped[str] = mapped_column(String, unique=True, index=True)
    roster: Mapped[bool] = mapped_column(Boolean, default=True)
    is_open: Mapped[bool] = mapped_column(Boolean, default=True)
    position: Mapped[int] = mapped_column(Integer, default=0)


class Invite(Base):
    """A one-time link to set a password. The id is a hash of the link's token."""

    __tablename__ = "invites"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    created_by: Mapped[str | None]  # the inviter's name, kept if they're removed
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))


class PersonalItem(Base):
    """Someone's own to-do or quick note on Today. Only they can see it."""

    __tablename__ = "personal_items"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str]  # todo | note
    body: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)


class EmailToken(Base):
    """A one-time link emailed to confirm an address. The id is a hash of the link's token."""

    __tablename__ = "email_tokens"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    # The address it was sent to, so changing your email again makes it useless.
    email: Mapped[str]
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))


class RateLimitHit(Base):
    """One attempt at something limited, like signing up or asking for a reset
    email. Kept in the database so limits survive restarts and every server
    process shares them."""

    __tablename__ = "rate_limit_hits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String, index=True)
    at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)


class ImportSource(Base):
    """A Google Sheet a program imports participants from, and where each of
    its columns goes (by header), so it can be imported again to sync."""

    __tablename__ = "import_sources"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    program_id: Mapped[str] = mapped_column(ForeignKey("programs.id"), index=True)
    name: Mapped[str] = mapped_column(String, default="Google Sheet")
    url: Mapped[str]
    # What the sheet lists: participants, teams or events.
    kind: Mapped[str] = mapped_column(String, default="participants", server_default="participants")
    columns: Mapped[dict] = mapped_column(JSON, default=dict)
    # How its date columns write dates, by header: "mdy" or "dmy".
    date_orders: Mapped[dict | None] = mapped_column(JSON)
    # How it was read, if not the automatic way: {"header": "no", "fill": false}.
    # See spreadsheets.ReadOptions; syncing reads it the same way.
    read_options: Mapped[dict | None] = mapped_column(JSON)
    created_by: Mapped[str | None]
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)
    last_synced_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    last_result: Mapped[str | None]


class Submission(Base):
    """Work a participant or team handed in from their own page: a link or a
    short text. Handing in completes a complete_by requirement."""

    __tablename__ = "submissions"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    cohort_id: Mapped[str] = mapped_column(ForeignKey("cohorts.id"), index=True)
    requirement_id: Mapped[str] = mapped_column(ForeignKey("requirements.id"), index=True)
    subject_id: Mapped[str] = mapped_column(String, index=True)  # enrollment or team id
    url: Mapped[str | None]
    text: Mapped[str | None] = mapped_column(Text)
    # Who handed it in, for a team: a member's name.
    submitted_by: Mapped[str | None]
    submitted_on: Mapped[dt.date] = mapped_column(Date)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)


class Activity(Base):
    """Things that happened that the rest of the data can't tell later: a
    status that changed, a nudge that worked or didn't, a check-in from a
    personal page, a partner moving stage. Timelines and "since yesterday" read it."""

    __tablename__ = "activities"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    cohort_id: Mapped[str] = mapped_column(ForeignKey("cohorts.id"), index=True)
    subject_type: Mapped[str]  # participant | team | partner | event | program
    subject_id: Mapped[str] = mapped_column(String, index=True)
    kind: Mapped[str]  # status | nudge_resolved | nudge_escalated | submission | checkin | attendance | stage | excused
    text: Mapped[str] = mapped_column(Text)
    # Better or worse, for status changes: good | bad.
    tone: Mapped[str | None]
    actor: Mapped[str | None]
    on: Mapped[dt.date] = mapped_column(Date, index=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=now)


class StatusMark(Base):
    """Each participant's and team's status as last seen, so a change can be noted once."""

    __tablename__ = "status_marks"

    cohort_id: Mapped[str] = mapped_column(ForeignKey("cohorts.id"), primary_key=True)
    subject_id: Mapped[str] = mapped_column(String, primary_key=True)
    status: Mapped[str]
    since: Mapped[dt.date] = mapped_column(Date)
