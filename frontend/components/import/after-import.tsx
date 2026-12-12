"use client";

// After importing: what happened, and the sheets kept in sync.

import Link from "next/link";
import { useEffect, useState } from "react";
import { CheckCircle2, FileSpreadsheet, RefreshCw, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { api } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { type ImportKind, type ImportResult, type ImportSource } from "@/lib/importing";
import { IOS } from "@/lib/ios-colors";
import { useCohort } from "@/lib/store";
import { cn } from "@/lib/utils";
import { lower, useWorkspace } from "@/lib/workspace";

export function ResultBanner({ result, kind, onClose }: { result: ImportResult; kind: ImportKind; onClose: () => void }) {
  const { terms } = useWorkspace();
  const where =
    kind === "events"
      ? { href: "/admin/events", label: "See the calendar" }
      : kind === "teams"
        ? { href: "/admin/teams", label: `See your ${lower(terms.team.many)}` }
        : kind === "partners"
          ? { href: "/admin/partners", label: `See your ${lower(terms.partner.many)}` }
        : { href: "/admin/participants", label: `See your ${lower(terms.participant.many)}` };
  return (
    <div className="mb-5 flex items-start gap-3 rounded-2xl bg-good/15 px-5 py-4 text-sm" role="status">
      <CheckCircle2 className="mt-0.5 size-5 shrink-0 text-good-ink" />
      <div className="flex-1 space-y-1">
        <div className="font-medium">
          {result.added} added, {result.updated} updated
          {result.skipped ? `, ${result.skipped} skipped` : ""}.{" "}
          <Link href={where.href} className="underline">
            {where.label}
          </Link>
        </div>
        {result.source && <div className="text-muted-foreground">“{result.source.name}” is kept in sync: use Sync now below whenever it changes.</div>}
        {result.newColumns.length > 0 && (
          <div className="text-muted-foreground">
            New columns in the sheet weren&apos;t imported: {result.newColumns.join(", ")}. Import the sheet again to choose where they go.
          </div>
        )}
      </div>
      <button aria-label="Close" onClick={onClose} className="text-muted-foreground hover:text-foreground">
        <X className="size-4" />
      </button>
    </div>
  );
}

export function SyncedSheets({ version, onSynced }: { version: number; onSynced: (r: ImportResult) => void }) {
  const { syncSource, data } = useCohort();
  const { terms } = useWorkspace();
  const [sources, setSources] = useState<ImportSource[]>([]);
  const [busy, setBusy] = useState<string>();
  const [error, setError] = useState<string>();
  const program = data.program.id;

  useEffect(() => {
    api<ImportSource[]>("/import/sources")
      .then(setSources)
      .catch(() => {});
  }, [version, program]);

  if (!sources.length) return null;

  async function sync(id: string) {
    setBusy(id);
    setError(undefined);
    try {
      const result = await syncSource(id);
      onSynced(result);
      if (result.source) setSources((all) => all.map((s) => (s.id === id ? result.source! : s)));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(undefined);
    }
  }

  async function stop(id: string) {
    await api(`/import/sources/${id}`, { method: "DELETE" });
    setSources((all) => all.filter((s) => s.id !== id));
  }

  return (
    <Card className="mb-5 gap-3 rounded-2xl px-6 py-5">
      <h2 className="font-semibold">Synced sheets</h2>
      <ul className="divide-y rounded-xl border">
        {sources.map((s) => (
          <li key={s.id} className="flex flex-wrap items-center gap-3 px-4 py-3 text-sm">
            <span className="flex size-8 items-center justify-center rounded-lg text-white" style={{ background: IOS.green }}>
              <FileSpreadsheet className="size-4" />
            </span>
            <div className="min-w-0 flex-1">
              <a href={s.url} target="_blank" rel="noreferrer" className="font-medium hover:underline">
                {s.name}
              </a>
              <div className="text-xs text-muted-foreground">
                {s.kind === "events"
                  ? "Events"
                  : s.kind === "teams"
                    ? terms.team.many
                    : s.kind === "partners"
                      ? terms.partner.many
                      : terms.participant.many}{" "}
                ·{" "}
                {s.lastSyncedAt ? `Synced ${formatDateTime(s.lastSyncedAt)}` : "Not synced yet"}
                {s.lastResult ? ` · ${s.lastResult}` : ""}
              </div>
            </div>
            <Button size="sm" onClick={() => sync(s.id)} disabled={busy === s.id}>
              <RefreshCw className={cn(busy === s.id && "animate-spin")} /> {busy === s.id ? "Syncing…" : "Sync now"}
            </Button>
            <Button size="sm" variant="ghost" onClick={() => stop(s.id)}>
              Stop syncing
            </Button>
          </li>
        ))}
      </ul>
      {error && (
        <p role="alert" className="text-sm text-bad-ink">
          {error}
        </p>
      )}
    </Card>
  );
}
