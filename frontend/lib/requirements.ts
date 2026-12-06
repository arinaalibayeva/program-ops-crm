// Helpers for showing requirements: membership, attendance counts and plain
// descriptions. Whether anyone meets a requirement is worked out only by the
// backend (backend/app/services/requirements.py); see lib/statuses.ts.

import { categoryPlural, takesAttendance } from "./events";
import type { CohortData, Enrollment, Requirement, Status } from "./types";

const STATUS_RANK: Record<Status, number> = {
  met: 0,
  excused: 0,
  not_judged: 0,
  on_track: 1,
  at_risk: 2,
  late: 3,
  cant_meet: 4,
};

export function worstStatus(statuses: Status[]): Status {
  return statuses.reduce<Status>(
    (worst, s) => (STATUS_RANK[s] > STATUS_RANK[worst] ? s : worst),
    "met",
  );
}

export function needsAttention(status: Status): boolean {
  return status === "at_risk" || status === "late" || status === "cant_meet";
}

/** Past due or impossible: the statuses that show in red. */
export function isBehind(status: Status | undefined): boolean {
  return status === "late" || status === "cant_meet";
}

// Who attended what, as a set, so checks stay quick when status is worked out
// for every person on many dates. Cached per attendance list.
const attendedSets = new WeakMap<CohortData["attendance"], Set<string>>();

export function didAttend(
  data: CohortData,
  eventId: string,
  enrollmentId: string,
): boolean {
  let set = attendedSets.get(data.attendance);
  if (!set) {
    set = new Set(data.attendance.map((a) => `${a.eventId}|${a.enrollmentId}`));
    attendedSets.set(data.attendance, set);
  }
  return set.has(`${eventId}|${enrollmentId}`);
}

// ---- Membership helpers ----

export function currentTeamId(
  data: CohortData,
  enrollmentId: string,
): string | undefined {
  return data.memberships.find(
    (m) => m.enrollmentId === enrollmentId && !m.endDate,
  )?.teamId;
}

/**
 * Everyone who was in the program on a given day: joined by then and not yet
 * left. Turnout for a past event is counted against these people, so someone
 * who joined later doesn't count as missing it.
 */
export function inProgramOn(data: CohortData, date: string): Set<string> {
  return new Set(
    data.enrollments
      .filter(
        (e) =>
          e.joinedAt <= date &&
          (e.leftAt ? e.leftAt > date : e.status === "active"),
      )
      .map((e) => e.id),
  );
}

export function activeMembers(data: CohortData, teamId: string): Enrollment[] {
  const ids = new Set(
    data.memberships
      .filter((m) => m.teamId === teamId && !m.endDate)
      .map((m) => m.enrollmentId),
  );
  return data.enrollments.filter((e) => ids.has(e.id) && e.status === "active");
}

/** Attendance across every event so far, whatever its category. */
export function attendanceSummary(
  data: CohortData,
  enrollmentId: string,
): { attended: number; total: number } {
  const past = data.events.filter(
    (e) => takesAttendance(e) && e.date < data.today,
  );
  const attended = past.filter((e) =>
    didAttend(data, e.id, enrollmentId),
  ).length;
  return { attended, total: past.length };
}

export function describeRequirement(
  req: Requirement,
  data: CohortData,
): string {
  switch (req.type) {
    case "attendance_min":
      return `Attend at least ${req.params.minCount} ${categoryPlural(req.params.category)}`;
    case "complete_by":
      return `Complete by ${req.params.dueDate}`;
    case "team_min_size":
      return `Team keeps at least ${req.params.minActive} active members`;
    case "record_by": {
      const type = data.recordTypes.find((t) => t.id === req.params.typeId);
      const name = req.params.minCount === 1 ? type?.singular : type?.name;
      return `At least ${req.params.minCount} ${name?.toLowerCase() ?? "records"} by ${req.params.dueDate}`;
    }
    case "field_check":
      return describeFieldCheck(req, data);
  }
}

/** "Paid deposit is ticked", from a field_check requirement. */
export function describeFieldCheck(
  req: Extract<Requirement, { type: "field_check" }>,
  data: CohortData,
): string {
  const label = data.fields.find((f) => f.id === req.params.fieldId)?.label ?? "A field";
  return req.params.check === "checked"
    ? `${label} is ticked`
    : req.params.check === "is"
      ? `${label} is ${req.params.value ?? ""}`
      : `${label} is filled in`;
}
