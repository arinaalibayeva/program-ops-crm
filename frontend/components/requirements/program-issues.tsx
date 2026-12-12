"use client";

import Link from "next/link";
import { AlertTriangle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useCohort } from "@/lib/store";
import type { ProgramIssue } from "@/lib/types";

const ORDER: Record<ProgramIssue["kind"], number> = { program_wide: 0, attendance: 1, setup: 2 };

/**
 * Problems about the program, not any one person: most of them failing the
 * same rule, a rule that can't be judged yet, attendance nobody took. The
 * backend keeps these off each person's and team's list so they aren't
 * repeated for everyone, which makes this the one place they show.
 */
export function ProgramIssues({ onOpenRule }: { onOpenRule: (requirementId: string) => void }) {
  const { data, setAttendanceTaken } = useCohort();
  const issues = Object.values(data.statuses?.programIssues ?? {}).sort(
    (a, b) => ORDER[a.kind] - ORDER[b.kind] || a.title.localeCompare(b.title),
  );
  if (issues.length === 0) return null;

  return (
    <Card className="gap-2 rounded-2xl border-warn/40 px-5 py-4">
      <h2 className="flex items-center gap-2 font-semibold">
        <AlertTriangle className="size-4 text-warn-ink" />
        Across the program
      </h2>
      <ul className="divide-y">
        {issues.map((issue) => (
          <li key={issue.id} className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 py-2 text-sm">
            <div className="min-w-0">
              <div className="font-medium">
                {issue.title}
                {issue.count !== undefined && issue.total !== undefined && (
                  <span className="ml-2 text-xs font-normal text-muted-foreground tabular-nums">
                    {issue.count} of {issue.total}
                  </span>
                )}
              </div>
              <div className="text-muted-foreground">{issue.reason}</div>
              <div className="text-xs">Next: {issue.nextStep}</div>
            </div>
            <div className="flex shrink-0 gap-2">
              {issue.eventId && (
                <>
                  <Link
                    href={`/admin/events/${issue.eventId}`}
                    className="inline-flex h-7 items-center rounded-md border px-2.5 text-xs font-medium hover:bg-muted"
                  >
                    Take attendance
                  </Link>
                  <Button size="xs" variant="outline" onClick={() => setAttendanceTaken(issue.eventId!, true)}>
                    Mark taken
                  </Button>
                </>
              )}
              {issue.requirementId && (
                <Button size="xs" variant="outline" onClick={() => onOpenRule(issue.requirementId!)}>
                  Open rule
                </Button>
              )}
            </div>
          </li>
        ))}
      </ul>
    </Card>
  );
}
