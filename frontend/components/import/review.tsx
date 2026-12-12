"use client";

// Step 3: what importing will do, row by row, before anything is saved.

import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Switch } from "@/components/ui/ios-switch";
import { api } from "@/lib/api";
import { EVENT_CATEGORY_LABELS } from "@/lib/events";
import {
  FIELD_TYPE_LABELS,
  type DateOrder,
  type ImportAction,
  type ImportKind,
  type ImportPreview,
  type ImportSheet,
} from "@/lib/importing";
import { IOS } from "@/lib/ios-colors";
import { cn } from "@/lib/utils";
import { lower, useWorkspace } from "@/lib/workspace";

const ACTION_LOOK: Record<ImportAction, { label: string; color: string }> = {
  add: { label: "New", color: IOS.green },
  update: { label: "Update", color: IOS.blue },
  unchanged: { label: "No change", color: "#8e8e93" },
  skip: { label: "Skipped", color: IOS.orange },
};

export function Review({
  sheet,
  kind,
  columns,
  dateOrders,
  onDateOrder,
  update,
  onUpdate,
  canSync,
  keepSynced,
  onKeepSynced,
  importing,
  importError,
  onImport,
}: {
  sheet: ImportSheet;
  kind: ImportKind;
  columns: string[];
  dateOrders: Record<string, DateOrder>;
  onDateOrder: (header: string, order: DateOrder) => void;
  update: boolean;
  onUpdate: (on: boolean) => void;
  canSync: boolean;
  keepSynced: boolean;
  onKeepSynced: (on: boolean) => void;
  importing: boolean;
  importError?: string;
  onImport: () => void;
}) {
  const { terms } = useWorkspace();
  const noun = (n: number) =>
    kind === "events"
      ? n === 1 ? "event" : "events"
      : lower(
          kind === "teams"
            ? n === 1 ? terms.team.one : terms.team.many
            : kind === "partners"
              ? n === 1 ? terms.partner.one : terms.partner.many
              : n === 1 ? terms.participant.one : terms.participant.many,
        );
  const [preview, setPreview] = useState<ImportPreview>();
  const [problem, setProblem] = useState<string>();
  const [filter, setFilter] = useState<ImportAction | "all">("all");

  // Asked for again a moment after the columns change, so choosing several in a row asks once.
  const ask = useRef(0);
  useEffect(() => {
    const id = ++ask.current;
    const timer = setTimeout(() => {
      api<ImportPreview>("/import/preview", {
        body: { kind, headers: sheet.headers, rows: sheet.rows, columns, update, dateOrders },
      })
        .then((p) => {
          if (id !== ask.current) return;
          setPreview(p);
          setProblem(undefined);
        })
        .catch((e: Error) => {
          if (id !== ask.current) return;
          setPreview(undefined);
          setProblem(e.message);
        });
    }, 250);
    return () => clearTimeout(timer);
  }, [sheet, kind, columns, update, dateOrders]);

  // Extra columns in the table: people's fields, or an event's place, host and type.
  const shownHeaders =
    kind === "participants"
      ? sheet.headers.filter((_, i) => columns[i].startsWith("field:") || columns[i].startsWith("new:"))
      : kind === "events"
        ? ["location", "host", "category"]
        : kind === "partners"
          ? ["stage", "owner"]
          : [];
  const headerLabel = (h: string) =>
    kind === "events"
      ? ({ location: "Location", host: "Host", category: "Type" } as Record<string, string>)[h]
      : kind === "partners"
        ? ({ stage: "Stage", owner: terms.staff.one } as Record<string, string>)[h]
        : h;
  const [titleLabel, detailLabel] =
    kind === "events"
      ? ["Event", "When"]
      : kind === "teams"
        ? [terms.team.one, "Members"]
        : kind === "partners"
          ? [terms.partner.one, "Contacts"]
          : ["Name", "Email"];
  const rows = preview?.rows.filter((r) => filter === "all" || r.action === filter) ?? [];
  const doing = (preview?.added ?? 0) + (preview?.updated ?? 0);
  const dates = Object.entries(preview?.dateOrders ?? {});

  return (
    <Card className="gap-4 rounded-2xl px-0 py-6">
      <div className="flex flex-wrap items-start justify-between gap-4 px-6">
        <div className="space-y-1">
          <h2 className="font-semibold">What will happen</h2>
          {preview && (
            <div className="flex flex-wrap gap-1.5" role="tablist" aria-label="Show rows">
              <Pill on={filter === "all"} onClick={() => setFilter("all")} label={`All ${preview.rows.length}`} />
              <Pill on={filter === "add"} onClick={() => setFilter("add")} label={`${preview.added} new`} color={IOS.green} />
              <Pill on={filter === "update"} onClick={() => setFilter("update")} label={`${preview.updated} to update`} color={IOS.blue} />
              {preview.unchanged > 0 && (
                <Pill on={filter === "unchanged"} onClick={() => setFilter("unchanged")} label={`${preview.unchanged} unchanged`} />
              )}
              <Pill on={filter === "skip"} onClick={() => setFilter("skip")} label={`${preview.skipped} skipped`} color={IOS.orange} />
            </div>
          )}
        </div>
        <Button onClick={onImport} disabled={!preview || doing === 0 || importing} size="lg">
          {importing ? "Importing…" : `Import ${doing} ${noun(doing)}`}
        </Button>
      </div>

      <div className="grid gap-3 px-6 sm:grid-cols-2">
        <label className="flex items-start justify-between gap-4 rounded-xl bg-muted/50 px-4 py-3 text-sm">
          <span>
            <span className="block font-medium">Update {noun(2)} already here</span>
            <span className="block text-xs text-muted-foreground">
              {kind === "events"
                ? "Matched by title and date."
                : kind === "teams"
                  ? "Matched by name. Listed members join; nobody is taken off."
                  : kind === "partners"
                    ? "Matched by name. New contacts are added; none are taken off."
                  : "Matched by email, or by name without one."}{" "}
              Filled-in cells replace what&apos;s saved; empty ones never erase anything.
            </span>
          </span>
          <Switch label="Update what's already here" on={update} disabled={false} onChange={onUpdate} />
        </label>
        {canSync && (
          <label className="flex items-start justify-between gap-4 rounded-xl bg-muted/50 px-4 py-3 text-sm">
            <span>
              <span className="block font-medium">Keep in sync with this sheet</span>
              <span className="block text-xs text-muted-foreground">
                Sync any time to bring in new rows and changes, with the columns going where they go now.
              </span>
            </span>
            <Switch label="Keep in sync" on={keepSynced} disabled={false} onChange={onKeepSynced} />
          </label>
        )}
      </div>

      {preview && (preview.newFields.length > 0 || preview.addedOptions.length > 0 || dates.length > 0) && (
        <ul className="mx-6 space-y-1 rounded-xl border px-4 py-3 text-sm">
          {preview.newFields.map((f) => (
            <li key={f.label}>
              <span className="font-medium">New field “{f.label}”</span>{" "}
              <span className="text-muted-foreground">
                · {FIELD_TYPE_LABELS[f.type]}
                {f.options?.length ? `: ${f.options.slice(0, 6).join(", ")}${f.options.length > 6 ? "…" : ""}` : ""}
              </span>
            </li>
          ))}
          {preview.addedOptions.map((o) => (
            <li key={o.label} className="text-muted-foreground">
              New choices for {o.label}: {o.options.join(", ")}
            </li>
          ))}
          {dates.map(([header, order]) => (
            <li key={header} className="text-muted-foreground">
              Dates in “{header}” are read as {order === "mdy" ? "month/day/year" : "day/month/year"}.{" "}
              <button
                type="button"
                className="font-medium text-primary hover:underline"
                onClick={() => onDateOrder(header, order === "mdy" ? "dmy" : "mdy")}
              >
                Read as {order === "mdy" ? "day/month/year" : "month/day/year"} instead
              </button>
            </li>
          ))}
        </ul>
      )}

      {(problem || importError) && (
        <p role="alert" className="mx-6 rounded-xl bg-bad/10 px-4 py-3 text-sm text-bad-ink">
          {importError ? `Nothing was imported: ${importError}` : problem}
        </p>
      )}

      {preview && (
        <div className="overflow-x-auto border-t">
          <table className="w-full text-sm">
            <thead className="text-left text-xs text-muted-foreground">
              <tr className="border-b">
                <th className="py-2 pr-3 pl-6 font-medium">Row</th>
                <th className="px-3 py-2 font-medium">What happens</th>
                <th className="px-3 py-2 font-medium">{titleLabel}</th>
                <th className="px-3 py-2 font-medium">{detailLabel}</th>
                {kind === "participants" && columns.includes("team") && (
                  <th className="px-3 py-2 font-medium">{terms.team.one}</th>
                )}
                {shownHeaders.map((h) => (
                  <th key={h} className="px-3 py-2 font-medium whitespace-nowrap">
                    {headerLabel(h)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.slice(0, 300).map((r) => {
                const look = ACTION_LOOK[r.action];
                return (
                  <tr key={r.line} className="border-b align-top last:border-0">
                    <td className="py-2.5 pr-3 pl-6 text-muted-foreground tabular-nums">{r.line}</td>
                    <td className="min-w-48 px-3 py-2.5">
                      <span
                        className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium"
                        style={{ background: `${look.color}1f`, color: look.color === "#8e8e93" ? undefined : look.color }}
                      >
                        {look.label}
                      </span>
                      {r.problem && <div className="mt-1 text-xs text-bad-ink">{r.problem}</div>}
                      {r.notes.map((n) => (
                        <div key={n} className="mt-1 text-xs text-muted-foreground">
                          {n}
                        </div>
                      ))}
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap">{r.title || "—"}</td>
                    <td className="px-3 py-2.5 whitespace-nowrap">{r.detail || "—"}</td>
                    {kind === "participants" && columns.includes("team") && (
                      <td className="px-3 py-2.5 whitespace-nowrap">{r.team || "—"}</td>
                    )}
                    {shownHeaders.map((h) => (
                      <td key={h} className="max-w-56 truncate px-3 py-2.5">
                        {kind === "events" && h === "category" && r.values[h]
                          ? (EVENT_CATEGORY_LABELS[r.values[h] as keyof typeof EVENT_CATEGORY_LABELS] ?? r.values[h])
                          : (r.values[h] ?? "")}
                      </td>
                    ))}
                  </tr>
                );
              })}
            </tbody>
          </table>
          {rows.length > 300 && (
            <p className="px-6 py-3 text-xs text-muted-foreground">Showing the first 300 of {rows.length} rows.</p>
          )}
        </div>
      )}
    </Card>
  );
}

function Pill({ on, onClick, label, color }: { on: boolean; onClick: () => void; label: string; color?: string }) {
  return (
    <button
      role="tab"
      aria-selected={on}
      onClick={onClick}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium transition-colors",
        on ? "bg-foreground text-background" : "bg-muted hover:bg-muted/70",
      )}
    >
      {color && <span className="size-2 rounded-full" style={{ background: color }} />}
      {label}
    </button>
  );
}
