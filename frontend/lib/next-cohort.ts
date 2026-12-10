// Starting the program's next cohort, worked out in the browser the same way
// as backend/app/services/cohorts.py, for when the app runs without a backend.

import type { CohortData, ISODate, Requirement } from "./types";

export interface NewCohort {
  name: string;
  startDate: ISODate;
  endDate: ISODate;
  copyRequirements: boolean;
  copyEvents: boolean;
  /** Enroll everyone still active in the current cohort. */
  carryParticipants: boolean;
}

/** Problems the browser can spot before sending; the backend checks them too. */
export function nextCohortProblem(d: CohortData, c: NewCohort): string | undefined {
  if (!c.name.trim()) return "Enter a name for the new cohort.";
  if (c.name.trim().toLowerCase() === d.cohort.name.toLowerCase()) return "This program already has a cohort with this name.";
  if (!c.startDate || !c.endDate) return "Choose a start and an end date.";
  if (c.endDate <= c.startDate) return "The end date must be after the start date.";
  if (c.startDate <= d.cohort.startDate) return "The new cohort must start after this one.";
}

const DAY = 86_400_000;

function shift(date: ISODate, days: number): ISODate {
  return new Date(Date.parse(`${date}T00:00:00Z`) + days * DAY).toISOString().slice(0, 10);
}

export function startNextCohort(d: CohortData, c: NewCohort, newId: (prefix: string) => string): CohortData {
  const id = newId("cohort");
  const gap = Math.round((Date.parse(c.startDate) - Date.parse(d.cohort.startDate)) / DAY);
  const active = d.enrollments.filter((e) => e.status === "active");
  return {
    ...d,
    cohort: { id, programId: d.program.id, name: c.name.trim(), startDate: c.startDate, endDate: c.endDate },
    requirements: c.copyRequirements
      ? d.requirements.map(
          (r) =>
            ({
              ...r,
              id: newId("req"),
              params: "dueDate" in r.params ? { ...r.params, dueDate: shift(r.params.dueDate, gap) } : r.params,
            }) as Requirement,
        )
      : [],
    events: c.copyEvents
      ? d.events.map((e) => ({
          ...e,
          id: newId("ev"),
          cohortId: id,
          date: shift(e.date, gap),
          endDate: e.endDate && shift(e.endDate, gap),
          completed: false,
          checkinToken: newId("chk"),
        }))
      : [],
    enrollments: c.carryParticipants
      ? active.map((e) => ({ ...e, id: newId("enr"), cohortId: id, joinedAt: c.startDate, leftAt: undefined }))
      : [],
    people: c.carryParticipants ? d.people.filter((p) => active.some((e) => e.personId === p.id)) : [],
    teams: [],
    projects: [],
    memberships: [],
    attendance: [],
    completions: [],
    exemptions: [],
    notes: d.notes.filter((n) => n.subjectType === "partner"),
    nudges: [],
    records: [],
  };
}
