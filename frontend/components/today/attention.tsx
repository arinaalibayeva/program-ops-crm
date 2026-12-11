"use client";

import { useState } from "react";
import Link from "next/link";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";
import { bucketOf, ruleRows, type Bucket } from "@/lib/requirement-insights";
import { emailOf, reminderHref } from "@/lib/reminders";
import { activeMembers } from "@/lib/requirements";
import { staffName } from "@/lib/staff";
import { useCohort } from "@/lib/store";
import { lower, useWorkspace } from "@/lib/workspace";
import type { Requirement } from "@/lib/types";
import { Pill, LABEL } from "@/components/requirements/status-styles";

const SHOWN = 8;
/** Reasons listed per group before "+N more", which opens the team or person. */
const REASONS = 3;

interface Problem {
  key: string;
  bucket: Bucket;
  /** Who it's about, when that isn't the team itself. */
  person?: string;
  reason: string;
  req?: Requirement;
  subjectId: string;
  emails: string[];
}

/** One team, or one person who isn't in a team (or every person, when the program has no teams). */
interface Group {
  id: string;
  title: string;
  href: string;
  ownerId?: string;
  problems: Problem[];
}

/** Every problem the rules found, grouped by team or person, worst first, each with a next step. */
export function Attention({ className }: { className?: string }) {
  const {
    data,
    participantStatuses,
    teamStatuses,
    toggleCompletion,
    addNudge,
  } = useCohort();
  // The latest reminder for each problem, so it shows "Reminder opened Oct 17".
  const lastNudge = new Map<string, string>();
  for (const n of data.nudges ?? []) {
    const key = `${n.requirementId ?? ""}:${n.subjectId}`;
    if ((lastNudge.get(key) ?? "") < n.sentOn) lastNudge.set(key, n.sentOn);
  }
  const [showAll, setShowAll] = useState(false);
  const { terms, features } = useWorkspace();
  const statuses = { participantStatuses, teamStatuses };

  // Grouped by team; someone without a team (or every person, in a program
  // without teams) gets a group of their own, so nobody falls through.
  const groups = new Map<string, Group>();
  const teamGroup = (teamId: string): Group | undefined => {
    const team = data.teams.find((t) => t.id === teamId);
    if (!team) return undefined;
    return { id: teamId, title: `${terms.team.one} ${team.name}`, href: `/admin/teams/${teamId}`, ownerId: team.ownerId, problems: [] };
  };
  const personGroup = (enrollmentId: string, name: string, teamId?: string): Group => ({
    id: `person-${enrollmentId}`,
    title: name,
    href: `/admin/participants/${enrollmentId}`,
    ownerId: teamId ? data.teams.find((t) => t.id === teamId)?.ownerId : undefined,
    problems: [],
  });
  const add = (group: Group | undefined, p: Problem) => {
    if (!group) return;
    const found = groups.get(group.id) ?? group;
    found.problems.push(p);
    groups.set(group.id, found);
  };
  for (const req of data.requirements) {
    for (const row of ruleRows(data, req, statuses)) {
      if (row.bucket === "ok") continue;
      const teamEmails = activeMembers(data, row.teamId ?? "").flatMap(
        (e) => emailOf(data, e.id) ?? [],
      );
      const byPerson = req.scope === "participant" && (!features.teams || !row.teamId);
      const group = byPerson
        ? personGroup(row.id, row.name, row.teamId)
        : row.teamId
          ? teamGroup(row.teamId)
          : undefined;
      add(group, {
        key: `${req.id}-${row.id}`,
        bucket: row.bucket,
        // The group already names the person.
        person: req.scope === "participant" && !byPerson ? row.name : undefined,
        reason: row.result.reason,
        req,
        subjectId: row.id,
        emails:
          req.scope === "participant"
            ? [emailOf(data, row.id) ?? ""].filter(Boolean)
            : teamEmails,
      });
    }
  }
  // Flags from tracked numbers, like "No partner meeting in over 2 weeks".
  for (const [teamId, s] of teamStatuses) {
    for (const r of s.ruleResults ?? []) {
      add(teamGroup(teamId), {
        key: `${r.ruleId}-${teamId}`,
        bucket: bucketOf(r.status),
        reason: r.reason,
        subjectId: teamId,
        emails: activeMembers(data, teamId).flatMap(
          (e) => emailOf(data, e.id) ?? [],
        ),
      });
    }
  }

  const nudged = (p: Problem) =>
    lastNudge.get(`${p.req?.id ?? ""}:${p.subjectId}`);

  const sorted = [...groups.values()]
    .map((g) => ({ ...g, problems: g.problems.sort((a, b) => rank(a.bucket) - rank(b.bucket)) }))
    .sort(
      (a, b) =>
        rank(a.problems[0].bucket) - rank(b.problems[0].bucket) ||
        b.problems.length - a.problems.length ||
        a.title.localeCompare(b.title),
    );
  const shown = showAll ? sorted : sorted.slice(0, SHOWN);
  const unit = features.teams ? terms.team : { one: "person", many: "people" };
  const count = `${sorted.length} ${lower(sorted.length === 1 ? unit.one : unit.many)}`;
  const empty = features.teams ? data.teams.length === 0 : data.enrollments.length === 0;

  return (
    <Card className={cn("gap-1 rounded-2xl px-5", className)}>
      <div className="flex items-baseline justify-between gap-2 pb-2">
        <h2 className="font-semibold">Needs attention</h2>
        <span className="text-xs text-muted-foreground">
          {count}
        </span>
      </div>
      {empty ? (
        <p className="text-sm text-muted-foreground">
          Nothing yet. {features.teams ? terms.team.many : terms.participant.many} that are falling behind will
          show here once you&apos;ve added {lower(terms.participant.many)}.
        </p>
      ) : (
        sorted.length === 0 && (
          <p className="text-sm text-good-ink">
            ✓ Every {lower(features.teams ? terms.team.one : terms.participant.one)} is on track.
          </p>
        )
      )}
      <ul className="space-y-2">
        {shown.map(({ id, title, href, ownerId, problems }) => (
          <li key={id} className="rounded-xl bg-muted px-3 py-2.5">
            <div className="flex items-baseline justify-between gap-2">
              <Link href={href} className="text-sm font-semibold hover:underline">
                {title}
              </Link>
              <span className="text-xs text-muted-foreground">
                {ownerId ? staffName(data, ownerId).split(" ")[0] : ""}
              </span>
            </div>
            <ul className="mt-1.5 space-y-2 sm:space-y-1.5">
              {problems.slice(0, REASONS).map((p) => (
                // On phones the button drops under the reason instead of squeezing it.
                <li
                  key={p.key}
                  className="grid grid-cols-[4.75rem_minmax(0,1fr)] items-baseline gap-x-2 gap-y-1 text-[13px] sm:grid-cols-[4.75rem_minmax(0,1fr)_auto]"
                >
                  <span>
                    <Pill bucket={p.bucket}>{LABEL[p.bucket]}</Pill>
                  </span>
                  <span className="min-w-0">
                    {p.person && (
                      <span className="font-medium">{p.person}: </span>
                    )}
                    <span className="text-muted-foreground">{p.reason}</span>
                  </span>
                  {p.req?.type === "complete_by" ? (
                    <Button
                      size="xs"
                      variant="outline"
                      className="col-start-2 justify-self-start sm:col-start-auto sm:justify-self-end"
                      onClick={() => toggleCompletion(p.req!.id, p.subjectId)}
                    >
                      Mark done
                    </Button>
                  ) : p.emails.length > 0 ? (
                    <span className="col-start-2 flex flex-wrap items-center gap-x-2 gap-y-0.5 sm:col-start-auto sm:flex-col sm:items-end">
                      <a
                        href={reminderHref(p.emails, `Reminder: ${p.req?.name ?? "CCP"}`, p.reason)}
                        onClick={() => addNudge(p.subjectId, p.req?.id)}
                        className={buttonVariants({
                          size: "xs",
                          variant: "outline",
                        })}
                      >
                        {nudged(p) ? "Nudge again" : "Nudge"}
                      </a>
                      {nudged(p) && (
                        <span className="text-[11px] whitespace-nowrap text-muted-foreground">
                          Reminder opened {formatDate(nudged(p)!)}
                        </span>
                      )}
                    </span>
                  ) : null}
                </li>
              ))}
              {problems.length > REASONS && (
                <li className="pl-[5.25rem] text-xs">
                  <Link
                    href={href}
                    className="font-medium text-ocean-600 hover:underline"
                  >
                    +{problems.length - REASONS} more
                  </Link>
                </li>
              )}
            </ul>
          </li>
        ))}
      </ul>
      {sorted.length > SHOWN && (
        <button
          type="button"
          onClick={() => setShowAll(!showAll)}
          className="pt-2 text-left text-xs font-medium text-ocean-600 hover:underline"
        >
          {showAll ? "Show fewer" : `Show all ${count}`}
        </button>
      )}
    </Card>
  );
}

function rank(b: Bucket): number {
  return b === "missing" ? 0 : b === "at_risk" ? 1 : 2;
}
