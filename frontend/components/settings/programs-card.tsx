"use client";

// The organization's programs: switch between them, or add another (a
// summer course next to a fellowship). Each person works in one at a time.

import { useEffect, useId, useState } from "react";
import { ArrowRightLeft, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/native-select";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { useCohort } from "@/lib/store";
import type { NewProgram, ProgramSummary } from "@/lib/types";
import { lower, presetFor, useWorkspace } from "@/lib/workspace";

const TEMPLATES: { value: NonNullable<NewProgram["template"]>; label: string }[] = [
  { value: "blank", label: "Start empty" },
  { value: "fellowship", label: "Fellowship requirements" },
  { value: "course", label: "Course requirements" },
  { value: "hackathon", label: "Hackathon requirements" },
];

export function ProgramsCard({ canAdd }: { canAdd: boolean }) {
  const { data, createProgram, openProgram } = useCohort();
  const { kind, terms } = useWorkspace();
  const [programs, setPrograms] = useState<ProgramSummary[]>();
  const [adding, setAdding] = useState(false);
  const [name, setName] = useState("");
  const [template, setTemplate] = useState<NewProgram["template"]>(presetFor(kind).template);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const nameId = useId();
  const templateId = useId();

  // Reloaded when the program changes, so the list shows which one is open.
  const current = data.program.id;
  useEffect(() => {
    api<ProgramSummary[]>("/programs")
      .then(setPrograms)
      .catch((e: Error) => setError(e.message));
  }, [current]);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError(undefined);
    try {
      await action();
      window.scrollTo({ top: 0 });
      return true;
    } catch (e) {
      setError((e as Error).message);
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function add(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) return setError("Enter a name for the program.");
    if (await run(() => createProgram({ name: name.trim(), template }))) {
      setAdding(false);
      setName("");
    }
  }

  return (
    <Card className="gap-3 rounded-2xl px-6 py-6">
      <div className="flex items-start justify-between gap-3">
        <div className="space-y-1">
          <h2 className="font-semibold">Programs</h2>
          <p className="text-sm text-muted-foreground">
            Run several programs side by side. Each has its own cohorts, {lower(terms.participant.many)} and
            requirements; your staff and settings are shared.
          </p>
        </div>
        {canAdd && !adding && (
          <Button size="sm" variant="outline" onClick={() => setAdding(true)}>
            <Plus /> New program
          </Button>
        )}
      </div>

      {programs && (
        <ul className="divide-y rounded-xl border">
          {programs.map((p) => (
            <li key={p.id} className="flex items-center justify-between gap-3 px-3 py-2.5 text-sm">
              <div className="min-w-0">
                <div className="truncate font-medium">
                  {p.name}
                  {p.current && <span className="font-normal text-muted-foreground"> · open</span>}
                </div>
                <div className="text-xs text-muted-foreground">
                  {p.cohortName} · {formatDate(p.startDate)} – {formatDate(p.endDate)} · {p.participants}{" "}
                  {lower(p.participants === 1 ? terms.participant.one : terms.participant.many)}
                </div>
              </div>
              {p.current ? (
                <span className="text-xs text-muted-foreground">Open</span>
              ) : (
                <Button size="sm" variant="outline" disabled={busy} onClick={() => run(() => openProgram(p.id))}>
                  <ArrowRightLeft /> Switch
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}

      {adding && (
        <form onSubmit={add} className="space-y-3 rounded-xl border bg-muted/30 p-4">
          <div className="space-y-1.5">
            <Label htmlFor={nameId}>Name</Label>
            <Input
              id={nameId}
              value={name}
              autoFocus
              maxLength={120}
              placeholder="Summer Research Program"
              onChange={(e) => setName(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor={templateId}>Start with</Label>
            <NativeSelect
              id={templateId}
              value={template}
              onChange={(e) => setTemplate(e.target.value as NewProgram["template"])}
            >
              {TEMPLATES.map((t) => (
                <option key={t.value} value={t.value}>
                  {t.label}
                </option>
              ))}
            </NativeSelect>
            <p className="text-xs text-muted-foreground">
              It starts today and runs about a semester; change the dates above once it&apos;s open.
            </p>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="ghost" onClick={() => setAdding(false)} disabled={busy}>
              Cancel
            </Button>
            <Button type="submit" disabled={busy}>
              {busy ? "Adding…" : "Add and open"}
            </Button>
          </div>
        </form>
      )}

      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
    </Card>
  );
}
