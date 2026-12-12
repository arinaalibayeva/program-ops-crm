"use client";

// Step 1: where the list is: a file, a pasted table or a Google Sheets link.

import { useState } from "react";
import { Upload } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { htmlTableToText } from "@/lib/importing";
import { cn } from "@/lib/utils";

export type Mode = "file" | "paste" | "sheet";

export function ModeTile({
  mode,
  current,
  onPick,
  icon: Icon,
  color,
  title,
  detail,
}: {
  mode: Mode;
  current: Mode;
  onPick: (m: Mode) => void;
  icon: typeof Upload;
  color: string;
  title: string;
  detail: string;
}) {
  const on = mode === current;
  return (
    <button
      role="tab"
      aria-selected={on}
      onClick={() => onPick(mode)}
      className={cn(
        "flex items-start gap-3 rounded-2xl border p-4 text-left transition-all",
        on ? "border-transparent bg-background shadow-md ring-2" : "hover:bg-muted/50",
      )}
      style={on ? ({ "--tw-ring-color": color } as React.CSSProperties) : undefined}
    >
      <span className="flex size-9 shrink-0 items-center justify-center rounded-xl text-white" style={{ background: color }}>
        <Icon className="size-4.5" />
      </span>
      <span>
        <span className="block text-sm font-semibold">{title}</span>
        <span className="block text-xs text-muted-foreground">{detail}</span>
      </span>
    </button>
  );
}

export function FilePicker({ disabled, onFile }: { disabled: boolean; onFile: (file: Blob, name: string) => void }) {
  const [over, setOver] = useState(false);
  return (
    <label
      onDragOver={(e) => {
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        const file = e.dataTransfer.files[0];
        if (file && !disabled) onFile(file, file.name);
      }}
      className={cn(
        "flex cursor-pointer flex-col items-center gap-2 rounded-2xl border-2 border-dashed px-6 py-10 text-center transition-colors",
        over ? "border-primary bg-primary/5" : "hover:bg-muted/40",
      )}
    >
      <Upload className="size-6 text-muted-foreground" />
      <span className="text-sm font-medium">Drop a file here, or click to choose one</span>
      <span className="text-xs text-muted-foreground">
        .csv, .xlsx, .tsv, .txt or .json · Notion: Export → Markdown &amp; CSV · Airtable: Download CSV
      </span>
      <input
        type="file"
        aria-label="Choose a file"
        accept=".csv,.tsv,.txt,.xlsx,.xlsm,.json,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        className="sr-only"
        disabled={disabled}
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) onFile(file, file.name);
          e.target.value = "";
        }}
      />
    </label>
  );
}

export function PasteBox({ disabled, onRead }: { disabled: boolean; onRead: (text: string) => void }) {
  const [text, setText] = useState("");
  return (
    <div className="space-y-3">
      <textarea
        aria-label="Pasted table"
        value={text}
        onChange={(e) => setText(e.target.value)}
        onPaste={(e) => {
          // Tables copied from web pages carry their cells as HTML.
          const fromTable = htmlTableToText(e.clipboardData.getData("text/html"));
          if (fromTable) {
            e.preventDefault();
            setText(fromTable);
          }
        }}
        rows={8}
        placeholder={"Select the table, with its header row if it has one, copy it, and paste it here.\n\nName\tEmail\tTeam\nAda Lovelace\tada@example.edu\tHarbor"}
        className="w-full rounded-2xl border bg-background px-4 py-3 font-mono text-xs outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
      />
      <Button disabled={disabled || !text.trim()} onClick={() => onRead(text)}>
        Read table
      </Button>
    </div>
  );
}

export function SheetLink({ disabled, onRead }: { disabled: boolean; onRead: (url: string) => void }) {
  const [url, setUrl] = useState("");
  return (
    <form
      className="space-y-3"
      onSubmit={(e) => {
        e.preventDefault();
        if (url.trim()) onRead(url.trim());
      }}
    >
      <div className="flex flex-wrap gap-2">
        <Input
          aria-label="Google Sheets link"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="https://docs.google.com/spreadsheets/d/…"
          className="min-w-64 flex-1"
        />
        <Button type="submit" disabled={disabled || !url.trim()}>
          Open sheet
        </Button>
      </div>
      <p className="text-xs text-muted-foreground">
        In Google Sheets, choose Share → General access → “Anyone with the link” (Viewer). Open the tab you want
        first; its link includes which tab it is.
      </p>
    </form>
  );
}
