"use client";

// Every cohort of the program, so past ones can be opened to look at.

import { useEffect, useState } from "react";
import { Eye } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useCohort, type CohortSummary } from "@/lib/store";

export function CohortListCard() {
  const { data, viewing, viewCohort } = useCohort();
  const [cohorts, setCohorts] = useState<CohortSummary[]>();
  const [error, setError] = useState<string>();

  // Reloaded when the current cohort changes, so a new one shows up.
  const current = viewing ? undefined : data.cohort.id;
  useEffect(() => {
    api<CohortSummary[]>("/cohorts")
      .then(setCohorts)
      .catch((e: Error) => setError(e.message));
  }, [current]);

  if (!cohorts || cohorts.length < 2) return null;

  async function open(cohort: CohortSummary) {
    setError(undefined);
    try {
      await viewCohort(cohort);
      window.scrollTo({ top: 0 });
    } catch (e) {
      setError((e as Error).message);
    }
  }

  const shown = viewing?.id ?? cohorts.find((c) => c.current)?.id;
  return (
    <Card className="gap-3 rounded-2xl px-6 py-6">
      <h2 className="font-semibold">All cohorts</h2>
      <p className="text-sm text-muted-foreground">
        Open a past cohort to look back at its people, teams and statuses. Past cohorts can&apos;t be changed.
      </p>
      <ul className="divide-y rounded-xl border">
        {cohorts.map((c) => (
          <li key={c.id} className="flex items-center justify-between gap-3 px-3 py-2.5 text-sm">
            <div>
              <div className="font-medium">
                {c.name}
                {c.current && <span className="font-normal text-muted-foreground"> · current</span>}
              </div>
              <div className="text-xs text-muted-foreground">
                {formatDate(c.startDate)} – {formatDate(c.endDate)}
              </div>
            </div>
            {c.id === shown ? (
              <span className="text-xs text-muted-foreground">Showing</span>
            ) : (
              <Button size="sm" variant="outline" onClick={() => open(c)}>
                <Eye /> {c.current ? "Back to current" : "View"}
              </Button>
            )}
          </li>
        ))}
      </ul>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
    </Card>
  );
}
