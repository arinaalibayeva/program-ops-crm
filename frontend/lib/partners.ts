// A partner's work this cohort, worked out from its projects and their teams.

import { activeMembers, worstStatus } from "./requirements";
import type { CohortData, Enrollment, Partner, PartnerStage, ProgramEvent, Project, Status, SubjectStatus, Team } from "./types";

export interface PartnerSummary extends Partner {
  projects: Project[];
  teams: Team[];
}

function summarize(data: CohortData, partner: Partner): PartnerSummary {
  const projects = data.projects.filter((p) => p.partnerId === partner.id);
  const ids = new Set(projects.map((p) => p.id));
  return { ...partner, projects, teams: data.teams.filter((t) => t.projectId && ids.has(t.projectId)) };
}

/** Every partner in the program, A to Z. */
export function partnersOf(data: CohortData): PartnerSummary[] {
  return data.partners.map((p) => summarize(data, p)).sort((a, b) => a.name.localeCompare(b.name));
}

export function partnerById(data: CohortData, id: string): PartnerSummary | undefined {
  const partner = data.partners.find((p) => p.id === id);
  return partner && summarize(data, partner);
}

export function partnerOfTeam(data: CohortData, team: Team): Partner | undefined {
  const project = data.projects.find((p) => p.id === team.projectId);
  return data.partners.find((p) => p.id === project?.partnerId);
}

/** The worst status among the partner's teams. */
export function partnerStatus(partner: PartnerSummary, teamStatuses: Map<string, SubjectStatus>): Status {
  return worstStatus(partner.teams.flatMap((t) => teamStatuses.get(t.id)?.status ?? []));
}

export function partnerMembers(data: CohortData, partner: PartnerSummary): Enrollment[] {
  return partner.teams.flatMap((t) => activeMembers(data, t.id));
}

/** This partner's events, plus partner sessions held for every partner. */
export function partnerEvents(data: CohortData, partnerId: string): ProgramEvent[] {
  return data.events.filter(
    (e) => e.partnerId === partnerId || (e.category === "partner" && !e.partnerId),
  );
}

// ---- Where the relationship stands ----

export const STAGES: { value: PartnerStage; label: string }[] = [
  { value: "prospect", label: "Prospect" },
  { value: "confirmed", label: "Confirmed" },
  { value: "active", label: "Active" },
  { value: "wrapping_up", label: "Wrapping up" },
];

/** What usually gets done at each stage. Keys are stored with the partner. */
export const STAGE_CHECKLIST: Record<PartnerStage, { key: string; label: string }[]> = {
  prospect: [
    { key: "intro_call", label: "Intro call held" },
    { key: "idea_shared", label: "Project idea shared" },
    { key: "fit_agreed", label: "Fit agreed with the program team" },
  ],
  confirmed: [
    { key: "agreement_signed", label: "Agreement signed" },
    { key: "contact_named", label: "Main contact named" },
    { key: "kickoff_booked", label: "Kick-off booked" },
  ],
  active: [
    { key: "kickoff_held", label: "Kick-off held" },
    { key: "checkins_set", label: "Regular check-ins set" },
    { key: "midpoint_review", label: "Mid-point review done" },
  ],
  wrapping_up: [
    { key: "final_booked", label: "Final presentation booked" },
    { key: "handover_done", label: "Hand-over done" },
    { key: "feedback_collected", label: "Feedback collected" },
    { key: "thanks_sent", label: "Thank-you sent" },
  ],
};

export function stageOf(partner: Partner): PartnerStage {
  return partner.stage ?? "active";
}

/** The last time anyone was in touch: a note, a nudge, a past event, or a record about its teams. */
export function lastContact(data: CohortData, partner: PartnerSummary): string | undefined {
  const teamIds = new Set(partner.teams.map((t) => t.id));
  const dates = [
    ...data.notes.filter((n) => n.subjectType === "partner" && n.subjectId === partner.id).map((n) => n.createdAt.slice(0, 10)),
    ...(data.nudges ?? []).filter((n) => n.subjectId === partner.id).map((n) => n.sentOn),
    ...partnerEvents(data, partner.id).filter((e) => e.date <= data.today).map((e) => e.date),
    ...data.records
      .filter((r) =>
        Object.values(r.values).some(
          (v) => v === partner.id || (typeof v === "string" && teamIds.has(v)) || (Array.isArray(v) && v.some((x) => x === partner.id)),
        ),
      )
      .map((r) => r.createdAt.slice(0, 10)),
  ].filter((d) => d <= data.today);
  return dates.sort().at(-1);
}

export function nextMeeting(data: CohortData, partnerId: string): ProgramEvent | undefined {
  return partnerEvents(data, partnerId)
    .filter((e) => e.date >= data.today)
    .sort((a, b) => a.date.localeCompare(b.date))[0];
}

/** Things to sort with the partner itself, not its teams: open follow-ups, waiting nudges, stage steps left. */
export function partnerIssues(data: CohortData, partner: Partner): string[] {
  const out: string[] = [];
  for (const n of data.notes) {
    if (n.subjectType === "partner" && n.subjectId === partner.id && n.followUpDate && !n.followUpDone) {
      out.push(`Follow up${n.followUpDate <= data.today ? " (due)" : ` by ${n.followUpDate}`}: ${n.body.split("\n")[0]}`);
    }
  }
  for (const n of data.nudges ?? []) {
    if (n.subjectId === partner.id && !n.resolvedOn) {
      out.push(n.outcome === "escalated" ? `No reply after the nudge on ${n.sentOn}` : `Waiting on a reply (nudged ${n.sentOn})`);
    }
  }
  const stage = stageOf(partner);
  const left = STAGE_CHECKLIST[stage].filter((i) => !partner.checklist?.[i.key]);
  if (left.length > 0 && stage !== "prospect") out.push(`${left.length} step${left.length === 1 ? "" : "s"} left for this stage`);
  return out;
}
