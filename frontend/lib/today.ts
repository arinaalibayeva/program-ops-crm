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
    .filter(
      (n) =>
        n.subjectId === subjectId &&
        !n.resolvedOn &&
        // One about a requirement that's since gone counts for the person or team in general.
        (!requirementId || n.requirementId === requirementId || !data.requirements.some((r) => r.id === n.requirementId)),
    )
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
  const add = (g: Group, subjectId: string, flag: Flag, person?: string) => {
    const problem: Problem = {
      ...flag,
      key: `${flag.requirementId ?? flag.ruleId ?? flag.reason}-${subjectId}`,
      subjectId,
      person,
      nudge: nudgeFor(data, subjectId, flag.requirementId),
    };
    // Two requirements that check the same thing say the same sentence: one line, the worse of the two.
    const same = g.problems.findIndex((p) => p.subjectId === subjectId && p.reason === flag.reason);
    if (same === -1) g.problems.push(problem);
    else {
      const kept = severity(flag.status) > severity(g.problems[same].status) ? problem : g.problems[same];
      // A nudge about either one still shows on the line.
      g.problems[same] = { ...kept, nudge: kept.nudge ?? problem.nudge ?? g.problems[same].nudge };
    }
  };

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

const GROUP_VERB: Record<FlagStatus, string> = { cant_meet: "Can no longer meet", late: "Behind on", at_risk: "At risk on" };
const PERSON_VERB: Record<FlagStatus, [string, string]> = {
  cant_meet: ["can no longer meet", "can no longer meet"],
  late: ["is behind on", "are behind on"],
  at_risk: ["is at risk on", "are at risk on"],
};

/** "A", "A and B", "A, B and C", "A, B and 3 more". */
function listOf(items: string[], max = 3): string {
  if (items.length <= 1) return items[0] ?? "";
  if (items.length <= max) return `${items.slice(0, -1).join(", ")} and ${items.at(-1)}`;
  return `${items.slice(0, max - 1).join(", ")} and ${items.length - (max - 1)} more`;
}

function worstOf(problems: Problem[]): FlagStatus {
  return problems.reduce<FlagStatus>((w, p) => (severity(p.status) > severity(w) ? p.status : w), "at_risk");
}

/**
 * Who's struggling and why, in a sentence, for the top of a Today entry:
 * "Behind on Project brief. Quentin and Dalia are behind on Attend 3 workshops."
 * Warning rules say it in their own words ("No partner meeting in 2 weeks",
 * "Has an open issue: “Partner hasn't replied”").
 * The detail, with each reason and next step, stays underneath.
 */
export function summaryOf(data: CohortData, g: Group): string {
  const sentences: string[] = [];
  const own = g.problems.filter((p) => !p.person);
  const members = g.problems.filter((p) => p.person);
  const unique = (xs: (string | undefined)[]) => [...new Set(xs.filter((x): x is string => !!x))];
  const requirementName = (id?: string) => data.requirements.find((r) => r.id === id)?.name;

  // A rule's reason says what it found, like "Has an open issue: “Partner hasn't replied”".
  for (const reason of unique(own.filter((p) => p.ruleId).map((p) => p.reason))) sentences.push(reason);
  const owed = own.filter((p) => p.requirementId && !p.ruleId);
  if (owed.length > 0) {
    sentences.push(`${GROUP_VERB[worstOf(owed)]} ${listOf(unique(owed.map((p) => requirementName(p.requirementId) ?? p.reason)))}`);
  }
  for (const p of own.filter((p) => !p.requirementId && !p.ruleId)) sentences.push(p.reason);

  if (members.length > 0) {
    const people = unique(members.map((p) => p.person?.split(" ")[0]));
    const owedByThem = unique(members.map((p) => requirementName(p.requirementId)));
    const [one, many] = PERSON_VERB[worstOf(members)];
    const verb = people.length === 1 ? one : many;
    sentences.push(
      owedByThem.length > 0
        ? `${listOf(people)} ${verb} ${listOf(owedByThem, 2)}`
        : `${listOf(people)} ${people.length === 1 ? "is" : "are"} falling behind`,
    );
  }
  return unique(sentences)
    .map((x) => x.charAt(0).toUpperCase() + x.slice(1).replace(/\.$/, "") + ".")
    .join(" ");
}
