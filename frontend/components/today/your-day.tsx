"use client";

import Link from "next/link";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { formatEventTime, takesAttendance } from "@/lib/events";
import { formatDate } from "@/lib/format";
import { linkLabel, targetHref } from "@/lib/records";
import { waitingNudges } from "@/lib/reminders";
import { useCohort } from "@/lib/store";
import { rankedGroups } from "@/lib/today";
import { cn } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";

/**
 * Today's events, with attendance to take once they're over, and nudges
 * that are due a check and aren't already in "Needs you" (a partner's, say).
 * Notes' follow-ups are in "My list".
 */
export function YourDay({ className }: { className?: string }) {
  const { data, closeNudge, setAttendanceTaken, participantStatuses, teamStatuses } = useCohort();
  const { terms, features } = useWorkspace();
  // Needs you lists these with their problem, and a Sorted button, so they aren't repeated here.
  const inNeedsYou = new Set(
    rankedGroups(data, participantStatuses, teamStatuses, { teams: features.teams, teamWord: terms.team.one })
      .flatMap((g) => g.problems)
      .flatMap((p) => (p.nudge ? [p.nudge.id] : [])),
  );
  const events = data.events.filter(
    (e) => e.category !== "deadline" && e.date <= data.today && (e.endDate ?? e.date) >= data.today,
  );
  const waiting = waitingNudges(data).filter((n) => !inNeedsYou.has(n.id));
  const due = waiting.filter((n) => !n.followUpOn || n.followUpOn <= data.today);
  const requirement = (id?: string) => data.requirements.find((r) => r.id === id)?.name;
  const who = (id: string) => {
    const kind = data.teams.some((t) => t.id === id)
      ? "team"
      : data.partners.some((p) => p.id === id)
        ? "partner"
        : "participant";
    return kind === "partner"
      ? { label: data.partners.find((p) => p.id === id)!.name, href: `/admin/partners/${id}` }
      : { label: linkLabel(data, kind, id), href: targetHref(kind, id) };
  };

  return (
    <Card className={cn("gap-2 rounded-2xl px-5", className)}>
      <h2 className="font-semibold">Your day</h2>
      <section className="space-y-1">
        <h3 className="text-[11px] font-semibold tracking-wide text-muted-foreground uppercase">Today</h3>
        {events.length === 0 ? (
          <p className="text-sm text-muted-foreground">No events today.</p>
        ) : (
          <ul className="divide-y border-t">
            {events.map((e) => {
              const marked = data.attendance.filter((a) => a.eventId === e.id).length;
              const counted = takesAttendance(e);
              return (
                <li key={e.id} className="flex items-center justify-between gap-3 py-2">
                  <Link href={`/admin/events/${e.id}`} className="min-w-0 hover:underline">
                    <span className="block truncate text-sm font-medium">{e.title}</span>
                    <span className="block text-xs text-muted-foreground">
                      {formatEventTime(e)}
                      {counted && e.checkinCode && ` · check-in code ${e.checkinCode}`}
                      {counted && ` · ${marked} here`}
                    </span>
                  </Link>
                  {counted &&
                    (e.attendanceTaken ? (
                      <span className="shrink-0 text-xs text-good-ink">✓ Taken</span>
                    ) : (
                      <Button size="xs" variant="outline" onClick={() => setAttendanceTaken(e.id, true)}>
                        Attendance done
                      </Button>
                    ))}
                </li>
              );
            })}
          </ul>
        )}
      </section>
      {due.length > 0 && (
        <section className="space-y-1 pt-2">
          <h3 className="text-[11px] font-semibold tracking-wide text-muted-foreground uppercase">
            Nudges to check
          </h3>
          <ul className="divide-y border-t">
            {due.map((n) => {
              const s = who(n.subjectId);
              return (
                <li key={n.id} className="flex items-center justify-between gap-3 py-2 text-[13px]">
                  <span className="min-w-0">
                    <Link href={s.href} className="font-medium hover:underline">
                      {s.label}
                    </Link>
                    <span className="text-muted-foreground">
                      {requirement(n.requirementId) ? `: ${requirement(n.requirementId)}` : ""} · nudged{" "}
                      {formatDate(n.sentOn)}
                    </span>
                    {n.outcome === "escalated" && (
                      <span className="block text-xs font-medium text-bad-ink">
                        Still not sorted after the follow-up date. Try a call or a meeting.
                      </span>
                    )}
                  </span>
                  <span className="flex shrink-0 gap-1.5">
                    <Link href={s.href} className={buttonVariants({ size: "xs", variant: "outline" })}>
                      Open
                    </Link>
                    <Button size="xs" variant="ghost" onClick={() => closeNudge(n.id)}>
                      Sorted
                    </Button>
                  </span>
                </li>
              );
            })}
          </ul>
        </section>
      )}
    </Card>
  );
}
