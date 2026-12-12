// What the store offers pages through useCohort(), and the shapes its actions take.

import type { ImportRequest, ImportResult } from "../importing";
import type { NewCohort } from "../next-cohort";
import type { ParticipantDraft } from "../participant-draft";
import type {
  NewCalculation,
  NewRecordField,
  NewRecordForm,
  NewRecordType,
  NewRule,
} from "../record-actions";
import type {
  CohortData,
  FieldDefinition,
  FieldValue,
  NewProgram,
  Note,
  NoteSubject,
  Partner,
  PartnerContact,
  ProgramEvent,
  Requirement,
  SubjectStatus,
} from "../types";
import type { Setup } from "../workspace";

/** One of the organization's cohorts, for choosing which to look at. */
export interface CohortSummary {
  id: string;
  name: string;
  startDate: string;
  endDate: string;
  /** The one the app shows and changes. */
  current: boolean;
}

export type NewEvent = Omit<ProgramEvent, "id" | "cohortId" | "checkinToken">;

export type NewPartner = Pick<Partner, "name" | "website" | "description" | "ownerId" | "stage" | "checklist">;
export type NewContact = Omit<PartnerContact, "id">;
export type NotePatch = Partial<Pick<Note, "body" | "followUpDone">> & { followUpDate?: string | null };

/** Program settings a manager can change; only the fields given change. */
export interface SettingsPatch {
  organizationName?: string;
  programName?: string;
  cohortName?: string;
  startDate?: string;
  endDate?: string;
  timezone?: string;
}

export interface NewParticipant {
  name: string;
  email: string;
  team?: string;
  fields?: Record<string, FieldValue>;
}

export interface CohortContextValue {
  data: CohortData;
  participantStatuses: Map<string, SubjectStatus>;
  teamStatuses: Map<string, SubjectStatus>;
  toggleAttendance: (eventId: string, enrollmentId: string) => void;
  toggleCompletion: (requirementId: string, subjectId: string) => void;
  /** Excuses a participant or team from a requirement, until a day or for good;
   *  no reason given takes the excuse back. */
  setExemption: (requirementId: string, subjectId: string, reason: string | undefined, until?: string) => void;
  /** Says attendance for an event is complete: everyone not marked was absent. */
  setAttendanceTaken: (eventId: string, taken: boolean) => void;
  /** A new private page link for a participant or team; the old one stops working. */
  newPageLink: (kind: "participant" | "team", id: string) => void;
  /** A new check-in code and link for an event; the old ones stop working. */
  newCheckinCode: (eventId: string) => void;
  updateParticipant: (enrollmentId: string, draft: ParticipantDraft) => void;
  /** Resolves to how many people were added (people already enrolled are skipped). */
  addParticipants: (rows: NewParticipant[]) => Promise<number>;
  /** Brings in a list of people, teams or events: new ones added, ones already here updated. */
  importList: (body: ImportRequest) => Promise<ImportResult>;
  /** Imports a kept-in-sync Google Sheet again. */
  syncSource: (sourceId: string) => Promise<ImportResult>;
  addEvent: (event: NewEvent) => void;
  /** Merges the given fields into the event; fields not passed are kept. */
  updateEvent: (id: string, event: Partial<NewEvent>) => void;
  /** Also removes its attendance and unlinks records that point at it. */
  deleteEvent: (id: string) => void;
  addRequirement: (req: Omit<Requirement, "id">) => void;
  /** Name and settings only; what it applies to and its kind stay fixed. */
  updateRequirement: (req: Requirement) => void;
  deleteRequirement: (id: string) => void;
  addField: (field: Omit<FieldDefinition, "id">) => void;
  updateField: (id: string, patch: Partial<Omit<FieldDefinition, "id">>) => void;
  moveField: (id: string, toIndex: number) => void;
  deleteField: (id: string) => void;
  addNote: (subjectType: NoteSubject, subjectId: string, body: string, followUpDate?: string) => void;
  /** Record when a reminder draft was opened; mailto links cannot confirm delivery. */
  addNudge: (subjectId: string, requirementId?: string, followUpOn?: string) => void;
  /** Closes a nudge by hand as sorted. */
  closeNudge: (id: string) => void;
  updateNote: (id: string, patch: NotePatch) => void;
  deleteNote: (id: string) => void;
  /** Returns the new partner's id so pages can open it. */
  addPartner: (partner: NewPartner) => string;
  updatePartner: (id: string, patch: Partial<NewPartner>) => void;
  addContact: (partnerId: string, contact: NewContact) => void;
  deleteContact: (partnerId: string, contactId: string) => void;
  setProjectPartner: (projectId: string, partnerId: string | undefined) => void;
  setTeamOwner: (teamId: string, ownerId: string | undefined) => void;
  /** Returns the new team's id so pages can open it. */
  addTeam: (name: string) => string;
  renameTeam: (teamId: string, name: string) => void;
  /** Makes these the team's members; others leave it, and people added leave their old team. */
  setTeamMembers: (teamId: string, enrollmentIds: string[]) => void;
  /** Its members stay in the cohort without a team. */
  deleteTeam: (teamId: string) => void;
  /** Managers only; the backend refuses anyone else. */
  updateSettings: (patch: SettingsPatch) => void;
  /** Managers only: the words, features and time format chosen at sign-up. */
  updateSetup: (setup: Setup) => void;
  /** Managers only. The app then shows the new cohort; the old one's data is kept. */
  startNextCohort: (cohort: NewCohort) => void;
  // Custom record types. Adds return the new id so pages can open it.
  addRecordType: (input: NewRecordType) => string;
  updateRecordType: (id: string, patch: Partial<NewRecordType>) => void;
  deleteRecordType: (id: string) => void;
  addRecordField: (typeId: string, field: NewRecordField) => string;
  updateRecordField: (typeId: string, fieldId: string, patch: Partial<NewRecordField>) => void;
  moveRecordField: (typeId: string, fieldId: string, toIndex: number) => void;
  deleteRecordField: (typeId: string, fieldId: string) => void;
  addRecord: (typeId: string, values: Record<string, FieldValue>) => string;
  /** Replaces the record's values. */
  updateRecord: (id: string, values: Record<string, FieldValue>) => void;
  deleteRecord: (id: string) => void;
  addCalculation: (calc: NewCalculation) => string;
  deleteCalculation: (id: string) => void;
  addRule: (rule: NewRule) => void;
  deleteRule: (id: string) => void;
  addForm: (form: NewRecordForm) => string;
  updateForm: (id: string, patch: Partial<NewRecordForm>) => void;
  deleteForm: (id: string) => void;
  reset: () => void;
  /** Set while a past cohort is open to look at; nothing can be changed then. */
  viewing?: CohortSummary;
  /** Opens a cohort to look at, or goes back to the current one. */
  viewCohort: (cohort: CohortSummary) => Promise<void>;
  /** Adds a program with its first cohort and switches to it. */
  createProgram: (program: NewProgram) => Promise<void>;
  /** Switches to another of the organization's programs. */
  openProgram: (programId: string) => Promise<void>;
  /** The last change the backend refused, shown until dismissed. */
  syncError?: string;
  clearSyncError: () => void;
}
