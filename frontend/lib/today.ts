// What the Today page ranks and lists. Statuses, reasons and next steps come
// from the backend (lib/statuses.ts); this only groups and orders them.

import { currentTeamId } from "./requirements";
import type { CohortData, Flag, FlagStatus, Nudge, SubjectStatus } from "./types";

export interface Problem extends Flag {
  key: string;
  subjectId: string;
  /** Who it's about, when the group is a team and this is one member. */
  person?: string;
  nudge?: Nudge;
}

/** One team, or one person outside a team, with everything that needs doing about them. */
export interface Group {
  id: string;
  kind: "team" | "participant";
  subjectId: string;
  title: string;
  href: string;
  ownerId?: string;
  problems: Problem[];
  trend?: "better" | "worse";
  score: number;
}

const SEVERITY: Record<FlagStatus, number> = { cant_meet: 4, late: 3, at_risk: 2 };

export function severity(status: FlagStatus): number {
  return SEVERITY[status];
}

function nudgeFor(data: CohortData, subjectId: string, requirementId?: string): Nudge | undefined {
  return (data.nudges ?? [])
    .filter((n) => n.subjectId === subjectId && !n.resolvedOn && (!requirementId || n.requirementId === requirementId))
    .at(-1);
}

/**
 * Everyone who needs something, grouped by team (members' own problems go
 * under their team), most urgent first. Program-wide problems were taken out
 * by the backend, so they aren't repeated for every team.
 */
export function rankedGroups(
  data: CohortData,
  participantStatuses: Map<string, SubjectStatus>,
  teamStatuses: Map<string, SubjectStatus>,
  opts: { teams: boolean; teamWord: string },
): Group[] {
  const names = new Map(data.people.map((p) => [p.id, p.name]));
  const nameOf = (enrollmentId: string) =>
    names.get(data.enrollments.find((e) => e.id === enrollmentId)?.personId ?? "") ?? "Someone";
  const groups = new Map<string, Group>();
  const group = (id: string, make: () => Omit<Group, "problems" | "score">) => {
    let g = groups.get(id);
    if (!g) {
      g = { ...make(), problems: [], score: 0 };
      groups.set(id, g);
    }
    return g;
  };
  const teamGroup = (teamId: string) => {
    const team = data.teams.find((t) => t.id === teamId)!;
    return group(teamId, () => ({
      id: teamId,
      kind: "team",
      subjectId: teamId,
      title: `${opts.teamWord} ${team.name}`,
      href: `/admin/teams/${teamId}`,
      ownerId: team.ownerId,
      trend: teamStatuses.get(teamId)?.trend,
    }));
  };
  const add = (g: Group, subjectId: string, flag: Flag, person?: string) =>
    g.problems.push({
      ...flag,
      key: `${flag.requirementId ?? flag.ruleId ?? flag.reason}-${subjectId}`,
      subjectId,
      person,
      nudge: nudgeFor(data, subjectId, flag.requirementId),
    });

  for (const [enrollmentId, s] of participantStatuses) {
    const issues = s.issues ?? [];
    if (issues.length === 0) continue;
    const teamId = opts.teams ? currentTeamId(data, enrollmentId) : undefined;
    if (teamId && data.teams.some((t) => t.id === teamId)) {
      for (const flag of issues) add(teamGroup(teamId), enrollmentId, flag, nameOf(enrollmentId));
    } else {
      const g = group(`person-${enrollmentId}`, () => ({
        id: `person-${enrollmentId}`,
        kind: "participant",
        subjectId: enrollmentId,
        title: nameOf(enrollmentId),
        href: `/admin/participants/${enrollmentId}`,
        trend: s.trend,
      }));
      for (const flag of issues) add(g, enrollmentId, flag);
    }
  }
  for (const [teamId, s] of teamStatuses) {
    // "N members behind" repeats what the members' own rows say.
    for (const flag of (s.issues ?? []).filter((f) => f.requirementId || f.ruleId)) add(teamGroup(teamId), teamId, flag);
  }

  for (const g of groups.values()) {
    g.problems.sort((a, b) => severity(b.status) - severity(a.status) || Number(!!a.nudge) - Number(!!b.nudge));
    const worst = Math.max(...g.problems.map((p) => severity(p.status)));
    const escalated = g.problems.some((p) => p.nudge?.outcome === "escalated");
    const waiting = g.problems.length > 0 && g.problems.every((p) => p.nudge && p.nudge.outcome !== "escalated");
    g.score =
      worst * 10 +
      (escalated ? 15 : 0) +
      (g.trend === "worse" ? 3 : 0) +
      Math.min(g.problems.length, 5) -
      // Already nudged and waiting: still listed, lower down.
      (waiting ? 8 : 0);
  }
  return [...groups.values()]
    .filter((g) => g.problems.length > 0)
    .sort((a, b) => b.score - a.score || a.title.localeCompare(b.title));
}

/** Whether a group belongs to this staff member: their team, or a person on their team. */
export function isMine(data: CohortData, g: Group, staffId: string | undefined): boolean {
  if (!staffId) return false;
  if (g.kind === "team") return g.ownerId === staffId;
  const teamId = currentTeamId(data, g.subjectId);
  return !!teamId && data.teams.find((t) => t.id === teamId)?.ownerId === staffId;
}
