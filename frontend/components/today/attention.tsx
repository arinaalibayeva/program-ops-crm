"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowDown, ArrowUp } from "lucide-react";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";
import { bucketOf } from "@/lib/requirement-insights";
import { emailOf, reminderHref } from "@/lib/reminders";
import { activeMembers } from "@/lib/requirements";
import { staffName } from "@/lib/staff";
import { useCohort } from "@/lib/store";
import { useProfile } from "@/lib/profile";
import { isMine, rankedGroups, summaryOf, type Problem } from "@/lib/today";
import { lower, useWorkspace } from "@/lib/workspace";
import { Pill } from "@/components/requirements/status-styles";
import type { FlagStatus } from "@/lib/types";

/** The top few; the rest are a click away. */
const SHOWN = 5;
/** Problems listed per group before "+N more", which opens the team or person. */
const REASONS = 3;

const WORD: Record<FlagStatus, string> = { at_risk: "At risk", late: "Late", cant_meet: "Can't meet" };

/**
 * Who needs you, most urgent first: each with why, and the next step.
 * Staff who look after teams see theirs first; everyone can switch to all.
 */
export function Attention({ className }: { className?: string }) {
  const { data, participantStatuses, teamStatuses, toggleCompletion, addNudge } = useCohort();
  const { profile } = useProfile();
  const { terms, features } = useWorkspace();
  const [showAll, setShowAll] = useState(false);
  const ownsTeams = !!profile?.id && data.teams.some((t) => t.ownerId === profile.id);
  // Managers see everyone; staff start on their own teams.
  const [mineOnly, setMineOnly] = useState<boolean | null>(null);
  const mine = mineOnly ?? (ownsTeams && profile?.role !== "manager");

  const all = rankedGroups(data, participantStatuses, teamStatuses, {
    teams: features.teams,
    teamWord: terms.team.one,
  });
  const groups = mine ? all.filter((g) => isMine(data, g, profile?.id)) : all;
  const shown = showAll ? groups : groups.slice(0, SHOWN);
  const unit = features.teams ? terms.team : { one: "person", many: "people" };
  const count = `${groups.length} ${lower(groups.length === 1 ? unit.one : unit.many)}`;
  const empty = features.teams ? data.teams.length === 0 : data.enrollments.length === 0;

  const emails = (p: Problem) =>
    p.person
      ? [emailOf(data, p.subjectId) ?? ""].filter(Boolean)
      : data.teams.some((t) => t.id === p.subjectId)
        ? activeMembers(data, p.subjectId).flatMap((e) => emailOf(data, e.id) ?? [])
        : [emailOf(data, p.subjectId) ?? ""].filter(Boolean);

  return (
    <Card className={cn("gap-1 rounded-2xl px-5", className)}>
      <div className="flex items-baseline justify-between gap-2 pb-2">
        <h2 className="font-semibold">Needs you</h2>
        <span className="flex items-baseline gap-3 text-xs text-muted-foreground">
          {ownsTeams && (
            <span className="inline-flex rounded-md bg-muted p-0.5">
              {[
                { on: true, label: `My ${lower(terms.team.many)}` },
                { on: false, label: "Everyone" },
              ].map((o) => (
                <button
                  key={o.label}
                  type="button"
                  onClick={() => setMineOnly(o.on)}
                  className={cn(
                    "rounded px-2 py-0.5",
                    mine === o.on && "bg-background font-medium text-foreground shadow-sm",
                  )}
                >
                  {o.label}
                </button>
              ))}
            </span>
          )}
          {count}
        </span>
      </div>
      {empty ? (
        <p className="text-sm text-muted-foreground">
          Nothing yet. {features.teams ? terms.team.many : terms.participant.many} that are falling behind will
          show here once you&apos;ve added {lower(terms.participant.many)}.
        </p>
      ) : (
        groups.length === 0 && (
          <p className="text-sm text-good-ink">
            ✓ {mine ? `Your ${lower(terms.team.many)} are` : `Every ${lower(features.teams ? terms.team.one : terms.participant.one)} is`} on track.
          </p>
        )
      )}
      <ol className="space-y-2">
        {shown.map((g, i) => {
          const { id, title, href, ownerId, problems, trend } = g;
          return (
          <li key={id} className="rounded-xl bg-muted px-3 py-2.5">
            <div className="flex items-baseline justify-between gap-2">
              <Link href={href} className="text-sm font-semibold hover:underline">
                <span className="mr-1.5 text-muted-foreground tabular-nums">{i + 1}</span>
                {title}
              </Link>
              <span className="flex items-baseline gap-2 text-xs text-muted-foreground">
                {trend && (
                  <span
                    className={cn(
                      "inline-flex items-center gap-0.5",
                      trend === "worse" ? "text-bad-ink" : "text-good-ink",
                    )}
                    title="Compared with a week ago"
                  >
                    {trend === "worse" ? <ArrowDown className="size-3" /> : <ArrowUp className="size-3" />}
                    {trend === "worse" ? "Worse" : "Better"}
                  </span>
                )}
                {ownerId && !mine ? staffName(data, ownerId).split(" ")[0] : ""}
              </span>
            </div>
            {/* Who's struggling and why, in a sentence; each reason and next step is below. */}
            <p className="mt-0.5 text-[13px] font-medium">{summaryOf(data, g)}</p>
            <ul className="mt-1.5 space-y-2">
              {problems.slice(0, REASONS).map((p) => {
                const req = data.requirements.find((r) => r.id === p.requirementId);
                const to = emails(p);
                return (
                  <li
                    key={p.key}
                    className="grid grid-cols-[4.75rem_minmax(0,1fr)] items-baseline gap-x-2 gap-y-1 text-[13px] sm:grid-cols-[4.75rem_minmax(0,1fr)_auto]"
                  >
                    <span>
                      <Pill bucket={bucketOf(p.status)}>{WORD[p.status]}</Pill>
                    </span>
                    <span className="min-w-0">
                      {p.person && <span className="font-medium">{p.person}: </span>}
                      <span className="text-muted-foreground">{p.reason}</span>
                      <span className="block text-xs">
                        {p.nudge?.outcome === "escalated" ? (
                          <span className="font-medium text-bad-ink">
                            Nudged {formatDate(p.nudge.sentOn)}, still not sorted. {p.nextStep}
                          </span>
                        ) : p.nudge ? (
                          <span className="text-muted-foreground">
                            Nudged {formatDate(p.nudge.sentOn)}
                            {p.nudge.followUpOn && ` · check back ${formatDate(p.nudge.followUpOn)}`}
                          </span>
                        ) : (
                          <>Next: {p.nextStep}</>
                        )}
                      </span>
                    </span>
                    {req?.type === "complete_by" ? (
                      <Button
                        size="xs"
                        variant="outline"
                        className="col-start-2 justify-self-start sm:col-start-auto sm:justify-self-end"
                        onClick={() => toggleCompletion(req.id, p.subjectId)}
                      >
                        {p.status === "late" ? "Accept late" : "Mark done"}
                      </Button>
                    ) : to.length > 0 ? (
                      <a
                        href={reminderHref(to, `Reminder: ${req?.name ?? p.reason}`, `${p.reason}\n\n${p.nextStep}`)}
                        onClick={() => addNudge(p.subjectId, req?.id)}
                        className={cn(
                          buttonVariants({ size: "xs", variant: "outline" }),
                          "col-start-2 justify-self-start sm:col-start-auto sm:justify-self-end",
                        )}
                      >
                        {p.nudge ? "Nudge again" : "Nudge"}
                      </a>
                    ) : null}
                  </li>
                );
              })}
              {problems.length > REASONS && (
                <li className="pl-[5.25rem] text-xs">
                  <Link href={href} className="font-medium text-ocean-600 hover:underline">
                    +{problems.length - REASONS} more
                  </Link>
                </li>
              )}
            </ul>
          </li>
          );
        })}
      </ol>
      {groups.length > SHOWN && (
        <button
          type="button"
          onClick={() => setShowAll(!showAll)}
          className="pt-2 text-left text-xs font-medium text-ocean-600 hover:underline"
        >
          {showAll ? "Show the top few" : `Show all ${count}`}
        </button>
      )}
    </Card>
  );
}
