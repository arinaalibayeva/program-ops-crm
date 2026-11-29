"use client";

// Starting the program's next cohort from Program settings. The app then shows
// the new cohort; the current one's data is kept and is in the export.

import { useState } from "react";
import { ArrowRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { formatDate } from "@/lib/format";
import { nextCohortProblem, type NewCohort } from "@/lib/next-cohort";
import { useCohort } from "@/lib/store";
import type { CohortData } from "@/lib/types";

const DAY = 86_400_000;

function addDays(date: string, days: number): string {
  return new Date(Date.parse(`${date}T00:00:00Z`) + days * DAY).toISOString().slice(0, 10);
}

/** A guess at the next cohort: the same length, starting the week after this one ends. */
function suggestion(d: CohortData): NewCohort {
  const length = Math.round((Date.parse(d.cohort.endDate) - Date.parse(d.cohort.startDate)) / DAY);
  const start = addDays(d.cohort.endDate, 7);
  const month = Number(start.slice(5, 7));
  const season = month <= 5 ? "Spring" : month <= 8 ? "Summer" : "Fall";
  return {
    name: `${season} ${start.slice(0, 4)}`,
    startDate: start,
    endDate: addDays(start, length),
    copyRequirements: true,
    copyEvents: false,
    carryParticipants: false,
  };
}

export function NextCohortCard({ canEdit }: { canEdit: boolean }) {
  const { data, startNextCohort } = useCohort();
  const [open, setOpen] = useState(false);
  const [values, setValues] = useState<NewCohort>(() => suggestion(data));
  const [error, setError] = useState<string>();
  const active = data.enrollments.filter((e) => e.status === "active").length;

  function close(next: boolean) {
    if (next) setValues(suggestion(data));
    setError(undefined);
    setOpen(next);
  }

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const problem = nextCohortProblem(data, values);
    if (problem) return setError(problem);
    startNextCohort(values);
    close(false);
  }

  const options: { key: "copyRequirements" | "copyEvents" | "carryParticipants"; label: string; hint: string }[] = [
    {
      key: "copyRequirements",
      label: `Copy requirements (${data.requirements.length})`,
      hint: "Due dates move to match the new start.",
    },
    { key: "copyEvents", label: `Copy events (${data.events.length})`, hint: "Dates move to match the new start." },
    {
      key: "carryParticipants",
      label: `Bring participants along (${active})`,
      hint: "Everyone still active joins the new cohort, without a team.",
    },
  ];

  return (
    <Card className="gap-3 rounded-2xl px-6 py-6">
      <h2 className="font-semibold">Next cohort</h2>
      <p className="text-sm text-muted-foreground">
        When {data.cohort.name} ends ({formatDate(data.cohort.endDate)}), start the next one. Participant fields,
        partners and record types carry over by themselves.
      </p>
      {canEdit && (
        <Button variant="outline" className="self-start" onClick={() => close(true)}>
          Start next cohort <ArrowRight />
        </Button>
      )}
      <Dialog open={open} onOpenChange={close}>
        <DialogContent className="sm:max-w-lg">
          <form onSubmit={submit} className="space-y-4">
            <DialogHeader>
              <DialogTitle>Start next cohort</DialogTitle>
              <DialogDescription>
                The app switches to the new cohort straight away. {data.cohort.name}&apos;s data is kept, and the
                organization export below includes it.
              </DialogDescription>
            </DialogHeader>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="next-name">Name</Label>
                <Input
                  id="next-name"
                  maxLength={200}
                  value={values.name}
                  onChange={(e) => setValues({ ...values, name: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="next-start">Starts</Label>
                <Input
                  id="next-start"
                  type="date"
                  value={values.startDate}
                  onChange={(e) => setValues({ ...values, startDate: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="next-end">Ends</Label>
                <Input
                  id="next-end"
                  type="date"
                  value={values.endDate}
                  onChange={(e) => setValues({ ...values, endDate: e.target.value })}
                />
              </div>
            </div>
            <fieldset className="space-y-2.5">
              <legend className="mb-2 text-sm font-medium">Bring over from {data.cohort.name}</legend>
              {options.map((o) => (
                <label key={o.key} className="flex items-start gap-2.5 text-sm">
                  <input
                    type="checkbox"
                    className="mt-0.5"
                    checked={values[o.key]}
                    onChange={(e) => setValues({ ...values, [o.key]: e.target.checked })}
                  />
                  <span>
                    {o.label}
                    <span className="block text-xs text-muted-foreground">{o.hint}</span>
                  </span>
                </label>
              ))}
            </fieldset>
            {error && (
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
            )}
            <DialogFooter>
              <Button type="submit">Start {values.name.trim() || "cohort"}</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </Card>
  );
}
