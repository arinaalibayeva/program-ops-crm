// Changes to teams, applied in the browser the same way the backend applies
// them (backend/app/services/actions.py), so the screen updates straight away.

import { unlinkRecords } from "./record-actions";
import type { CohortData, TeamMembership } from "./types";

/** Ends a membership today. One that started today never really happened, so it goes. */
function close(m: TeamMembership, today: string): TeamMembership | undefined {
  return m.startDate >= today ? undefined : { ...m, endDate: today };
}

export function renameTeam(d: CohortData, teamId: string, name: string): CohortData {
  return { ...d, teams: d.teams.map((t) => (t.id === teamId ? { ...t, name: name.trim() } : t)) };
}

/** Makes these people the team's members. People taken off leave today; people
 *  added leave their old team today and join this one. */
export function setTeamMembers(d: CohortData, teamId: string, enrollmentIds: string[]): CohortData {
  const wanted = new Set(enrollmentIds);
  const staying = new Set<string>();
  const memberships: TeamMembership[] = [];
  for (const m of d.memberships) {
    const affected = !m.endDate && (m.teamId === teamId || wanted.has(m.enrollmentId));
    if (!affected) {
      memberships.push(m);
    } else if (m.teamId === teamId && wanted.has(m.enrollmentId)) {
      staying.add(m.enrollmentId);
      memberships.push(m);
    } else {
      const closed = close(m, d.today);
      if (closed) memberships.push(closed);
    }
  }
  for (const id of [...wanted].sort()) {
    if (!staying.has(id)) memberships.push({ enrollmentId: id, teamId, startDate: d.today });
  }
  return { ...d, memberships };
}

/** Removes the team and everything about it. Its members stay, without a team. */
export function deleteTeam(d: CohortData, teamId: string): CohortData {
  const next = unlinkRecords(d, "team", teamId);
  return {
    ...next,
    teams: d.teams.filter((t) => t.id !== teamId),
    memberships: d.memberships.filter((m) => m.teamId !== teamId),
    completions: d.completions.filter((c) => c.subjectId !== teamId),
    exemptions: d.exemptions.filter((x) => x.subjectId !== teamId),
    notes: d.notes.filter((n) => !(n.subjectType === "team" && n.subjectId === teamId)),
    nudges: (d.nudges ?? []).filter((n) => n.subjectId !== teamId),
  };
}
