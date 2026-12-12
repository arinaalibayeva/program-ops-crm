// One running history per record, worked out from what's already stored
// (attendance, team moves, completions, notes, nudges and linked records),
// plus the activity log for what the data can't tell later: status changes,
// excuses, nudges resolved or not, partner stages (backend services/flow.py).

import { takesAttendance } from "./events";
import { partnerEvents, type PartnerSummary } from "./partners";
import { incomingLinks, linkedIds, recordTitle, typeById } from "./records";
import type { CohortData, CustomRecord, Note, NoteSubject } from "./types";

export interface TimelineEntry {
  id: string;
  /** An ISO date or date-time. */
  date: string;
  title: string;
  detail?: string;
  href?: string;
  /** Got better or worse, for a coloured dot. */
  tone?: "good" | "bad";
}

function newestFirst(entries: TimelineEntry[]): TimelineEntry[] {
  return entries.sort((a, b) => b.date.localeCompare(a.date));
}

function noteEntries(data: CohortData, subjectType: NoteSubject, subjectId: string): TimelineEntry[] {
  return data.notes
    .filter((n: Note) => n.subjectType === subjectType && n.subjectId === subjectId)
    .map((n) => ({
      id: n.id,
      date: n.createdAt,
      title: n.author ? `Note from ${n.author}` : "Note",
      detail: n.body,
    }));
}

function recordEntry(data: CohortData, record: CustomRecord): TimelineEntry {
  const type = typeById(data, record.typeId);
  const dateField = type?.fields.find((f) => f.type === "date");
  const date = dateField && record.values[dateField.id];
  return {
    id: record.id,
    date: typeof date === "string" && date ? date : record.createdAt,
    title: recordTitle(data, record),
    detail: type?.singular,
    href: `/admin/records/${record.typeId}/${record.id}`,
  };
}

function recordEntries(data: CohortData, target: string, id: string): TimelineEntry[] {
  const links = incomingLinks(data, target);
  return data.records
    .filter((r) => links.some(({ type, field }) => r.typeId === type.id && linkedIds(r.values[field.id]).includes(id)))
    .map((r) => recordEntry(data, r));
}

function completionEntries(data: CohortData, subjectId: string): TimelineEntry[] {
  return data.completions
    .filter((c) => c.subjectId === subjectId)
    .map((c) => {
      const name = data.requirements.find((r) => r.id === c.requirementId)?.name ?? "Requirement";
      const handed = (data.submissions ?? [])
        .filter((x) => x.requirementId === c.requirementId && x.subjectId === subjectId)
        .at(-1);
      return {
        id: `done-${c.requirementId}`,
        date: c.completedAt,
        title: c.source === "submission" ? `Handed in ${name}` : `${name} marked done`,
        detail: handed
          ? [handed.submittedBy, handed.url ?? handed.text].filter(Boolean).join(" · ")
          : c.source === "submission"
            ? undefined
            : "By staff",
        href: handed?.url ?? `/admin/requirements/${c.requirementId}`,
      };
    });
}

/** Logged events, except hand-ins, which the completion line already shows. */
function activityEntries(data: CohortData, subjectId: string): TimelineEntry[] {
  return (data.activities ?? [])
    .filter((a) => a.subjectId === subjectId && a.kind !== "submission")
    .map((a) => ({
      id: a.id,
      date: a.on,
      title: a.text,
      detail: a.actor ? `By ${a.actor}` : undefined,
      tone: a.tone,
    }));
}

function nudgeEntries(data: CohortData, subjectId: string): TimelineEntry[] {
  return (data.nudges ?? [])
    .filter((n) => n.subjectId === subjectId)
    .map((n) => {
      const what = data.requirements.find((r) => r.id === n.requirementId)?.name;
      return {
        id: n.id,
        date: n.sentOn,
        title: `Nudged${what ? ` about ${what}` : ""}`,
        detail: [
          n.sentBy,
          n.followUpOn && !n.resolvedOn ? `follow up ${n.followUpOn}` : undefined,
          n.outcome === "replaced" ? "replaced by a newer nudge" : undefined,
        ]
          .filter(Boolean)
          .join(" · ") || undefined,
      };
    });
}

/** `team` is the account's word for a team, like "Team" or "Squad". */
export function participantTimeline(data: CohortData, enrollmentId: string, team = "Team"): TimelineEntry[] {
  const enrollment = data.enrollments.find((e) => e.id === enrollmentId);
  if (!enrollment) return [];
  const entries: TimelineEntry[] = [
    { id: "joined", date: enrollment.joinedAt, title: `Joined ${data.cohort.name}` },
    ...noteEntries(data, "participant", enrollmentId),
    ...recordEntries(data, "participant", enrollmentId),
    ...completionEntries(data, enrollmentId),
    ...activityEntries(data, enrollmentId),
    ...nudgeEntries(data, enrollmentId),
  ];
  if (enrollment.leftAt) entries.push({ id: "left", date: enrollment.leftAt, title: "Left the program" });

  for (const m of data.memberships.filter((x) => x.enrollmentId === enrollmentId)) {
    const name = data.teams.find((t) => t.id === m.teamId)?.name;
    const href = `/admin/teams/${m.teamId}`;
    entries.push({ id: `in-${m.teamId}-${m.startDate}`, date: m.startDate, title: `Joined ${team} ${name}`, href });
    if (m.endDate) {
      entries.push({ id: `out-${m.teamId}-${m.endDate}`, date: m.endDate, title: `Left ${team} ${name}`, href });
    }
  }

  const attended = new Set(data.attendance.filter((a) => a.enrollmentId === enrollmentId).map((a) => a.eventId));
  // An event nobody recorded isn't "missed": it just wasn't recorded.
  const recorded = new Set(data.attendance.map((a) => a.eventId));
  for (const event of data.events) {
    if (!takesAttendance(event) || event.date >= data.today || event.date < enrollment.joinedAt) continue;
    if (!attended.has(event.id) && !event.isRequired) continue;
    const taken = event.attendanceTaken || recorded.has(event.id);
    entries.push({
      id: event.id,
      date: event.date,
      title: `${attended.has(event.id) ? "Attended" : taken ? "Missed" : "Not recorded:"} ${event.title}`,
      href: `/admin/events/${event.id}`,
      tone: !attended.has(event.id) && taken ? "bad" : undefined,
    });
  }
  return newestFirst(entries);
}

export function teamTimeline(data: CohortData, teamId: string): TimelineEntry[] {
  const entries = [
    ...noteEntries(data, "team", teamId),
    ...recordEntries(data, "team", teamId),
    ...completionEntries(data, teamId),
    ...activityEntries(data, teamId),
    ...nudgeEntries(data, teamId),
  ];
  // Everyone starts together, so only later moves are worth a line.
  for (const m of data.memberships.filter((x) => x.teamId === teamId)) {
    const e = data.enrollments.find((x) => x.id === m.enrollmentId);
    const name = data.people.find((p) => p.id === e?.personId)?.name ?? "Someone";
    const href = `/admin/participants/${m.enrollmentId}`;
    if (m.startDate > data.cohort.startDate) {
      entries.push({ id: `in-${m.enrollmentId}-${m.startDate}`, date: m.startDate, title: `${name} joined`, href });
    }
    if (m.endDate) {
      entries.push({ id: `out-${m.enrollmentId}-${m.endDate}`, date: m.endDate, title: `${name} left`, href });
    }
  }
  return newestFirst(entries);
}

export function partnerTimeline(data: CohortData, partner: PartnerSummary, teamWord = "Team"): TimelineEntry[] {
  return newestFirst([
    ...noteEntries(data, "partner", partner.id),
    ...activityEntries(data, partner.id),
    ...nudgeEntries(data, partner.id),
    ...partner.teams.flatMap((team) =>
      recordEntries(data, "team", team.id).map((entry) => ({
        ...entry,
        detail: [`${teamWord} ${team.name}`, entry.detail].filter(Boolean).join(" · "),
      })),
    ),
    ...partnerEvents(data, partner.id).map((e) => ({
      id: e.id,
      date: e.date,
      title: e.title,
      detail: "Event",
      href: `/admin/events/${e.id}`,
    })),
  ]);
}
