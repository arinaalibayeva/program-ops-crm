// Reminder emails opened in the staff member's own email app. A mailto link
// can't confirm the email was sent, so the app records that it was opened.

import { activeMembers } from "./requirements";
import type { CohortData, Nudge } from "./types";

export function emailOf(data: CohortData, enrollmentId: string): string | undefined {
  const personId = data.enrollments.find((e) => e.id === enrollmentId)?.personId;
  return data.people.find((p) => p.id === personId)?.email;
}

/** Who a reminder goes to: the participant, or everyone active on the team. */
export function reminderEmails(data: CohortData, scope: "participant" | "team", subjectId: string): string[] {
  if (scope === "participant") return [emailOf(data, subjectId) ?? ""].filter(Boolean);
  return activeMembers(data, subjectId).flatMap((e) => emailOf(data, e.id) ?? []);
}

/** A mailto link; several people go in Bcc so they don't see each other's addresses. */
export function reminderHref(emails: string[], subject: string, body: string): string {
  const to = emails.length === 1 ? emails[0] : `?bcc=${emails.join(",")}`;
  const join = emails.length === 1 ? "?" : "&";
  return `mailto:${to}${join}subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
}

/** When a reminder about this requirement was last opened for this subject, if ever. */
export function lastReminder(data: CohortData, subjectId: string, requirementId?: string): string | undefined {
  return (data.nudges ?? [])
    .filter((n) => n.subjectId === subjectId && (n.requirementId ?? "") === (requirementId ?? ""))
    .map((n) => n.sentOn)
    .sort()
    .at(-1);
}

/** Days a nudge waits before it's checked, unless given its own date. The
 *  backend decides (services/flow.py) and sends it; 3 only until it loads. */
export function followUpDays(data: CohortData): number {
  return data.nudgeFollowUpDays ?? 3;
}

/** The open nudge about this subject (and requirement), if any. */
export function openNudge(data: CohortData, subjectId: string, requirementId?: string): Nudge | undefined {
  return (data.nudges ?? [])
    .filter((n) => n.subjectId === subjectId && n.requirementId === requirementId && !n.resolvedOn)
    .at(-1);
}

/** Nudges waiting on a follow-up, soonest first; escalated ones first of all. */
export function waitingNudges(data: CohortData): Nudge[] {
  return (data.nudges ?? [])
    .filter((n) => !n.resolvedOn)
    .sort(
      (a, b) =>
        Number(b.outcome === "escalated") - Number(a.outcome === "escalated") ||
        (a.followUpOn ?? "").localeCompare(b.followUpOn ?? ""),
    );
}
