"use client";

// The sign-up answers, changeable later: what things are called, which parts
// of the app show, and how times are written. Turning a part off only hides it.

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/ios-switch";
import { useCohort } from "@/lib/store";
import { cn } from "@/lib/utils";
import { presetFor, useWorkspace, type Features, type Setup, type Terms } from "@/lib/workspace";

const WORDS: { key: keyof Terms; label: string; feature?: keyof Features }[] = [
  { key: "participant", label: "People in the program" },
  { key: "team", label: "Groups", feature: "teams" },
  { key: "staff", label: "Staff" },
  { key: "partner", label: "Outside organizations", feature: "partners" },
];

const PARTS: { key: keyof Features; label: string; detail: string }[] = [
  { key: "teams", label: "Teams", detail: "People work in groups, each looked after by a staff member." },
  { key: "partners", label: "Partners", detail: "Outside organizations, their contacts and meetings." },
  { key: "forms", label: "Forms", detail: "Applications, check-ins and surveys." },
];

export function WorkspaceCard({ canEdit }: { canEdit: boolean }) {
  const saved = useWorkspace();
  const { updateSetup } = useCohort();
  const [draft, setDraft] = useState<Setup>(saved);
  const [done, setDone] = useState(false);
  const changed = JSON.stringify(draft) !== JSON.stringify(saved);
  const blank = Object.values(draft.terms).some((t) => !t.one.trim() || !t.many.trim());

  const setTerm = (key: keyof Terms, patch: Partial<Terms[keyof Terms]>) => {
    setDone(false);
    setDraft((d) => ({ ...d, terms: { ...d.terms, [key]: { ...d.terms[key], ...patch } } }));
  };
  const setFeature = (key: keyof Features, on: boolean) => {
    setDone(false);
    setDraft((d) => ({ ...d, features: { ...d.features, [key]: on } }));
  };

  return (
    <Card className="gap-6 rounded-2xl px-6 py-6">
      <div className="space-y-1">
        <h2 className="font-semibold">Your workspace</h2>
        <p className="text-sm text-muted-foreground">
          Set up for a {presetFor(saved.kind).label.toLowerCase()}. Change the words and sections your team sees.
        </p>
      </div>

      <section className="space-y-3">
        <h3 className="text-sm font-semibold">Words</h3>
        <div className="grid grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)_minmax(0,1fr)] items-center gap-x-2 gap-y-2 text-sm">
          <span />
          <span className="text-xs text-muted-foreground">One</span>
          <span className="text-xs text-muted-foreground">Many</span>
          {WORDS.filter((w) => !w.feature || draft.features[w.feature]).map((w) => (
            <WordRow key={w.key} label={w.label} id={w.key} term={draft.terms[w.key]} disabled={!canEdit} onChange={(p) => setTerm(w.key, p)} />
          ))}
        </div>
      </section>

      <section className="space-y-3">
        <h3 className="text-sm font-semibold">Sections</h3>
        <ul className="divide-y rounded-xl border">
          {PARTS.map((p) => (
            <li key={p.key} className="flex items-center justify-between gap-4 px-4 py-3">
              <div>
                <div className="text-sm font-medium">{p.label}</div>
                <div className="text-xs text-muted-foreground">{p.detail}</div>
              </div>
              <Switch
                label={p.label}
                on={draft.features[p.key]}
                disabled={!canEdit}
                onChange={(on) => setFeature(p.key, on)}
              />
            </li>
          ))}
        </ul>
        <p className="text-xs text-muted-foreground">Turning a section off hides it. Nothing in it is deleted.</p>
      </section>

      <section className="flex items-center justify-between gap-4">
        <h3 className="text-sm font-semibold">Times</h3>
        <div className="grid grid-cols-2 gap-1 rounded-full bg-muted p-1 text-sm">
          {(["12h", "24h"] as const).map((f) => (
            <button
              key={f}
              type="button"
              disabled={!canEdit}
              aria-pressed={draft.timeFormat === f}
              onClick={() => (setDone(false), setDraft((d) => ({ ...d, timeFormat: f })))}
              className={cn(
                "rounded-full px-4 py-1.5 font-medium text-muted-foreground transition-all",
                draft.timeFormat === f && "bg-background text-foreground shadow-sm",
              )}
            >
              {f === "12h" ? "2:30 PM" : "14:30"}
            </button>
          ))}
        </div>
      </section>

      {canEdit && (
        <div className="flex items-center justify-end gap-3">
          {done && <span className="text-sm text-good-ink">Saved</span>}
          {blank && <span className="text-sm text-destructive">Fill in every word.</span>}
          <Button
            disabled={!changed || blank}
            onClick={() => {
              updateSetup(draft);
              setDone(true);
            }}
          >
            Save workspace
          </Button>
        </div>
      )}
    </Card>
  );
}

function WordRow({
  id,
  label,
  term,
  disabled,
  onChange,
}: {
  id: string;
  label: string;
  term: Terms[keyof Terms];
  disabled: boolean;
  onChange: (patch: Partial<Terms[keyof Terms]>) => void;
}) {
  return (
    <>
      <span className="text-sm">{label}</span>
      <Input
        aria-label={`${label}, one`}
        id={`word-${id}-one`}
        maxLength={40}
        value={term.one}
        disabled={disabled}
        onChange={(e) => onChange({ one: e.target.value })}
      />
      <Input
        aria-label={`${label}, many`}
        id={`word-${id}-many`}
        maxLength={40}
        value={term.many}
        disabled={disabled}
        onChange={(e) => onChange({ many: e.target.value })}
      />
    </>
  );
}
