"use client";

// Statuses are worked out only by the backend (backend/app/services/requirements.py)
// and arrive with every cohort it sends. This file reads them; it never decides
// whether anyone is on track.

import { useEffect, useState } from "react";
import { api } from "./api";
import type { ParticipantDraft } from "./participant-draft";
import { linkLabel, targetHref } from "./records";
import { useCohort } from "./store";
import type { CohortData, Rule, RuleResult, SubjectStatus, WeekPoint } from "./types";

/** A calculation's value for one participant, team or record; undefined when there's nothing to go on. */
export function calculated(data: CohortData, calculationId: string, subjectId: string): number | string | undefined {
  return data.statuses?.calculations?.[calculationId]?.[subjectId] ?? undefined;
}

/** Flags that rules on a participant, team or record put on it. */
export function ruleFlags(data: CohortData, on: string, subjectId: string): RuleResult[] {
  const s = data.statuses;
  if (!s) return [];
  if (on === "participant") return s.participants[subjectId]?.ruleResults ?? [];
  if (on === "team") return s.teams[subjectId]?.ruleResults ?? [];
  return s.records?.[subjectId] ?? [];
}

/** Everything a rule is flagging right now. */
export function ruleMatches(
  data: CohortData,
  rule: Rule,
): { id: string; label: string; href: string; status: RuleResult["status"] }[] {
  const on = data.calculations.find((c) => c.id === rule.calculationId)?.on;
  if (!on) return [];
  const subjects =
    on === "participant"
      ? data.enrollments.filter((e) => e.status === "active")
      : on === "team"
        ? data.teams
        : data.records.filter((r) => r.typeId === on);
  return subjects.flatMap(({ id }) =>
    ruleFlags(data, on, id).some((r) => r.ruleId === rule.id)
      ? [{ id, label: linkLabel(data, on, id), href: targetHref(on, id), status: rule.status }]
      : [],
  );
}

/**
 * A participant's status. While edit mode is open it's the backend's preview
 * of the draft, so ticking a box shows its effect before saving.
 */
export function useParticipantStatus(enrollmentId: string, draft?: ParticipantDraft) {
  const { participantStatuses } = useCohort();
  const saved = participantStatuses.get(enrollmentId);
  const [preview, setPreview] = useState<{ draft: ParticipantDraft; status: SubjectStatus }>();

  useEffect(() => {
    if (!draft) return;
    let current = true;
    // Wait for typing to pause, so a reason being typed is one request.
    const timer = setTimeout(() => {
      api<SubjectStatus>(`/participants/${enrollmentId}/preview`, { body: draft })
        .then((status) => current && setPreview({ draft, status }))
        // A preview that fails just keeps the last one; saving reports problems.
        .catch(() => {});
    }, 250);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [draft, enrollmentId]);

  if (!draft) return { status: saved, updating: false };
  return { status: preview?.status ?? saved, updating: preview?.draft !== draft };
}

/** One point per finished week, plus today, fetched again after every change. */
export function useWeeklyHistory(): WeekPoint[] {
  const { data, viewing } = useCohort();
  const [history, setHistory] = useState<WeekPoint[]>([]);
  // A new statuses object means the backend saved something.
  const version = data.statuses;
  const path = viewing ? `/cohorts/${viewing.id}/history` : "/history";

  useEffect(() => {
    if (!version) return;
    let current = true;
    api<WeekPoint[]>(path)
      .then((points) => current && setHistory(points))
      .catch(() => {});
    return () => {
      current = false;
    };
  }, [version, path]);

  return history;
}
