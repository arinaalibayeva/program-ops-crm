"use client";

// Bringing in the list a program already keeps, laid out however it is: a
// file (CSV, Excel, JSON exports from Notion or Airtable), a table pasted from
// anywhere, or a Google Sheet that can be kept in sync. Every column goes
// somewhere, guessed by the server and changeable here, and the preview shows
// exactly what will happen before anything is saved.

import { useEffect, useMemo, useRef, useState } from "react";
import { ClipboardPaste, Download, FileSpreadsheet, Link2, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { PageHeader } from "@/components/page-header";
import { api } from "@/lib/api";
import { activeFields } from "@/lib/fields";
import {
  AUTO_READ,
  SAMPLE_LIST,
  type DateOrder,
  type ImportKind,
  type ImportResult,
  type ImportSheet,
  type ReadChoice,
} from "@/lib/importing";
import { IOS } from "@/lib/ios-colors";
import { useCohort } from "@/lib/store";
import { cn } from "@/lib/utils";
import { lower, useWorkspace } from "@/lib/workspace";
import { ResultBanner, SyncedSheets } from "@/components/import/after-import";
import { FilePicker, ModeTile, PasteBox, SheetLink, type Mode } from "@/components/import/choose-list";
import { EditTable } from "@/components/import/edit-table";
import { ColumnMatcher, KindPicker } from "@/components/import/match-columns";
import { Review } from "@/components/import/review";
import { downloadTemplate } from "@/lib/import-fields";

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
  // How the list was read, and how to read it again another way.
  const [readChoice, setReadChoice] = useState<ReadChoice>(AUTO_READ);
  const [readCount, setReadCount] = useState(0);
  const again = useRef<((read: ReadChoice) => Promise<{ sheets: ImportSheet[] }>) | undefined>(undefined);

  const sheet = sheets?.[sheetIndex];

  /** Shows a sheet as a kind of list, with its columns where they most likely go for it. */
  function showSheet(t: ImportSheet, k?: ImportKind) {
    const chosen = k && t.guesses[k] ? k : wanted.current && t.guesses[wanted.current] ? wanted.current : t.kind;
    setKind(chosen);
    setColumns(t.guesses[chosen] ?? []);
    setDateOrders({});
  }

  function show(read: ImportSheet[], name: string, url?: string, index = 0, fresh = true) {
    const i = Math.min(index, read.length - 1);
    setSheets(read);
    setSheetIndex(i);
    showSheet(read[i]);
    // A new list starts the table afresh; reading the same one again keeps it open.
    if (fresh) setReadCount((n) => n + 1);
    setSourceName(name);
    setSheetUrl(url);
    setResult(undefined);
    setImportError(undefined);
  }

  async function readWith(
    request: (read: ReadChoice) => Promise<{ sheets: ImportSheet[] }>,
    name: string,
    url?: string,
    read: ReadChoice = AUTO_READ,
    index = 0,
  ) {
    const fresh = request !== again.current;
    setReading(true);
    setReadError(undefined);
    try {
      show((await request(read)).sheets, name, url, index, fresh);
      again.current = request;
      setReadChoice(read);
    } catch (e) {
      setReadError((e as Error).message);
    } finally {
      setReading(false);
    }
  }

  const readFile = (file: Blob, name: string) =>
    readWith(
      (read) =>
        api(`/import/read?name=${encodeURIComponent(name)}&header=${read.header}&fill=${read.fill}`, { body: file }),
      name,
    );

  /** Reads the same list again another way, staying on the same sheet. */
  function reread(read: ReadChoice) {
    if (again.current) readWith(again.current, sourceName, sheetUrl, read, sheetIndex);
  }

  /** The table as fixed by hand before importing. */
  function editSheet(next: ImportSheet) {
    setSheets((all) => all?.map((t, i) => (i === sheetIndex ? next : t)));
  }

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
        ...(sheetUrl && keepSynced ? { syncUrl: sheetUrl, syncName: sourceName, read: readChoice } : {}),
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
    <div className="mx-auto max-w-5xl">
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
              onRead={(url) => readWith((read) => api("/import/sheet", { body: { url, read } }), "Google Sheet", url)}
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

          <EditTable
            key={`${readCount}-${sheetIndex}`}
            sheet={sheet}
            read={readChoice}
            rereading={reading}
            synced={Boolean(sheetUrl && keepSynced)}
            onRead={reread}
            onChange={editSheet}
          />
          {readError && (
            <p role="alert" className="mb-4 rounded-xl bg-bad/10 px-4 py-3 text-sm text-bad-ink">
              {readError}
            </p>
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
