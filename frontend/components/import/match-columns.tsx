"use client";

// Step 2: what the list has, and where each of its columns goes.

import { CalendarDays, Handshake, Shapes, Upload, UsersRound } from "lucide-react";
import { Card } from "@/components/ui/card";
import { NativeSelect } from "@/components/native-select";
import {
  EVENT_TARGETS,
  FIELD_TYPE_LABELS,
  PARTNER_TARGETS,
  TEAM_TARGETS,
  type ImportKind,
  type ImportSheet,
} from "@/lib/importing";
import { IOS } from "@/lib/ios-colors";
import type { FieldDefinition } from "@/lib/types";
import { cn } from "@/lib/utils";
import { lower, useWorkspace } from "@/lib/workspace";

export function KindPicker({ sheet, kind, onPick }: { sheet: ImportSheet; kind: ImportKind; onPick: (k: ImportKind) => void }) {
  const { terms } = useWorkspace();
  const kinds: { kind: ImportKind; label: string; icon: typeof Upload; color: string }[] = [
    { kind: "participants", label: terms.participant.many, icon: UsersRound, color: IOS.orange },
    { kind: "teams", label: terms.team.many, icon: Shapes, color: IOS.indigo },
    { kind: "events", label: "Events", icon: CalendarDays, color: IOS.red },
    { kind: "partners", label: terms.partner.many, icon: Handshake, color: IOS.green },
  ];
  return (
    <div className="mb-4 flex flex-wrap items-center gap-2 text-sm">
      <span className="text-muted-foreground">This list has</span>
      <div className="flex gap-1 rounded-full bg-muted p-1" role="radiogroup" aria-label="What this list has">
        {kinds
          .filter((k) => sheet.guesses[k.kind])
          .map((k) => {
            const Icon = k.icon;
            const on = k.kind === kind;
            return (
              <button
                key={k.kind}
                role="radio"
                aria-checked={on}
                onClick={() => onPick(k.kind)}
                className={cn(
                  "flex items-center gap-1.5 rounded-full px-3.5 py-1.5 font-medium transition-all",
                  on ? "bg-background shadow-sm" : "text-muted-foreground hover:text-foreground",
                )}
              >
                <Icon className="size-4" style={{ color: k.color }} />
                {k.label}
              </button>
            );
          })}
      </div>
      {kind === sheet.kind && <span className="text-xs text-muted-foreground">Our best guess; change it if it&apos;s wrong.</span>}
    </div>
  );
}

export function ColumnMatcher({
  sheet,
  kind,
  columns,
  fields,
  onChange,
}: {
  sheet: ImportSheet;
  kind: ImportKind;
  columns: string[];
  fields: FieldDefinition[];
  onChange: (columns: string[]) => void;
}) {
  const { terms, features } = useWorkspace();
  const teamTargets = TEAM_TARGETS.map((t) => ({
    ...t,
    label:
      t.value === "team_name"
        ? `${terms.team.one} name`
        : t.value === "owner"
          ? terms.staff.one
          : t.value === "partner"
            ? terms.partner.one
            : t.label,
  }));
  const partnerTargets = PARTNER_TARGETS.map((t) => ({
    ...t,
    label:
      t.value === "owner"
        ? terms.staff.one
        : t.value === "team"
          ? `${terms.team.one} (links its project)`
          : t.label,
  }));
  const examples = sheet.headers.map((_, i) =>
    [...new Set(sheet.rows.map((r) => r[i]?.trim()).filter(Boolean))].slice(0, 3),
  );
  const set = (i: number, target: string) => onChange(columns.map((c, j) => (j === i ? target : c)));

  return (
    <Card className="mb-5 gap-4 rounded-2xl px-6 py-6">
      <div>
        <h2 className="font-semibold">Where each column goes</h2>
        <p className="text-sm text-muted-foreground">
          {kind === "participants"
            ? `We matched what we could. Columns that aren't name, email or ${lower(terms.team.one)} become new fields, so nothing is lost; choose “Don't import” for any you don't need.`
            : "We matched what we could. Choose where the rest go, or leave them out."}
        </p>
      </div>
      <div className="divide-y rounded-xl border">
        {sheet.headers.map((header, i) => (
          <div key={header + i} className="grid items-center gap-3 px-4 py-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)_15rem]">
            <div className="min-w-0">
              <div className={cn("truncate text-sm font-medium", columns[i] === "skip" && "text-muted-foreground line-through")}>
                {header}
              </div>
            </div>
            <div className="min-w-0 truncate text-xs text-muted-foreground">
              {examples[i].length ? examples[i].join(" · ") : "Empty"}
            </div>
            <NativeSelect aria-label={`Where “${header}” goes`} value={columns[i]} onChange={(e) => set(i, e.target.value)}>
              {kind !== "participants" &&
                (kind === "teams" ? teamTargets : kind === "partners" ? partnerTargets : EVENT_TARGETS).map((t) => (
                  <option key={t.value} value={t.value}>
                    {t.label}
                  </option>
                ))}
              {kind === "participants" && (
              <>
              <optgroup label="Who they are">
                <option value="name">Full name</option>
                <option value="first_name">First name</option>
                <option value="last_name">Last name</option>
                <option value="email">Email</option>
                {features.teams && <option value="team">{terms.team.one}</option>}
              </optgroup>
              {fields.length > 0 && (
                <optgroup label="Your fields">
                  {fields.map((f) => (
                    <option key={f.id} value={`field:${f.id}`}>
                      {f.label}
                    </option>
                  ))}
                </optgroup>
              )}
              <optgroup label="Make a new field">
                {Object.entries(FIELD_TYPE_LABELS).map(([type, label]) => (
                  <option key={type} value={`new:${type}`}>
                    New field: {label}
                  </option>
                ))}
              </optgroup>
              </>
              )}
              <option value="skip">Don&apos;t import</option>
            </NativeSelect>
          </div>
        ))}
      </div>
    </Card>
  );
}
