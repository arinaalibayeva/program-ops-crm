"use client";

// Between reading a list and matching its columns: how it was read, with
// switches for when that's wrong, and the table itself to fix before importing.

import { useState } from "react";
import { ChevronDown, Plus, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Switch } from "@/components/ui/ios-switch";
import type { ImportSheet, ReadChoice } from "@/lib/importing";
import { cn } from "@/lib/utils";

const PAGE = 50;

export function EditTable({
  sheet,
  read,
  rereading,
  synced,
  onRead,
  onChange,
}: {
  sheet: ImportSheet;
  read: ReadChoice;
  rereading: boolean;
  /** Kept in sync with a Google Sheet: edits here don't carry over to later syncs. */
  synced: boolean;
  /** Reads the list again another way. Edits made here are lost. */
  onRead: (read: ReadChoice) => void;
  onChange: (sheet: ImportSheet) => void;
}) {
  const hasHeader = sheet.hasHeader !== false;
  const filled = sheet.filled ?? [];
  // Open by itself when the list was read in a way worth checking.
  const [open, setOpen] = useState(!hasHeader || filled.length > 0);
  const [shown, setShown] = useState(PAGE);
  const [edited, setEdited] = useState(false);

  function change(next: Partial<ImportSheet>) {
    setEdited(true);
    onChange({ ...sheet, ...next });
  }

  const setCell = (r: number, c: number, value: string) =>
    change({ rows: sheet.rows.map((row, i) => (i === r ? row.map((v, j) => (j === c ? value : v)) : row)) });
  const setHeader = (c: number, value: string) =>
    change({ headers: sheet.headers.map((h, j) => (j === c ? value : h)) });

  function reread(choice: Partial<ReadChoice>) {
    setEdited(false);
    onRead({ ...read, ...choice });
  }

  return (
    <Card className="mb-4 gap-3 rounded-2xl px-0 py-5">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        className="flex items-center justify-between gap-3 px-6 text-left"
      >
        <span>
          <span className="block font-semibold">Check the table</span>
          <span className="block text-sm text-muted-foreground">
            {sheet.rows.length} row{sheet.rows.length === 1 ? "" : "s"}. Fix anything here before importing.
          </span>
        </span>
        <ChevronDown className={cn("size-5 shrink-0 text-muted-foreground transition-transform", open && "rotate-180")} />
      </button>

      {open && (
        <div className="space-y-3">
          <div className="space-y-2 px-6">
            {!hasHeader && (
              <p className="rounded-xl bg-primary/10 px-4 py-2.5 text-sm">
                The first row looked like data, not headings, so it&apos;s kept as a row and the columns are named
                from what&apos;s in them.
              </p>
            )}
            {filled.length > 0 && (
              <p className="rounded-xl bg-primary/10 px-4 py-2.5 text-sm">
                Rows under a group were blank in {filled.map((h) => `“${h}”`).join(", ")}, so they&apos;re filled in
                from their group&apos;s first row, like a team written once for all its members.
              </p>
            )}
            <label className="flex items-center justify-between gap-4 rounded-xl bg-muted/50 px-4 py-2.5 text-sm">
              <span className="font-medium">The first row is headings</span>
              <Switch
                label="The first row is headings"
                on={hasHeader}
                disabled={rereading}
                onChange={(on) => reread({ header: on ? "yes" : "no" })}
              />
            </label>
            <label className="flex items-center justify-between gap-4 rounded-xl bg-muted/50 px-4 py-2.5 text-sm">
              <span>
                <span className="block font-medium">Fill in blank cells under a group</span>
                <span className="block text-xs text-muted-foreground">
                  For lists with merged cells, or a team written only on its first member&apos;s row.
                </span>
              </span>
              <Switch
                label="Fill in blank cells under a group"
                on={read.fill}
                disabled={rereading}
                onChange={(on) => reread({ fill: on })}
              />
            </label>
            {edited && (
              <p className="text-xs text-muted-foreground">
                Changing a switch reads the list again, without the edits made here.
                {synced && " Edits are for this import only: syncing later reads the sheet itself."}
              </p>
            )}
          </div>

          <div className="max-h-[28rem] overflow-auto border-y">
            <table className="w-full border-collapse text-sm">
              <thead className="sticky top-0 z-10 bg-background">
                <tr>
                  <th className="w-10 border-b px-2 text-xs font-normal text-muted-foreground">#</th>
                  {sheet.headers.map((h, c) => (
                    <th key={c} className="min-w-36 border-b border-l p-0">
                      <input
                        aria-label={`Heading of column ${c + 1}`}
                        value={h}
                        onChange={(e) => setHeader(c, e.target.value)}
                        className="w-full bg-transparent px-2 py-2 font-semibold outline-none focus:bg-primary/5"
                      />
                    </th>
                  ))}
                  <th className="w-10 border-b" />
                </tr>
              </thead>
              <tbody>
                {sheet.rows.slice(0, shown).map((row, r) => (
                  <tr key={r} className="group">
                    <td className="border-b px-2 text-center text-xs text-muted-foreground">{r + 1}</td>
                    {row.map((v, c) => (
                      <td key={c} className="border-b border-l p-0">
                        <input
                          aria-label={`Row ${r + 1}, ${sheet.headers[c]}`}
                          value={v}
                          onChange={(e) => setCell(r, c, e.target.value)}
                          className="w-full bg-transparent px-2 py-1.5 outline-none focus:bg-primary/5"
                        />
                      </td>
                    ))}
                    <td className="border-b px-1 text-center">
                      <button
                        type="button"
                        aria-label={`Remove row ${r + 1}`}
                        onClick={() => change({ rows: sheet.rows.filter((_, i) => i !== r) })}
                        className="rounded-md p-1 text-muted-foreground opacity-40 hover:bg-bad/10 hover:text-bad-ink hover:opacity-100 group-hover:opacity-100"
                      >
                        <X className="size-3.5" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex flex-wrap gap-2 px-6">
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                change({ rows: [...sheet.rows, sheet.headers.map(() => "")] });
                setShown((n) => Math.max(n, sheet.rows.length + 1));
              }}
            >
              <Plus /> Add a row
            </Button>
            {shown < sheet.rows.length && (
              <Button variant="ghost" size="sm" onClick={() => setShown((n) => n + PAGE * 4)}>
                Show more rows ({sheet.rows.length - shown} more)
              </Button>
            )}
          </div>
        </div>
      )}
    </Card>
  );
}
