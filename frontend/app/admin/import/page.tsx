"use client";

// Bringing in the list a program already keeps, laid out however it is: a
// file (CSV, Excel, JSON exports from Notion or Airtable), a table pasted from
// anywhere, or a Google Sheet that can be kept in sync. Every column goes
// somewhere, guessed by the server and changeable here, and the preview shows
// exactly what will happen before anything is saved.

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  CalendarDays,
  CheckCircle2,
  ClipboardPaste,
  Download,
  FileSpreadsheet,
  Link2,
  RefreshCw,
  Shapes,
  Sparkles,
  Upload,
  UsersRound,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/ios-switch";
import { NativeSelect } from "@/components/native-select";
import { PageHeader } from "@/components/page-header";
import { api } from "@/lib/api";
import { activeFields } from "@/lib/fields";
import { EVENT_CATEGORY_LABELS } from "@/lib/events";
import { formatDateTime } from "@/lib/format";
import { csvCell, exampleValue } from "@/lib/import-fields";
import {
  EVENT_TARGETS,
  FIELD_TYPE_LABELS,
  SAMPLE_LIST,
  TEAM_TARGETS,
  htmlTableToText,
  type DateOrder,
  type ImportAction,
  type ImportKind,
  type ImportPreview,
  type ImportResult,
  type ImportSheet,
  type ImportSource,
} from "@/lib/importing";
import { IOS } from "@/lib/ios-colors";
import { useCohort } from "@/lib/store";
import type { FieldDefinition } from "@/lib/types";
import { cn } from "@/lib/utils";
import { lower, useWorkspace } from "@/lib/workspace";

type Mode = "file" | "paste" | "sheet";

/** A spreadsheet with a column for each thing the app keeps, for starting a list from scratch. */
function downloadTemplate(fields: FieldDefinition[], team?: string) {
  const header = ["Name", "Email", ...(team ? [team] : []), ...fields.map((f) => f.label)];
  const example = ["Ada Example", "ada@example.edu", ...(team ? ["Otters"] : []), ...fields.map(exampleValue)];
  const text = [header, example].map((row) => row.map(csvCell).join(",")).join("\n") + "\n";
  const url = URL.createObjectURL(new Blob([text], { type: "text/csv" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = "participants-template.csv";
  a.click();
  URL.revokeObjectURL(url);
}

const ACTION_LOOK: Record<ImportAction, { label: string; color: string }> = {
  add: { label: "New", color: IOS.green },
  update: { label: "Update", color: IOS.blue },
  unchanged: { label: "No change", color: "#8e8e93" },
  skip: { label: "Skipped", color: IOS.orange },
};

export default function ImportPage() {
  const { data, importList } = useCohort();
  const { terms, features } = useWorkspace();
  const fields = useMemo(() => activeFields(data), [data]);

  const [mode, setMode] = useState<Mode>("file");
  const [sheets, setSheets] = useState<ImportSheet[]>();
  const [sheetIndex, setSheetIndex] = useState(0);
  const [kind, setKind] = useState<ImportKind>("participants");
  const [columns, setColumns] = useState<string[]>([]);
  const [dateOrders, setDateOrders] = useState<Record<string, DateOrder>>({});
  // Opened from the Teams or Calendar page: that kind of list, when it fits.
  const wanted = useRef<ImportKind | undefined>(undefined);
  useEffect(() => {
    const k = new URLSearchParams(window.location.search).get("kind");
    if (k === "participants" || k === "teams" || k === "events") wanted.current = k;
  }, []);
  const [sourceName, setSourceName] = useState("");
  const [sheetUrl, setSheetUrl] = useState<string>();
  const [update, setUpdate] = useState(true);
  const [keepSynced, setKeepSynced] = useState(true);
  const [reading, setReading] = useState(false);
  const [readError, setReadError] = useState<string>();
  const [result, setResult] = useState<ImportResult>();
  const [importing, setImporting] = useState(false);
  const [importError, setImportError] = useState<string>();
  const [sourcesVersion, setSourcesVersion] = useState(0);

  const sheet = sheets?.[sheetIndex];

  /** Shows a sheet as a kind of list, with its columns where they most likely go for it. */
  function showSheet(t: ImportSheet, k?: ImportKind) {
    const chosen = k && t.guesses[k] ? k : wanted.current && t.guesses[wanted.current] ? wanted.current : t.kind;
    setKind(chosen);
    setColumns(t.guesses[chosen] ?? []);
    setDateOrders({});
  }

  function show(read: ImportSheet[], name: string, url?: string) {
    setSheets(read);
    setSheetIndex(0);
    showSheet(read[0]);
    setSourceName(name);
    setSheetUrl(url);
    setResult(undefined);
    setImportError(undefined);
  }

  async function readWith(request: () => Promise<{ sheets: ImportSheet[] }>, name: string, url?: string) {
    setReading(true);
    setReadError(undefined);
    try {
      show((await request()).sheets, name, url);
    } catch (e) {
      setReadError((e as Error).message);
    } finally {
      setReading(false);
    }
  }

  const readFile = (file: Blob, name: string) =>
    readWith(() => api(`/import/read?name=${encodeURIComponent(name)}`, { body: file }), name);

  function chooseSheet(i: number) {
    if (!sheets) return;
    setSheetIndex(i);
    showSheet(sheets[i]);
  }

  async function runImport() {
    if (!sheet) return;
    setImporting(true);
    setImportError(undefined);
    try {
      const done = await importList({
        kind,
        dateOrders,
        headers: sheet.headers,
        rows: sheet.rows,
        columns,
        update,
        ...(sheetUrl && keepSynced ? { syncUrl: sheetUrl, syncName: sourceName } : {}),
      });
      setResult(done);
      setSheets(undefined);
      setSourcesVersion((v) => v + 1);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) {
      setImportError((e as Error).message);
    } finally {
      setImporting(false);
    }
  }

  return (
    <div className="max-w-5xl">
      <PageHeader
        title="Bring in your lists"
        description={`${terms.participant.many}${features.teams ? `, ${lower(terms.team.many)}` : ""} or events, from a spreadsheet, Notion, Airtable or Google Sheets, laid out however they already are. Anything already here is updated, not added twice.`}
      />

      {result && (
        <ResultBanner result={result} kind={result.source?.kind ?? kind} onClose={() => setResult(undefined)} />
      )}

      <SyncedSheets version={sourcesVersion} onSynced={setResult} />

      {!sheets && (
        <Card className="gap-5 rounded-2xl px-6 py-6">
          <div className="grid gap-2 sm:grid-cols-3" role="tablist" aria-label="Where your list is">
            <ModeTile mode="file" current={mode} onPick={setMode} icon={FileSpreadsheet} color={IOS.green} title="Upload a file" detail="CSV, Excel or JSON, including Notion and Airtable exports" />
            <ModeTile mode="paste" current={mode} onPick={setMode} icon={ClipboardPaste} color={IOS.purple} title="Paste a table" detail="Copied from Google Sheets, Excel, Notion, Airtable or a doc" />
            <ModeTile mode="sheet" current={mode} onPick={setMode} icon={Link2} color={IOS.blue} title="Google Sheets link" detail="Import it, then keep it in sync" />
          </div>

          {mode === "file" && <FilePicker disabled={reading} onFile={readFile} />}
          {mode === "paste" && <PasteBox disabled={reading} onRead={(text) => readFile(new Blob([text]), "pasted.tsv")} />}
          {mode === "sheet" && (
            <SheetLink
              disabled={reading}
              onRead={(url) => readWith(() => api("/import/sheet", { body: { url } }), "Google Sheet", url)}
            />
          )}

          {reading && <p className="text-sm text-muted-foreground">Reading your list…</p>}
          {readError && (
            <p role="alert" className="rounded-xl bg-bad/10 px-4 py-3 text-sm text-bad-ink">
              {readError}
            </p>
          )}

          <div className="flex flex-wrap items-center gap-2 border-t pt-4 text-sm">
            <Button variant="ghost" size="sm" onClick={() => readFile(new Blob([SAMPLE_LIST]), "sample.csv")}>
              <Sparkles /> Try a sample list
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => downloadTemplate(fields, features.teams ? terms.team.one : undefined)}
            >
              <Download /> Download a blank template
            </Button>
          </div>
        </Card>
      )}

      {sheets && sheet && (
        <>
          <div className="mb-4 flex flex-wrap items-center gap-2 text-sm">
            <span className="font-medium">{sourceName}</span>
            <span className="text-muted-foreground">
              · {sheet.rows.length} row{sheet.rows.length === 1 ? "" : "s"}, {sheet.headers.length} columns
            </span>
            <Button variant="ghost" size="sm" className="ml-auto" onClick={() => setSheets(undefined)}>
              Choose another list
            </Button>
          </div>

          {sheets.length > 1 && (
            <div className="mb-4 flex flex-wrap gap-1.5" role="tablist" aria-label="Sheets">
              {sheets.map((t, i) => (
                <button
                  key={t.name + i}
                  role="tab"
                  aria-selected={i === sheetIndex}
                  onClick={() => chooseSheet(i)}
                  className={cn(
                    "rounded-full px-3.5 py-1.5 text-sm font-medium transition-colors",
                    i === sheetIndex ? "bg-primary text-primary-foreground" : "bg-muted hover:bg-muted/70",
                  )}
                >
                  {t.name} <span className="opacity-70">({t.rows.length})</span>
                </button>
              ))}
            </div>
          )}

          <KindPicker sheet={sheet} kind={kind} onPick={(k) => showSheet(sheet, k)} />

          <ColumnMatcher sheet={sheet} kind={kind} columns={columns} fields={fields} onChange={setColumns} />

          <Review
            sheet={sheet}
            kind={kind}
            columns={columns}
            dateOrders={dateOrders}
            onDateOrder={(header, order) => setDateOrders((d) => ({ ...d, [header]: order }))}
            update={update}
            onUpdate={setUpdate}
            canSync={Boolean(sheetUrl)}
            keepSynced={keepSynced}
            onKeepSynced={setKeepSynced}
            importing={importing}
            importError={importError}
            onImport={runImport}
          />
        </>
      )}
    </div>
  );
}

// ---- Step 1: where the list is ----

function ModeTile({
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

function FilePicker({ disabled, onFile }: { disabled: boolean; onFile: (file: Blob, name: string) => void }) {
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

function PasteBox({ disabled, onRead }: { disabled: boolean; onRead: (text: string) => void }) {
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
        placeholder={"Select the table, including its header row, copy it, and paste it here.\n\nName\tEmail\tTeam\nAda Lovelace\tada@example.edu\tHarbor"}
        className="w-full rounded-2xl border bg-background px-4 py-3 font-mono text-xs outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
      />
      <Button disabled={disabled || !text.trim()} onClick={() => onRead(text)}>
        Read table
      </Button>
    </div>
  );
}

function SheetLink({ disabled, onRead }: { disabled: boolean; onRead: (url: string) => void }) {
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

// ---- Step 2: what the list is, and where each column goes ----

function KindPicker({ sheet, kind, onPick }: { sheet: ImportSheet; kind: ImportKind; onPick: (k: ImportKind) => void }) {
  const { terms } = useWorkspace();
  const kinds: { kind: ImportKind; label: string; icon: typeof Upload; color: string }[] = [
    { kind: "participants", label: terms.participant.many, icon: UsersRound, color: IOS.orange },
    { kind: "teams", label: terms.team.many, icon: Shapes, color: IOS.indigo },
    { kind: "events", label: "Events", icon: CalendarDays, color: IOS.red },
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

// ---- Where each column goes ----

function ColumnMatcher({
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
                (kind === "teams" ? teamTargets : EVENT_TARGETS).map((t) => (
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

// ---- Step 3: what will happen ----

function Review({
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
      : lower(kind === "teams" ? (n === 1 ? terms.team.one : terms.team.many) : n === 1 ? terms.participant.one : terms.participant.many);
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
        : [];
  const headerLabel = (h: string) =>
    kind === "events" ? ({ location: "Location", host: "Host", category: "Type" } as Record<string, string>)[h] : h;
  const [titleLabel, detailLabel] =
    kind === "events" ? ["Event", "When"] : kind === "teams" ? [terms.team.one, "Members"] : ["Name", "Email"];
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

// ---- After importing, and sheets kept in sync ----

function ResultBanner({ result, kind, onClose }: { result: ImportResult; kind: ImportKind; onClose: () => void }) {
  const { terms } = useWorkspace();
  const where =
    kind === "events"
      ? { href: "/admin/events", label: "See the calendar" }
      : kind === "teams"
        ? { href: "/admin/teams", label: `See your ${lower(terms.team.many)}` }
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

function SyncedSheets({ version, onSynced }: { version: number; onSynced: (r: ImportResult) => void }) {
  const { syncSource, data } = useCohort();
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
                {s.kind === "events" ? "Events" : s.kind === "teams" ? "Teams" : "People"} ·{" "}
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
