// Shapes the backend's statuses for the Requirements page: per-rule rows,
// plain-language summaries and team roll-ups.

import { categoryPlural } from "./events";
import { formatDate } from "./format";
import { linkLabel } from "./records";
import { activeMembers, currentTeamId, describeFieldCheck } from "./requirements";
import type {
  CohortData,
  Condition,
  RecordType,
  Requirement,
  RequirementResult,
  Status,
  SubjectStatus,
} from "./types";

/** What the page colours by: problems stand out, everything fine is one colour.
 *  "missing" is red: late or can't be met. */
export type Bucket = "missing" | "at_risk" | "ok";

export function bucketOf(status: Status): Bucket {
  return status === "late" || status === "cant_meet"
    ? "missing"
    : status === "at_risk"
      ? "at_risk"
      : "ok";
}

const BUCKET_RANK: Record<Bucket, number> = { missing: 0, at_risk: 1, ok: 2 };

export function worstBucket(buckets: Bucket[]): Bucket {
  return buckets.reduce<Bucket>(
    (w, b) => (BUCKET_RANK[b] < BUCKET_RANK[w] ? b : w),
    "ok",
  );
}

// ---- Dates ----

export function daysUntil(from: string, to: string): number {
  return Math.round((Date.parse(to) - Date.parse(from)) / 86_400_000);
}

/** "today", "tomorrow", "in 4 days", "yesterday", "3 days ago". */
export function relativeDay(today: string, date: string): string {
  const n = daysUntil(today, date);
  if (n === 0) return "today";
  if (n === 1) return "tomorrow";
  if (n === -1) return "yesterday";
  return n > 0 ? `in ${n} days` : `${-n} days ago`;
}

export function weekOf(data: CohortData, date: string): number {
  return Math.floor(daysUntil(data.cohort.startDate, date) / 7) + 1;
}

export function totalWeeks(data: CohortData): number {
  return weekOf(data, data.cohort.endDate);
}

// ---- Per-rule rows ----

export interface SubjectRow {
  id: string;
  name: string;
  teamId?: string;
  teamName?: string;
  ownerId?: string;
  result: RequirementResult;
  bucket: Bucket;
}

export interface Statuses {
  participantStatuses: Map<string, SubjectStatus>;
  teamStatuses: Map<string, SubjectStatus>;
}

/** Everyone a rule applies to, worst first, then by name. */
export function ruleRows(
  data: CohortData,
  req: Requirement,
  s: Statuses,
): SubjectRow[] {
  const source =
    req.scope === "participant" ? s.participantStatuses : s.teamStatuses;
  const rows: SubjectRow[] = [];
  for (const [id, status] of source) {
    const result = status.results.find((r) => r.requirementId === req.id);
    if (!result) continue;
    const teamId = req.scope === "participant" ? currentTeamId(data, id) : id;
    const team = data.teams.find((t) => t.id === teamId);
    rows.push({
      id,
      name: linkLabel(data, req.scope, id),
      teamId,
      teamName: team?.name,
      ownerId: team?.ownerId,
      result,
      bucket: bucketOf(result.status),
    });
  }
  return rows.sort(
    (a, b) =>
      BUCKET_RANK[a.bucket] - BUCKET_RANK[b.bucket] ||
      a.name.localeCompare(b.name),
  );
}

export function countBuckets(rows: { bucket: Bucket }[]) {
  return {
    missing: rows.filter((r) => r.bucket === "missing").length,
    atRisk: rows.filter((r) => r.bucket === "at_risk").length,
    ok: rows.filter((r) => r.bucket === "ok").length,
    total: rows.length,
  };
}

export function problemScore(rows: SubjectRow[]): number {
  const c = countBuckets(rows);
  // A rule someone can no longer meet outranks any number of "at risk".
  return c.missing * 1000 + c.atRisk;
}

export function dueDateOf(req: Requirement): string | undefined {
  return req.type === "complete_by" || req.type === "record_by"
    ? req.params.dueDate
    : undefined;
}

export function countedEvents(data: CohortData, req: Requirement) {
  if (req.type !== "attendance_min") return [];
  return data.events
    .filter((e) => e.category === req.params.category)
    .sort((a, b) => a.date.localeCompare(b.date));
}

const scopeWord = (req: Requirement, n: number) =>
  req.scope === "participant"
    ? n === 1
      ? "person"
      : "people"
    : n === 1
      ? "team"
      : "teams";

export function countOf(req: Requirement, n: number): string {
  return `${n} ${scopeWord(req, n)}`;
}

/** The grey line under a rule's name: what it counts and when. */
export function ruleTiming(
  data: CohortData,
  req: Requirement,
  rows: SubjectRow[],
): string {
  const done = rows.filter((r) => r.result.status === "met").length;
  switch (req.type) {
    case "attendance_min": {
      const events = countedEvents(data, req);
      const held = events.filter((e) => e.date < data.today).length;
      const next = events.find((e) => e.date >= data.today);
      const what = `${req.params.minCount} of ${events.length} ${categoryPlural(req.params.category)}`;
      return next
        ? `${what} · ${held} held, next ${formatDate(next.date)}`
        : `${what} · all ${held} held`;
    }
    case "complete_by":
    case "record_by": {
      const due = req.params.dueDate;
      const tally = `${done} of ${rows.length} in`;
      return due < data.today
        ? `Closed ${formatDate(due)} · ${tally}`
        : `Due ${formatDate(due, { weekday: true })} · ${tally}`;
    }
    case "team_min_size": {
      const sizes = data.teams
        .map((t) => ({ name: t.name, n: activeMembers(data, t.id).length }))
        .sort((a, b) => a.n - b.n);
      const smallest = sizes[0];
      return smallest
        ? `${req.params.minActive}+ active members · smallest: ${smallest.name} (${smallest.n})`
        : `${req.params.minActive}+ active members`;
    }
    case "field_check": {
      const done = rows.filter((r) => r.result.status === "met").length;
      return `${describeFieldCheck(req, data)} · ${done} of ${rows.length}`;
    }
  }
}

/** The rule as a sentence; objects are the parts that would become editable. */
export type SentencePart = string | { chip: string };

/** " where Month is October", or nothing without a filter. */
function filterParts(type: RecordType | undefined, filter: Condition | undefined): SentencePart[] {
  if (!filter) return [];
  const field = type?.fields.find((f) => f.id === filter.fieldId);
  return [" where ", { chip: `${field?.label ?? "a field"} is ${filter.value ?? ""}` }];
}

export function ruleSentence(
  data: CohortData,
  req: Requirement,
): SentencePart[] {
  const who = {
    chip: req.scope === "participant" ? "Each participant" : "Each team",
  };
  switch (req.type) {
    case "attendance_min": {
      const n = countedEvents(data, req).length;
      return [
        who,
        " must attend at least ",
        { chip: String(req.params.minCount) },
        " of the ",
        { chip: `${n} ${categoryPlural(req.params.category)}` },
        " by ",
        { chip: `the end of term (${formatDate(data.cohort.endDate)})` },
        ".",
      ];
    }
    case "complete_by":
      return [
        who,
        " must hand in ",
        { chip: req.name },
        " by ",
        { chip: formatDate(req.params.dueDate, { weekday: true }) },
        ".",
      ];
    case "record_by": {
      const type = data.recordTypes.find((t) => t.id === req.params.typeId);
      const n = req.params.minCount;
      const what =
        (n === 1 ? type?.singular : type?.name)?.toLowerCase() ?? "records";
      return [
        who,
        " must log at least ",
        { chip: String(n) },
        " ",
        { chip: what },
        ...filterParts(type, req.params.filter),
        " by ",
        { chip: formatDate(req.params.dueDate, { weekday: true }) },
        ".",
      ];
    }
    case "team_min_size":
      return [
        who,
        " must keep at least ",
        { chip: String(req.params.minActive) },
        " active members ",
        { chip: "all term" },
        ".",
      ];
    case "field_check":
      return [who, "'s ", { chip: describeFieldCheck(req, data) }, "."];
  }
}

/** Words for each kind of problem, so pills read naturally per rule type. */
export function problemWords(
  data: CohortData,
  req: Requirement,
): { missing: string; atRisk: string; ok: string } {
  switch (req.type) {
    case "attendance_min": {
      const next = countedEvents(data, req).find((e) => e.date >= data.today);
      return {
        missing: "can no longer reach it",
        atRisk: next ? `must attend ${formatDate(next.date)}` : "at risk",
        ok: "on track",
      };
    }
    case "complete_by":
    case "record_by":
      return req.params.dueDate < data.today
        ? { missing: "missed it", atRisk: "at risk", ok: "handed in" }
        : {
            missing: "missed it",
            atRisk: `not in yet, due ${relativeDay(data.today, req.params.dueDate)}`,
            ok: "on track",
          };
    case "team_min_size":
      return { missing: "too small", atRisk: "at risk", ok: "big enough" };
    case "field_check":
      return { missing: "not done", atRisk: "not done", ok: "done" };
  }
}

// ---- Team roll-up ----

/** A rule's state for one team. Participant rules take the worst member. */
export function teamCell(
  data: CohortData,
  req: Requirement,
  teamId: string,
  s: Statuses,
): { bucket: Bucket; problems: number } {
  if (req.scope === "team") {
    const result = s.teamStatuses
      .get(teamId)
      ?.results.find((r) => r.requirementId === req.id);
    const bucket = result ? bucketOf(result.status) : "ok";
    return { bucket, problems: bucket === "ok" ? 0 : 1 };
  }
  const buckets = activeMembers(data, teamId).flatMap((e) => {
    const r = s.participantStatuses
      .get(e.id)
      ?.results.find((x) => x.requirementId === req.id);
    return r ? [bucketOf(r.status)] : [];
  });
  return {
    bucket: worstBucket(buckets),
    problems: buckets.filter((b) => b !== "ok").length,
  };
}

// Weekly history comes from the backend; see useWeeklyHistory in lib/statuses.ts.
export type { WeekPoint } from "./types";
