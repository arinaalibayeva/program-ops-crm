// Domain types. These mirror the planned PostgreSQL tables so the mock data
// layer can later be swapped for the FastAPI backend without touching pages.

export type ISODate = string; // "2026-10-19"

/** A customer of the CRM. Its time zone sets "today" for everyone in it. */
export interface Organization {
  id: string;
  name: string;
  /** Like "America/Los_Angeles". */
  timezone: string;
  /** Answers from sign-up; read it through useWorkspace(), which fills in defaults. */
  setup?: Partial<import("./workspace").Setup>;
}

export interface Program {
  id: string;
  name: string;
}

export interface Cohort {
  id: string;
  programId: string;
  name: string;
  startDate: ISODate;
  endDate: ISODate;
}

/** Long-lived CRM record for a human. Survives across cohorts. */
export interface Person {
  id: string;
  name: string;
  /** Missing for people imported from a list without emails. */
  email?: string;
}

/** A person's participation in one cohort. */
export interface Enrollment {
  id: string;
  personId: string;
  cohortId: string;
  status: "active" | "withdrawn";
  joinedAt: ISODate;
  leftAt?: ISODate;
  /** Values for the program's custom fields, keyed by FieldDefinition id. */
  fields?: Record<string, FieldValue>;
  /** Opens their own page (/p/<token>): deadlines, flags, handing in, checking in. */
  accessToken?: string;
}

// ---- Custom participant fields ----

export const FIELD_TYPES = [
  "text",
  "long_text",
  "number",
  "date",
  "select",
  "multi_select",
  "checkbox",
  "url",
] as const;
export type FieldType = (typeof FIELD_TYPES)[number];

export type FieldValue = string | number | boolean | string[];

/**
 * An admin-defined participant field. Name, email and team are built in
 * because the app's logic depends on them; everything else is defined per
 * program. Array order in CohortData.fields is the display order.
 */
export interface FieldDefinition {
  id: string;
  label: string;
  type: FieldType;
  /** Choices for select and multi_select. */
  options?: string[];
  /** Example shown in empty text inputs. */
  placeholder?: string;
  required: boolean;
  showInList: boolean;
  visibleToParticipant: boolean;
  /** Archived fields are hidden but keep their values. */
  archived?: boolean;
}

export interface Project {
  id: string;
  cohortId: string;
  title: string;
  partnerId?: string;
  /** What the project is about and what the team might hand over. */
  description?: string;
}

export interface PartnerContact {
  id: string;
  name: string;
  title?: string;
  email?: string;
  phone?: string;
}

/** An organization that gives teams projects. Belongs to the program, so it outlasts a cohort. */
export interface Partner {
  id: string;
  programId: string;
  name: string;
  website?: string;
  description?: string;
  /** The staff member who looks after this relationship. */
  ownerId?: string;
  contacts: PartnerContact[];
  /** Where the relationship stands. Sent by the backend; left out of the sample file means active. */
  stage?: PartnerStage;
  /** Stage checklist items that are done, by key (see lib/partners.ts). */
  checklist?: Record<string, boolean>;
}

export type PartnerStage = "prospect" | "confirmed" | "active" | "wrapping_up";

/** Someone who can sign in to the CRM and look after teams and partners. */
export interface StaffMember {
  id: string;
  name: string;
  email: string;
  role: string;
  jobTitle?: string;
}

export interface Team {
  id: string;
  cohortId: string;
  name: string;
  projectId?: string;
  /** The staff member who looks after this team. */
  ownerId?: string;
  /** Opens the team's own page (/p/<token>). */
  accessToken?: string;
}

// ---- Custom record types ----
// Admins describe their own kinds of records (partner meetings, issues,
// submissions...) and link them to built-in things or to each other.
// Calculations read linked records; rules turn calculations into flags.

/** Built-in things a link can point at. Anything else is a record type id. */
export const BUILT_IN_TARGETS = ["participant", "team", "event"] as const;
export type BuiltInTarget = (typeof BUILT_IN_TARGETS)[number];

export type RecordFieldType = FieldType | "link";

export interface RecordField {
  id: string;
  label: string;
  type: RecordFieldType;
  /** Choices for select and multi_select. */
  options?: string[];
  required: boolean;
  /** For links: a built-in target or a record type id. */
  linkTo?: string;
  /** For links: can hold several records. */
  multiple?: boolean;
}

export interface RecordType {
  id: string;
  programId: string;
  /** Plural, as shown in navigation: "Partner meetings". */
  name: string;
  /** "Partner meeting". */
  singular: string;
  /** In display order. The first non-link field titles each record. */
  fields: RecordField[];
}

/** Link fields hold a record id, or a list of ids when multiple. */
export interface CustomRecord {
  id: string;
  typeId: string;
  cohortId: string;
  values: Record<string, FieldValue>;
  createdAt: string;
  updatedAt?: string;
}

export const CONDITION_OPS = [
  "is",
  "is_not",
  "is_empty",
  "is_not_empty",
] as const;
export type ConditionOp = (typeof CONDITION_OPS)[number];

export interface Condition {
  fieldId: string;
  op: ConditionOp;
  value?: string;
}

export const CALCULATION_KINDS = [
  "count",
  "latest",
  "days_since",
  "percent",
] as const;
export type CalculationKind = (typeof CALCULATION_KINDS)[number];

/**
 * A number or date worked out from linked records, shown on every record it's
 * "on" (participant, team or a record type id). It reads records of
 * sourceTypeId whose link field viaFieldId points at that record.
 */
export interface Calculation {
  id: string;
  programId: string;
  label: string;
  on: string;
  kind: CalculationKind;
  sourceTypeId: string;
  viaFieldId: string;
  /** For latest and days_since. */
  dateFieldId?: string;
  /** count: only matching records. percent: the share that match. */
  filter?: Condition;
}

export const RULE_OPS = ["gt", "gte", "lt", "lte", "eq"] as const;
export type RuleOp = (typeof RULE_OPS)[number];

/** Flags a record when its calculation crosses a threshold. */
export interface Rule {
  id: string;
  calculationId: string;
  op: RuleOp;
  value: number;
  /** Also flag when there's nothing to calculate from (e.g. no meetings yet). */
  whenEmpty: boolean;
  status: FlagStatus;
  /** Shown on Today, e.g. "No partner meeting in 2 weeks". */
  message: string;
}

/** A shareable link that creates records of one type. */
export interface RecordForm {
  id: string;
  typeId: string;
  title: string;
  description?: string;
  /** Non-link fields to ask for, in order. */
  fieldIds: string[];
  token: string;
  /**
   * Ask for the submitter's email and match it to an active participant;
   * links to participants and teams are then filled in automatically.
   */
  roster: boolean;
  isOpen: boolean;
}

export type NoteSubject = "participant" | "team" | "partner";

/** A note an admin wrote about a participant, team or partner. Times are ISO date-times. */
export interface Note {
  id: string;
  subjectType: NoteSubject;
  /** An enrollment, team or partner id. */
  subjectId: string;
  body: string;
  author?: string;
  /** Asks someone to come back to this by a date; it shows on Today until done. */
  followUpDate?: ISODate;
  followUpDone: boolean;
  createdAt: string;
  updatedAt?: string;
}

/** Dated team membership, so team changes keep their history. */
export interface TeamMembership {
  enrollmentId: string;
  teamId: string;
  startDate: ISODate;
  endDate?: ISODate;
}

export const EVENT_CATEGORIES = [
  "workshop",
  "talk",
  "panel",
  "meeting",
  "all-hands",
  "office-hours",
  "mentoring",
  "orientation",
  "showcase",
  "partner",
  "networking",
  "social",
  "deadline",
  "other",
] as const;
export type EventCategory = (typeof EVENT_CATEGORIES)[number];

/** A labelled link on an event: slides, a recording, a form. */
export interface EventLink {
  label: string;
  url: string;
}

export interface ProgramEvent {
  id: string;
  cohortId: string;
  title: string;
  category: EventCategory;
  /** First (or only) day. */
  date: ISODate;
  /** Last day, for events that span several days. */
  endDate?: ISODate;
  /** "HH:MM", 24-hour. No start time means all day. */
  startTime?: string;
  endTime?: string;
  /** A room or address, or a meeting link. */
  location?: string;
  /** Who runs the event: a facilitator, speaker or partner. */
  host?: string;
  description?: string;
  links?: EventLink[];
  isRequired: boolean;
  /** The one partner this event is with. Partner sessions without one are for every partner. */
  partnerId?: string;
  /** Crossed off on the calendar. Mainly for deadlines. */
  completed?: boolean;
  checkinToken: string;
  /** A short code people can type at /checkin to check in. */
  checkinCode?: string;
  /** Staff said attendance is complete; everyone not marked was absent. */
  attendanceTaken?: boolean;
  /**
   * Set on calendar items worked out from other things (a requirement's due
   * date, or records logged that day). They aren't saved as events and open
   * this page instead of an event page.
   */
  href?: string;
  derived?: "requirement" | "records";
}

export interface Attendance {
  eventId: string;
  enrollmentId: string;
  source: "link" | "manual";
}

export type RequirementType =
  "attendance_min" | "complete_by" | "team_min_size" | "record_by" | "field_check";

export type Requirement =
  | {
      id: string;
      name: string;
      scope: "participant";
      type: "attendance_min";
      params: { category: EventCategory; minCount: number };
    }
  | {
      id: string;
      name: string;
      scope: "participant" | "team";
      type: "complete_by";
      params: {
        dueDate: ISODate;
        /** What to hand in and where, shown on the calendar. */
        description?: string;
      };
    }
  | {
      id: string;
      name: string;
      scope: "team";
      type: "team_min_size";
      params: { minActive: number };
    }
  | {
      id: string;
      name: string;
      scope: "participant";
      type: "field_check";
      /** A participant field that must be filled in, ticked, or a set value. */
      params: {
        fieldId: string;
        check: "filled" | "checked" | "is";
        value?: string;
        status: FlagStatus;
        /** Shown as the reason, e.g. "Deposit not paid". */
        message?: string;
      };
    }
  | {
      id: string;
      name: string;
      scope: "participant" | "team";
      type: "record_by";
      /** Met by logging records of typeId linked through viaFieldId, not by ticking a box. */
      params: {
        typeId: string;
        viaFieldId: string;
        minCount: number;
        dueDate: ISODate;
        /** Which date on the record decides whether it was on time. */
        dateFieldId?: string;
        /** Only records matching this count, e.g. Month is October. */
        filter?: Condition;
        /** What to hand in and where, shown on the calendar. */
        description?: string;
      };
    };

/** Marks a complete_by requirement as done for a participant or team. */
export interface Completion {
  requirementId: string;
  subjectId: string; // enrollmentId or teamId
  completedAt: ISODate;
  /** Marked done by staff, or handed in from their own page. */
  source?: "staff" | "submission";
}

/** Work handed in from a participant's or team's own page. */
export interface Submission {
  id: string;
  requirementId: string;
  subjectId: string;
  url?: string;
  text?: string;
  submittedBy?: string;
  submittedOn: ISODate;
}

/** Something that happened that the rest of the data can't tell later. Newest first. */
export interface Activity {
  id: string;
  subjectType: "participant" | "team" | "partner" | "event" | "program";
  subjectId: string;
  kind: string;
  text: string;
  tone?: "good" | "bad";
  actor?: string;
  on: ISODate;
}

/** Excuses a participant or team from one requirement, e.g. a medical leave. */
export interface Exemption {
  requirementId: string;
  subjectId: string; // enrollmentId or teamId
  reason?: string;
  /** The last day it applies; empty for good. */
  until?: ISODate;
}

/** Reminder activity about a rule; opening an email draft does not confirm delivery. */
export interface Nudge {
  id: string;
  /** The rule it was about; empty for flags from tracked numbers. */
  requirementId?: string;
  /** The participant, team or partner it was about. */
  subjectId: string;
  sentBy?: string;
  sentOn: string;
  /** When to check it worked. */
  followUpOn?: ISODate;
  resolvedOn?: ISODate;
  /** Resolved once the problem's gone; escalated when the follow-up date passed first. */
  /** resolved: sorted. escalated: past its follow-up date. replaced: a newer nudge took over. */
  outcome?: "resolved" | "escalated" | "replaced";
}

export interface CohortData {
  /** Always sent by the backend; left out of the sample file. */
  organization?: Organization;
  /** Goes up with every saved change; sent back with changes (lib/api.ts). */
  version?: number;
  program: Program;
  cohort: Cohort;
  today: ISODate;
  /** Days a nudge waits before it's checked, unless given its own date (backend services/flow.py). */
  nudgeFollowUpDays?: number;
  /** Set for the demo organization, whose sample data can be reloaded. */
  demo?: boolean;
  people: Person[];
  enrollments: Enrollment[];
  projects: Project[];
  teams: Team[];
  memberships: TeamMembership[];
  events: ProgramEvent[];
  attendance: Attendance[];
  requirements: Requirement[];
  completions: Completion[];
  exemptions: Exemption[];
  fields: FieldDefinition[];
  partners: Partner[];
  staff: StaffMember[];
  /** Newest first. */
  notes: Note[];
  nudges?: Nudge[];
  recordTypes: RecordType[];
  /** Oldest first. */
  records: CustomRecord[];
  calculations: Calculation[];
  rules: Rule[];
  forms: RecordForm[];
  submissions?: Submission[];
  /** The last few weeks; newest first. */
  activities?: Activity[];
  /** Worked out by the backend for this exact data and sent with it. Left out
   *  of the sample file and exports. */
  statuses?: CohortStatuses;
}

/** Every status, rule flag and calculated number, as the backend worked them out. */
export interface CohortStatuses {
  /** Active participants only. */
  participants: Record<string, SubjectStatus>;
  teams: Record<string, SubjectStatus>;
  /** Record id -> flags from rules on its record type; records with none are left out. */
  records?: Record<string, RuleResult[]>;
  /** Calculation id -> subject id -> value; missing when there's nothing to go on. */
  calculations?: Record<string, Record<string, number | string | null>>;
  /** Problems with the whole program, each shown once, by id. */
  programIssues?: Record<string, ProgramIssue>;
}

/** A problem with the program rather than one person or team. */
export interface ProgramIssue {
  id: string;
  /** Most of them fail the same thing; a rule that can't be judged yet; attendance not taken. */
  kind: "program_wide" | "setup" | "attendance";
  status: FlagStatus;
  title: string;
  reason: string;
  nextStep: string;
  requirementId?: string;
  eventId?: string;
  count?: number;
  total?: number;
}

/** How the program stood at the end of one week, from the backend's /history. */
export interface WeekPoint {
  week: number;
  date: ISODate;
  /** Share of participants on track for every participant requirement. */
  peopleOnTrack: number;
  /** Requirement id -> share of its participants or teams on track. */
  rules: Record<string, number>;
}

// ---- Computed status ----

/**
 * met: done. on_track: fine so far. at_risk: could slip, act now. late: past
 * due but still fixable. cant_meet: can no longer be met (rare). excused: let
 * off, with a reason. not_judged: can't be judged yet, a setup problem for
 * staff and never a mark against anyone.
 */
export type Status = "met" | "on_track" | "at_risk" | "late" | "cant_meet" | "excused" | "not_judged";

/** The statuses that need someone's attention. */
export type FlagStatus = "at_risk" | "late" | "cant_meet";

export interface RequirementResult {
  requirementId: string;
  status: Status;
  reason: string;
  /** What to do about it, when something needs doing. */
  nextStep?: string;
  /** Let off this requirement. */
  excused?: boolean;
  /** For deadlines that are done: the day it was handed in. */
  doneOn?: ISODate;
  /** Part of a program-wide issue, so it doesn't count against this subject. */
  programWide?: boolean;
}

export interface RuleResult {
  ruleId: string;
  status: Status;
  reason: string;
  nextStep?: string;
  programWide?: boolean;
}

/** One reason a participant or team needs attention, with what to do about it. */
export interface Flag {
  status: FlagStatus;
  reason: string;
  nextStep: string;
  requirementId?: string;
  ruleId?: string;
}

export interface SubjectStatus {
  status: Status;
  results: RequirementResult[];
  /** Admin-defined rules that flagged this subject. */
  ruleResults?: RuleResult[];
  /** Short reasons for anything not met/on track, for the dashboard. */
  flags: string[];
  /** The same as flags, each with its next step. */
  issues?: Flag[];
  /** Compared with a week ago. */
  trend?: "better" | "worse";
}

/** One of the organization's programs, for switching between them. */
export interface ProgramSummary {
  id: string;
  name: string;
  cohortName: string;
  startDate: ISODate;
  endDate: ISODate;
  participants: number;
  /** The program this person is working in. */
  current: boolean;
}

export interface NewProgram {
  name: string;
  template?: "blank" | "fellowship" | "hackathon" | "course";
  startDate?: ISODate;
  endDate?: ISODate;
}
