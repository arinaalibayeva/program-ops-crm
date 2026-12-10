"use client";

// Shown on every admin page while a past cohort is open, with the way back.

import { History } from "lucide-react";
import { Button } from "@/components/ui/button";
import { formatDate } from "@/lib/format";
import { useCohort } from "@/lib/store";

export function PastCohortBanner() {
  const { viewing, viewCohort } = useCohort();
  if (!viewing) return null;
  return (
    <div className="mb-6 flex flex-wrap items-center gap-x-3 gap-y-2 rounded-2xl border border-primary/30 bg-card px-4 py-3 text-sm">
      <History className="size-4 shrink-0 text-muted-foreground" />
      <span className="min-w-0 flex-1">
        You&apos;re looking at <span className="font-medium">{viewing.name}</span> (
        {formatDate(viewing.startDate)} – {formatDate(viewing.endDate)}), a past cohort. Nothing here can be changed.
      </span>
      <Button size="sm" onClick={() => viewCohort({ ...viewing, current: true })}>
        Back to the current cohort
      </Button>
    </div>
  );
}
