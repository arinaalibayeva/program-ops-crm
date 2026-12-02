"use client";

// Pages read data and call actions through useCohort(). Each action updates
// the screen right away, then sends the change to the API and swaps in the
// saved cohort it returns, with its statuses.

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { SignInRequired, api, goToSignIn, setCohortVersion } from "./api";
import { applyPatch, isPatch, type PatchReply } from "./patch";
import { setTimeFormat } from "./clock";
import type { Setup } from "./workspace";
import { applyDraft, type ParticipantDraft } from "./participant-draft";
import * as records from "./record-actions";
import type { ImportRequest, ImportResult } from "./importing";
import type { NewProgram } from "./types";
import type {
  NewCalculation,
  NewRecordField,
  NewRecordForm,
  NewRecordType,
  NewRule,
} from "./record-actions";
import { startNextCohort as nextCohort, type NewCohort } from "./next-cohort";
import * as teams from "./team-actions";
import { todayIn } from "./time";
import type {
  CohortData,
  FieldDefinition,
  FieldValue,
  Note,
  NoteSubject,
  Partner,
  PartnerContact,
  ProgramEvent,
  Requirement,
  SubjectStatus,
} from "./types";

const PAST_COHORT = "You're looking at a past cohort. Go back to the current one to make changes.";

/** For something added a moment ago, until the backend sends its status back. */
const NO_STATUS_YET: SubjectStatus = { status: "on_track", results: [], flags: [] };

/** One of the organization's cohorts, for choosing which to look at. */
export interface CohortSummary {
  id: string;
  name: string;
  startDate: string;
  endDate: string;
  /** The one the app shows and changes. */
  current: boolean;
}

/** Stands in until the cohort loads; nothing is shown before then. */
const NOT_LOADED: CohortData = {
  program: { id: "", name: "" },
  cohort: { id: "", programId: "", name: "", startDate: "", endDate: "" },
  today: "",
  people: [],
  enrollments: [],
  projects: [],
  teams: [],
  memberships: [],
  events: [],
  attendance: [],
  requirements: [],
  completions: [],
  exemptions: [],
  fields: [],
  partners: [],
  staff: [],
  notes: [],
  recordTypes: [],
  records: [],
  calculations: [],
  rules: [],
  forms: [],
};

export type NewEvent = Omit<ProgramEvent, "id" | "cohortId" | "checkinToken">;

export type NewPartner = Pick<Partner, "name" | "website" | "description" | "ownerId">;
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

interface CohortContextValue {
  data: CohortData;
  participantStatuses: Map<string, SubjectStatus>;
  teamStatuses: Map<string, SubjectStatus>;
  toggleAttendance: (eventId: string, enrollmentId: string) => void;
  toggleCompletion: (requirementId: string, subjectId: string) => void;
  /** Excuses a participant or team from a requirement; no reason given takes the excuse back. */
  setExemption: (requirementId: string, subjectId: string, reason: string | undefined) => void;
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
  addNudge: (subjectId: string, requirementId?: string) => void;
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

const CohortContext = createContext<CohortContextValue | null>(null);

function newId(prefix: string): string {
  return `${prefix}-${Math.random().toString(36).slice(2, 10)}`;
}

/** Hard to guess, for links shared outside the admin. */
function newToken(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(12));
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

export function CohortProvider({ children }: { children: React.ReactNode }) {
  const [data, setData] = useState<CohortData>(NOT_LOADED);
  // Before anything renders a time, so every page writes times the same way.
  setTimeFormat(data.organization?.setup?.timeFormat);
  const [loaded, setLoaded] = useState(false);
  const [loadError, setLoadError] = useState<string>();
  const [syncError, setSyncError] = useState<string>();

  // A past cohort being looked at. Changes always go to the current cohort,
  // so nothing can be changed until going back to it.
  const [viewing, setViewing] = useState<CohortSummary>();
  const readOnly = useRef(false);

  /** Applies a change on screen, unless a past cohort is open. */
  const change = useCallback((update: (d: CohortData) => CohortData) => {
    if (readOnly.current) {
      setSyncError(PAST_COHORT);
      return;
    }
    setData(update);
  }, []);

  // The cohort as the server last confirmed it: patches apply to this, not to
  // the screen, which may also show changes still on their way.
  const confirmed = useRef<CohortData | undefined>(undefined);

  /** Shows the cohort the server sent, unless a newer one already arrived
   *  (replies to changes sent together can come back in any order). */
  const accept = useCallback((saved: CohortData) => {
    const last = confirmed.current;
    if (last && last.cohort.id === saved.cohort.id && (saved.version ?? 0) < (last.version ?? 0)) return;
    confirmed.current = saved;
    setCohortVersion(saved.version);
    if (!readOnly.current) setData(saved);
  }, []);

  const load = useCallback(() => {
    setLoadError(undefined);
    api<CohortData>("/cohort")
      .then((saved) => {
        readOnly.current = false;
        setViewing(undefined);
        confirmed.current = undefined;
        accept(saved);
        setLoaded(true);
      })
      .catch((e: Error) => {
        if (e instanceof SignInRequired) goToSignIn();
        else setLoadError(e.message);
      });
  }, [accept]);

  /** Catches up with the whole cohort, after a refusal or a patch that doesn't fit. */
  const refresh = useCallback(() => {
    api<CohortData>("/cohort").then(accept).catch(() => {});
  }, [accept]);

  /** Sends a change to the backend and shows what it saved: usually only what
   *  changed, applied to the last confirmed cohort. If it's refused (also when
   *  someone else changed the same thing first), says why and reloads so the
   *  screen matches the database again. */
  const sync = useCallback(
    (request: () => Promise<CohortData | PatchReply>) => {
      if (readOnly.current) return;
      request()
        .then((reply) => {
          if (!isPatch(reply)) return accept(reply);
          const last = confirmed.current;
          if (last && (last.version ?? 0) === reply.base) accept(applyPatch(last, reply));
          else if (!last || (last.version ?? 0) < reply.version) refresh();
          // Otherwise a newer cohort already arrived, which includes this change.
        })
        .catch((e: Error) => {
          if (e instanceof SignInRequired) return goToSignIn();
          setSyncError(e.message);
          refresh();
        });
    },
    [accept, refresh],
  );

  useEffect(() => {
    load();
  }, [load]);

  const viewCohort = useCallback(
    async (cohort: CohortSummary) => {
      if (cohort.current) return load();
      const past = await api<CohortData>(`/cohorts/${cohort.id}`);
      readOnly.current = true;
      setViewing(cohort);
      setData(past);
    },
    [load],
  );

  /** Shows another program's cohort; everything else then works on it. */
  const switchTo = useCallback(
    (next: CohortData) => {
      readOnly.current = false;
      setViewing(undefined);
      confirmed.current = undefined;
      accept(next);
    },
    [accept],
  );

  const createProgram = useCallback(
    async (program: NewProgram) => switchTo(await api<CohortData>("/programs", { body: program })),
    [switchTo],
  );

  const openProgram = useCallback(
    async (programId: string) =>
      switchTo(await api<CohortData>(`/programs/${programId}/open`, { method: "POST" })),
    [switchTo],
  );

  // Move to the new day when the date changes where the program runs, for
  // pages left open overnight. Checked every minute and on coming back to the
  // tab; each new date is fetched once, so a wrong computer clock can't loop.
  const lastDateTried = useRef<string>(undefined);
  const timezone = data.organization?.timezone;
  useEffect(() => {
    if (!loaded || data.demo || !timezone || viewing) return;
    const zone = timezone;
    function check() {
      const now = todayIn(zone);
      if (now !== data.today && now !== lastDateTried.current) {
        lastDateTried.current = now;
        load();
      }
    }
    const timer = setInterval(check, 60_000);
    window.addEventListener("focus", check);
    document.addEventListener("visibilitychange", check);
    return () => {
      clearInterval(timer);
      window.removeEventListener("focus", check);
      document.removeEventListener("visibilitychange", check);
    };
  }, [loaded, data.demo, data.today, timezone, viewing, load]);

  // Statuses come from the backend with the data (see lib/statuses.ts). A change
  // shows right away and its statuses follow when the backend replies.
  const { enrollments, teams: teamList, statuses } = data;
  const participantStatuses = useMemo(() => {
    const map = new Map<string, SubjectStatus>();
    for (const e of enrollments) {
      if (e.status === "active") map.set(e.id, statuses?.participants[e.id] ?? NO_STATUS_YET);
    }
    return map;
  }, [enrollments, statuses]);

  const teamStatuses = useMemo(
    () => new Map(teamList.map((t) => [t.id, statuses?.teams[t.id] ?? NO_STATUS_YET])),
    [teamList, statuses],
  );

  const toggleAttendance = useCallback((eventId: string, enrollmentId: string) => {
    change((d) => {
      const exists = d.attendance.some(
        (a) => a.eventId === eventId && a.enrollmentId === enrollmentId,
      );
      return {
        ...d,
        attendance: exists
          ? d.attendance.filter(
              (a) => !(a.eventId === eventId && a.enrollmentId === enrollmentId),
            )
          : [...d.attendance, { eventId, enrollmentId, source: "manual" }],
      };
    });
    sync(() => api("/attendance/toggle", { body: { eventId, enrollmentId } }));
  }, [change, sync]);

  const toggleCompletion = useCallback((requirementId: string, subjectId: string) => {
    change((d) => {
      const exists = d.completions.some(
        (c) => c.requirementId === requirementId && c.subjectId === subjectId,
      );
      return {
        ...d,
        completions: exists
          ? d.completions.filter(
              (c) => !(c.requirementId === requirementId && c.subjectId === subjectId),
            )
          : [...d.completions, { requirementId, subjectId, completedAt: d.today }],
      };
    });
    sync(() => api("/completions/toggle", { body: { requirementId, subjectId } }));
  }, [change, sync]);

  const setExemption = useCallback((requirementId: string, subjectId: string, reason: string | undefined) => {
    change((d) => {
      const others = d.exemptions.filter((x) => !(x.requirementId === requirementId && x.subjectId === subjectId));
      return {
        ...d,
        exemptions:
          reason === undefined ? others : [...others, { requirementId, subjectId, reason: reason.trim() || undefined }],
      };
    });
    sync(() =>
      api("/exemptions", { method: "PUT", body: { requirementId, subjectId, excused: reason !== undefined, reason } }),
    );
  }, [change, sync]);

  const updateParticipant = useCallback(
    (enrollmentId: string, draft: ParticipantDraft) => {
      change((d) => applyDraft(d, enrollmentId, draft));
      sync(() => api(`/participants/${enrollmentId}`, { method: "PUT", body: draft }));
    },
    [change, sync],
  );

  const addParticipants = useCallback(
    async (rows: NewParticipant[]) => {
      if (readOnly.current) throw new Error(PAST_COHORT);
      const result = await api<{ added: number; data: CohortData }>("/participants", {
        body: { rows },
      });
      accept(result.data);
      return result.added;
    },
    [accept],
  );

  const importList = useCallback(
    async (body: ImportRequest) => {
      if (readOnly.current) throw new Error(PAST_COHORT);
      const result = await api<ImportResult>("/import/run", { body });
      accept(result.data);
      return result;
    },
    [accept],
  );

  const syncSource = useCallback(
    async (sourceId: string) => {
      if (readOnly.current) throw new Error(PAST_COHORT);
      const result = await api<ImportResult>(`/import/sources/${sourceId}/sync`, { method: "POST" });
      accept(result.data);
      return result;
    },
    [accept],
  );

  const addEvent = useCallback<CohortContextValue["addEvent"]>((event) => {
    change((d) => {
      const id = newId("ev");
      const newEvent: ProgramEvent = {
        ...event,
        id,
        cohortId: d.cohort.id,
        checkinToken: newId("chk"),
      };
      return {
        ...d,
        events: [...d.events, newEvent].sort((a, b) => a.date.localeCompare(b.date)),
      };
    });
    sync(() => api("/events", { body: event }));
  }, [change, sync]);

  const updateEvent = useCallback<CohortContextValue["updateEvent"]>((id, event) => {
    change((d) => ({
      ...d,
      events: d.events
        .map((e) => (e.id === id ? { ...e, ...event } : e))
        .sort((a, b) => a.date.localeCompare(b.date)),
    }));
    // Undefined means "clear this"; JSON would leave it out, so it's sent as null.
    const body = Object.fromEntries(Object.entries(event).map(([k, v]) => [k, v ?? null]));
    sync(() => api(`/events/${id}`, { method: "PATCH", body }));
  }, [change, sync]);

  const deleteEvent = useCallback((id: string) => {
    change((d) => records.deleteEvent(d, id));
    sync(() => api(`/events/${id}`, { method: "DELETE" }));
  }, [change, sync]);

  const addRequirement = useCallback((req: Omit<Requirement, "id">) => {
    change((d) => ({
      ...d,
      requirements: [...d.requirements, { ...req, id: newId("req") } as Requirement],
    }));
    sync(() => api("/requirements", { body: req }));
  }, [change, sync]);

  const updateRequirement = useCallback((req: Requirement) => {
    change((d) => ({ ...d, requirements: d.requirements.map((r) => (r.id === req.id ? req : r)) }));
    const { id, ...body } = req;
    sync(() => api(`/requirements/${id}`, { method: "PUT", body }));
  }, [change, sync]);

  const deleteRequirement = useCallback((id: string) => {
    change((d) => ({
      ...d,
      requirements: d.requirements.filter((r) => r.id !== id),
      completions: d.completions.filter((c) => c.requirementId !== id),
      exemptions: d.exemptions.filter((x) => x.requirementId !== id),
    }));
    sync(() => api(`/requirements/${id}`, { method: "DELETE" }));
  }, [change, sync]);

  const addField = useCallback((field: Omit<FieldDefinition, "id">) => {
    change((d) => ({ ...d, fields: [...d.fields, { ...field, id: newId("field") }] }));
    sync(() => api("/fields", { body: field }));
  }, [change, sync]);

  const updateField = useCallback<CohortContextValue["updateField"]>((id, patch) => {
    change((d) => ({
      ...d,
      fields: d.fields.map((f) => (f.id === id ? { ...f, ...patch } : f)),
    }));
    sync(() => api(`/fields/${id}`, { method: "PATCH", body: patch }));
  }, [change, sync]);

  const moveField = useCallback((id: string, toIndex: number) => {
    change((d) => {
      const fields = [...d.fields];
      const from = fields.findIndex((f) => f.id === id);
      if (from === -1 || from === toIndex) return d;
      const [field] = fields.splice(from, 1);
      fields.splice(toIndex, 0, field);
      return { ...d, fields };
    });
    sync(() => api(`/fields/${id}/move`, { body: { toIndex } }));
  }, [change, sync]);

  // Permanent: also removes every participant's value for the field.
  const deleteField = useCallback((id: string) => {
    change((d) => ({
      ...d,
      fields: d.fields.filter((f) => f.id !== id),
      enrollments: d.enrollments.map((e) => {
        if (!e.fields || !(id in e.fields)) return e;
        const fields = { ...e.fields };
        delete fields[id];
        return { ...e, fields };
      }),
    }));
    sync(() => api(`/fields/${id}`, { method: "DELETE" }));
  }, [change, sync]);

  const addNudge = useCallback<CohortContextValue["addNudge"]>((subjectId, requirementId) => {
    const id = newId("nudge");
    change((d) => ({
      ...d,
      nudges: [...(d.nudges ?? []), { id, subjectId, requirementId, sentOn: d.today }],
    }));
    sync(() => api("/nudges", { body: { id, subjectId, requirementId } }));
  }, [change, sync]);

  const addNote = useCallback<CohortContextValue["addNote"]>((subjectType, subjectId, body, followUpDate) => {
    const id = newId("note");
    const note: Note = {
      id,
      subjectType,
      subjectId,
      body: body.trim(),
      followUpDate,
      followUpDone: false,
      createdAt: new Date().toISOString(),
    };
    change((d) => ({ ...d, notes: [note, ...d.notes] }));
    sync(() => api("/notes", { body: { id, subjectType, subjectId, body, followUpDate } }));
  }, [change, sync]);

  const updateNote = useCallback<CohortContextValue["updateNote"]>((id, patch) => {
    change((d) => ({
      ...d,
      notes: d.notes.map((n) => {
        if (n.id !== id) return n;
        const next = { ...n, ...patch, followUpDate: "followUpDate" in patch ? (patch.followUpDate ?? undefined) : n.followUpDate };
        return patch.body === undefined
          ? next
          : { ...next, body: patch.body.trim(), updatedAt: new Date().toISOString() };
      }),
    }));
    sync(() => api(`/notes/${id}`, { method: "PATCH", body: patch }));
  }, [change, sync]);

  const deleteNote = useCallback((id: string) => {
    change((d) => ({ ...d, notes: d.notes.filter((n) => n.id !== id) }));
    sync(() => api(`/notes/${id}`, { method: "DELETE" }));
  }, [change, sync]);

  const addPartner = useCallback((partner: NewPartner) => {
    const id = newId("partner");
    change((d) => ({ ...d, partners: [...d.partners, { ...partner, id, programId: d.program.id, contacts: [] }] }));
    sync(() => api("/partners", { body: { id, ...partner } }));
    return id;
  }, [change, sync]);

  const addTeam = useCallback((name: string) => {
    const id = newId("team");
    change((d) => ({ ...d, teams: [...d.teams, { id, cohortId: d.cohort.id, name: name.trim() }] }));
    sync(() => api("/teams", { body: { id, name } }));
    return id;
  }, [change, sync]);

  const renameTeam = useCallback((teamId: string, name: string) => {
    change((d) => teams.renameTeam(d, teamId, name));
    sync(() => api(`/teams/${teamId}`, { method: "PATCH", body: { name } }));
  }, [change, sync]);

  const setTeamMembers = useCallback((teamId: string, enrollmentIds: string[]) => {
    change((d) => teams.setTeamMembers(d, teamId, enrollmentIds));
    sync(() => api(`/teams/${teamId}/members`, { method: "PUT", body: { enrollmentIds } }));
  }, [change, sync]);

  const deleteTeam = useCallback((teamId: string) => {
    change((d) => teams.deleteTeam(d, teamId));
    sync(() => api(`/teams/${teamId}`, { method: "DELETE" }));
  }, [change, sync]);

  const startNextCohort = useCallback((cohort: NewCohort) => {
    change((d) => nextCohort(d, cohort, newId));
    sync(() => api("/cohorts", { body: cohort }));
  }, [change, sync]);

  const updateSettings = useCallback((patch: SettingsPatch) => {
    change((d) => ({
      ...d,
      organization: d.organization && {
        ...d.organization,
        ...(patch.organizationName !== undefined && { name: patch.organizationName.trim() }),
        ...(patch.timezone !== undefined && { timezone: patch.timezone }),
      },
      program: { ...d.program, ...(patch.programName !== undefined && { name: patch.programName.trim() }) },
      cohort: {
        ...d.cohort,
        ...(patch.cohortName !== undefined && { name: patch.cohortName.trim() }),
        ...(patch.startDate !== undefined && { startDate: patch.startDate }),
        ...(patch.endDate !== undefined && { endDate: patch.endDate }),
      },
    }));
    sync(() => api("/settings", { method: "PATCH", body: patch }));
  }, [change, sync]);

  const updateSetup = useCallback((setup: Setup) => {
    change((d) => ({ ...d, organization: d.organization && { ...d.organization, setup } }));
    sync(() => api("/settings", { method: "PATCH", body: { setup } }));
  }, [change, sync]);

  const updatePartner = useCallback((id: string, patch: Partial<NewPartner>) => {
    change((d) => ({
      ...d,
      partners: d.partners.map((p) => (p.id === id ? { ...p, ...patch } : p)),
    }));
    // Undefined means "clear this"; JSON would leave it out, so it's sent as null.
    const body = Object.fromEntries(Object.entries(patch).map(([k, v]) => [k, v ?? null]));
    sync(() => api(`/partners/${id}`, { method: "PATCH", body }));
  }, [change, sync]);

  const addContact = useCallback((partnerId: string, contact: NewContact) => {
    const id = newId("contact");
    change((d) => ({
      ...d,
      partners: d.partners.map((p) =>
        p.id === partnerId ? { ...p, contacts: [...p.contacts, { ...contact, id }] } : p,
      ),
    }));
    sync(() => api(`/partners/${partnerId}/contacts`, { body: { id, ...contact } }));
  }, [change, sync]);

  const deleteContact = useCallback((partnerId: string, contactId: string) => {
    change((d) => ({
      ...d,
      partners: d.partners.map((p) =>
        p.id === partnerId ? { ...p, contacts: p.contacts.filter((c) => c.id !== contactId) } : p,
      ),
    }));
    sync(() => api(`/partner-contacts/${contactId}`, { method: "DELETE" }));
  }, [change, sync]);

  const setProjectPartner = useCallback((projectId: string, partnerId: string | undefined) => {
    change((d) => ({
      ...d,
      projects: d.projects.map((p) => (p.id === projectId ? { ...p, partnerId } : p)),
    }));
    sync(() => api(`/projects/${projectId}/partner`, { method: "PUT", body: { partnerId: partnerId ?? null } }));
  }, [change, sync]);

  const setTeamOwner = useCallback((teamId: string, ownerId: string | undefined) => {
    change((d) => ({
      ...d,
      teams: d.teams.map((t) => (t.id === teamId ? { ...t, ownerId } : t)),
    }));
    sync(() => api(`/teams/${teamId}/owner`, { method: "PUT", body: { ownerId: ownerId ?? null } }));
  }, [change, sync]);

  // ---- Custom record types ----
  // Each applies the change here, then sends it with the same id so the
  // backend's copy matches and pages can link to it straight away.

  const addRecordType = useCallback((input: NewRecordType) => {
    const id = newId("rt");
    change((d) => records.addRecordType(d, id, input));
    sync(() => api("/record-types", { body: { id, ...input } }));
    return id;
  }, [change, sync]);

  const updateRecordType = useCallback((id: string, patch: Partial<NewRecordType>) => {
    change((d) => records.updateRecordType(d, id, patch));
    sync(() => api(`/record-types/${id}`, { method: "PATCH", body: patch }));
  }, [change, sync]);

  const deleteRecordType = useCallback((id: string) => {
    change((d) => records.deleteRecordType(d, id));
    sync(() => api(`/record-types/${id}`, { method: "DELETE" }));
  }, [change, sync]);

  const addRecordField = useCallback((typeId: string, field: NewRecordField) => {
    const id = newId("rf");
    change((d) => records.addRecordField(d, typeId, id, field));
    sync(() => api(`/record-types/${typeId}/fields`, { body: { id, ...field } }));
    return id;
  }, [change, sync]);

  const updateRecordField = useCallback(
    (typeId: string, fieldId: string, patch: Partial<NewRecordField>) => {
      change((d) => records.updateRecordField(d, typeId, fieldId, patch));
      sync(() => api(`/record-fields/${fieldId}`, { method: "PATCH", body: patch }));
    },
    [change, sync],
  );

  const moveRecordField = useCallback((typeId: string, fieldId: string, toIndex: number) => {
    change((d) => records.moveRecordField(d, typeId, fieldId, toIndex));
    sync(() => api(`/record-fields/${fieldId}/move`, { body: { toIndex } }));
  }, [change, sync]);

  const deleteRecordField = useCallback((typeId: string, fieldId: string) => {
    change((d) => records.deleteRecordField(d, typeId, fieldId));
    sync(() => api(`/record-fields/${fieldId}`, { method: "DELETE" }));
  }, [change, sync]);

  const addRecord = useCallback((typeId: string, values: Record<string, FieldValue>) => {
    const id = newId("rec");
    change((d) => records.addRecord(d, id, typeId, values));
    sync(() => api("/records", { body: { id, typeId, values } }));
    return id;
  }, [change, sync]);

  const updateRecord = useCallback((id: string, values: Record<string, FieldValue>) => {
    change((d) => records.updateRecord(d, id, values));
    sync(() => api(`/records/${id}`, { method: "PUT", body: { values } }));
  }, [change, sync]);

  const deleteRecord = useCallback((id: string) => {
    change((d) => records.deleteRecord(d, id));
    sync(() => api(`/records/${id}`, { method: "DELETE" }));
  }, [change, sync]);

  const addCalculation = useCallback((calc: NewCalculation) => {
    const id = newId("calc");
    change((d) => records.addCalculation(d, id, calc));
    sync(() => api("/calculations", { body: { id, ...calc } }));
    return id;
  }, [change, sync]);

  const deleteCalculation = useCallback((id: string) => {
    change((d) => records.deleteCalculation(d, id));
    sync(() => api(`/calculations/${id}`, { method: "DELETE" }));
  }, [change, sync]);

  const addRule = useCallback((rule: NewRule) => {
    const id = newId("rule");
    change((d) => records.addRule(d, id, rule));
    sync(() => api("/rules", { body: { id, ...rule } }));
  }, [change, sync]);

  const deleteRule = useCallback((id: string) => {
    change((d) => records.deleteRule(d, id));
    sync(() => api(`/rules/${id}`, { method: "DELETE" }));
  }, [change, sync]);

  const addForm = useCallback((form: NewRecordForm) => {
    const id = newId("form");
    const token = newToken();
    change((d) => records.addForm(d, id, token, form));
    sync(() => api("/forms", { body: { id, token, ...form } }));
    return id;
  }, [change, sync]);

  const updateForm = useCallback((id: string, patch: Partial<NewRecordForm>) => {
    change((d) => records.updateForm(d, id, patch));
    sync(() => api(`/forms/${id}`, { method: "PATCH", body: patch }));
  }, [change, sync]);

  const deleteForm = useCallback((id: string) => {
    change((d) => records.deleteForm(d, id));
    sync(() => api(`/forms/${id}`, { method: "DELETE" }));
  }, [change, sync]);

  const reset = useCallback(() => {
    if (readOnly.current) return setSyncError(PAST_COHORT);
    sync(() => api("/reset", { method: "POST" }));
  }, [sync]);

  const value: CohortContextValue = {
    data,
    participantStatuses,
    teamStatuses,
    toggleAttendance,
    toggleCompletion,
    setExemption,
    updateParticipant,
    addParticipants,
    importList,
    syncSource,
    addEvent,
    updateEvent,
    deleteEvent,
    addRequirement,
    updateRequirement,
    deleteRequirement,
    addField,
    updateField,
    moveField,
    deleteField,
    addNote,
    addNudge,
    updateNote,
    deleteNote,
    addPartner,
    updatePartner,
    addContact,
    deleteContact,
    setProjectPartner,
    setTeamOwner,
    addTeam,
    renameTeam,
    setTeamMembers,
    deleteTeam,
    updateSettings,
    updateSetup,
    startNextCohort,
    createProgram,
    openProgram,
    addRecordType,
    updateRecordType,
    deleteRecordType,
    addRecordField,
    updateRecordField,
    moveRecordField,
    deleteRecordField,
    addRecord,
    updateRecord,
    deleteRecord,
    addCalculation,
    deleteCalculation,
    addRule,
    deleteRule,
    addForm,
    updateForm,
    deleteForm,
    reset,
    viewing,
    viewCohort,
    syncError,
    clearSyncError: () => setSyncError(undefined),
  };

  if (!loaded) {
    return (
      <div className="flex min-h-screen items-center justify-center p-6 text-center text-sm text-muted-foreground">
        {loadError ? (
          <div className="space-y-2">
            <p>Couldn&apos;t reach the server: {loadError}</p>
            <button type="button" onClick={load} className="font-medium text-foreground underline">
              Try again
            </button>
          </div>
        ) : (
          "Loading…"
        )}
      </div>
    );
  }

  return <CohortContext.Provider value={value}>{children}</CohortContext.Provider>;
}

export function useCohort(): CohortContextValue {
  const ctx = useContext(CohortContext);
  if (!ctx) throw new Error("useCohort must be used inside <CohortProvider>");
  return ctx;
}

// ---- Convenience selectors ----

export function usePeopleIndex() {
  const { data } = useCohort();
  return useMemo(() => {
    const personById = new Map(data.people.map((p) => [p.id, p]));
    const enrollmentById = new Map(data.enrollments.map((e) => [e.id, e]));
    const teamById = new Map(data.teams.map((t) => [t.id, t]));
    const projectById = new Map(data.projects.map((p) => [p.id, p]));
    const partnerById = new Map(data.partners.map((p) => [p.id, p]));
    const personFor = (enrollmentId: string) => {
      const e = enrollmentById.get(enrollmentId);
      return e ? personById.get(e.personId) : undefined;
    };
    return { personById, enrollmentById, teamById, projectById, partnerById, personFor };
  }, [data]);
}
