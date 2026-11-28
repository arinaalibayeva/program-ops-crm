"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { CheckCircle2, Download, FileSpreadsheet, XCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { NativeSelect } from "@/components/native-select";
import { PageHeader } from "@/components/page-header";
import { parseCsv } from "@/lib/csv";
import { activeFields, formatFieldValue } from "@/lib/fields";
import { csvCell, exampleValue, guessColumn, readFieldValue } from "@/lib/import-fields";
import { useCohort } from "@/lib/store";
import type { FieldDefinition, FieldValue } from "@/lib/types";

type Field = "name" | "email" | "team";

const FIELDS: {
  key: Field;
  label: string;
  required: boolean;
  guesses: string[];
}[] = [
  {
    key: "name",
    label: "Name",
    required: true,
    guesses: ["name", "full name", "student", "participant"],
  },
  {
    key: "email",
    label: "Email",
    required: true,
    guesses: ["email", "e-mail", "email address"],
  },
  {
    key: "team",
    label: "Team",
    required: false,
    guesses: ["team", "group", "team name"],
  },
];

const SAMPLE_CSV = `Full Name,Email Address,Team,Year
Leila Haddad,leila.haddad@example.edu,Harbor,M28
Tomás Rivera,tomas.rivera@example.edu,Kestrel,M27
Ines Fischer,,Kestrel,M28
Bruno Mensah,bruno.mensah@example.edu,Lantern,M27
Noah Bergström,noah.bergstrom@example.edu,Kestrel,M28
Noah Bergström,noah.bergstrom@example.edu,Kestrel,M28`;

/** A spreadsheet with the columns this page reads, your own fields included, and an example row to replace. */
function downloadTemplate(fields: FieldDefinition[]) {
  const header = ["Name", "Email", "Team", ...fields.map((f) => f.label)];
  const example = ["Ada Example", "ada@example.edu", "Otters", ...fields.map(exampleValue)];
  const text = [header, example].map((row) => row.map(csvCell).join(",")).join("\n") + "\n";
  const url = URL.createObjectURL(new Blob([text], { type: "text/csv" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = "participants-template.csv";
  a.click();
  URL.revokeObjectURL(url);
}

interface RowCheck {
  values: Record<Field, string>;
  /** Participant field values read from the row, by field id. */
  fields: Record<string, FieldValue>;
  error?: string;
  warnings: string[];
}

export default function ImportPage() {
  const { data, addParticipants } = useCohort();
  const [fileName, setFileName] = useState<string>();
  const [csv, setCsv] = useState<{ headers: string[]; rows: string[][] }>();
  const [mapping, setMapping] = useState<Record<Field, number>>({
    name: -1,
    email: -1,
    team: -1,
  });
  // Which column fills each participant field, by field id; -1 is none.
  const fields = useMemo(() => activeFields(data), [data]);
  const [fieldMapping, setFieldMapping] = useState<Record<string, number>>({});
  const [result, setResult] = useState<number>();
  const [importError, setImportError] = useState<string>();

  function load(text: string, name: string) {
    const parsed = parseCsv(text);
    setCsv(parsed);
    setFileName(name);
    setResult(undefined);
    // Guess the mapping from header names so most files need no changes.
    const lower = parsed.headers.map((h) => h.toLowerCase());
    const guess = {} as Record<Field, number>;
    for (const f of FIELDS)
      guess[f.key] = lower.findIndex((h) => f.guesses.includes(h));
    setMapping(guess);
    setFieldMapping(Object.fromEntries(fields.map((f) => [f.id, guessColumn(parsed.headers, f)])));
  }

  async function onFile(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) load(await file.text(), file.name);
  }

  const checked: RowCheck[] = useMemo(() => {
    if (!csv) return [];
    const existingEmails = new Set(
      data.enrollments.map((e) =>
        data.people.find((p) => p.id === e.personId)?.email.toLowerCase(),
      ),
    );
    const seen = new Set<string>();
    const teamNames = new Set(data.teams.map((t) => t.name.toLowerCase()));
    return csv.rows.map((row) => {
      const values = {
        name: (row[mapping.name] ?? "").trim(),
        email: (row[mapping.email] ?? "").trim(),
        team: (row[mapping.team] ?? "").trim(),
      };
      const read: Record<string, FieldValue> = {};
      const warnings: string[] = [];
      const missing: string[] = [];
      for (const field of fields) {
        const column = fieldMapping[field.id] ?? -1;
        const { value, problem } = column >= 0 ? readFieldValue(field, row[column] ?? "") : {};
        if (value !== undefined) read[field.id] = value;
        if (problem) warnings.push(`${problem}; left empty`);
        if (field.required && field.type !== "checkbox" && value === undefined) missing.push(field.label);
      }
      const email = values.email.toLowerCase();
      let error: string | undefined;
      if (!values.name) error = "Missing name";
      else if (!email) error = "Missing email";
      else if (!/^\S+@\S+\.\S+$/.test(email)) error = "Invalid email";
      else if (seen.has(email)) error = "Duplicate row in file";
      else if (existingEmails.has(email)) error = "Already in this cohort";
      else if (missing.length) error = `Missing ${missing.join(", ")}`;
      seen.add(email);
      if (values.team && !teamNames.has(values.team.toLowerCase())) {
        warnings.push(`New team "${values.team}" will be created`);
      }
      return { values, fields: read, error, warnings };
    });
  }, [csv, mapping, fieldMapping, fields, data]);
  const shownFields = fields.filter((f) => (fieldMapping[f.id] ?? -1) >= 0);

  const valid = checked.filter((r) => !r.error);
  const mappingComplete = FIELDS.every(
    (f) => !f.required || mapping[f.key] >= 0,
  );

  async function runImport() {
    setImportError(undefined);
    try {
      setResult(await addParticipants(valid.map((r) => ({ ...r.values, fields: r.fields }))));
      setCsv(undefined);
    } catch (e) {
      setImportError((e as Error).message);
    }
  }

  return (
    <>
      <PageHeader title="Import participants" />

      {importError && (
        <p className="mb-6 rounded-lg border border-destructive/30 px-4 py-3 text-sm text-destructive">
          Nothing was imported: {importError}
        </p>
      )}

      {result !== undefined && (
        <div className="mb-6 flex items-center gap-2 rounded-lg border bg-muted px-4 py-3 text-sm">
          <CheckCircle2 className="size-4" />
          Imported {result} participant{result === 1 ? "" : "s"}.{" "}
          <Link href="/admin/participants" className="font-medium underline">
            View participants
          </Link>
        </div>
      )}

      <Card className="mb-6">
        <CardHeader>
          <CardTitle>1. Choose a file</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-wrap items-center gap-3">
          <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-dashed px-4 py-3 text-sm hover:bg-muted/50">
            <FileSpreadsheet className="size-4" />
            {fileName ?? "Upload .csv"}
            <input
              type="file"
              accept=".csv,text/csv"
              onChange={onFile}
              className="hidden"
            />
          </label>
          <Button variant="outline" onClick={() => downloadTemplate(fields)}>
            <Download /> Download template
          </Button>
          <Button
            variant="ghost"
            onClick={() => load(SAMPLE_CSV, "sample.csv")}
          >
            Use a sample file
          </Button>
          <span className="text-xs text-muted-foreground">
            The template has a column for Name, Email, Team and each of your participant fields. Only
            Name and Email are needed. Excel files: use File → Save as → CSV for now.
          </span>
        </CardContent>
      </Card>

      {csv && (
        <>
          <Card className="mb-6">
            <CardHeader>
              <CardTitle>2. Match your columns</CardTitle>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-3">
              {FIELDS.map((f) => (
                <label key={f.key} className="space-y-1.5 text-sm">
                  <span className="font-medium">{f.label}</span>
                  <NativeSelect
                    value={mapping[f.key]}
                    onChange={(e) =>
                      setMapping({
                        ...mapping,
                        [f.key]: Number(e.target.value),
                      })
                    }
                    className="w-full"
                  >
                    <option value={-1}>— Not in file —</option>
                    {csv.headers.map((h, i) => (
                      <option key={i} value={i}>
                        {h}
                      </option>
                    ))}
                  </NativeSelect>
                </label>
              ))}
              {fields.length > 0 && (
                <div className="space-y-3 border-t pt-4 sm:col-span-3">
                  <div className="text-sm font-medium">Your participant fields</div>
                  <div className="grid gap-4 sm:grid-cols-3">
                    {fields.map((f) => (
                      <label key={f.id} className="space-y-1.5 text-sm">
                        <span>
                          {f.label}
                          {f.required && <span className="text-muted-foreground"> (required)</span>}
                        </span>
                        <NativeSelect
                          value={fieldMapping[f.id] ?? -1}
                          onChange={(e) => setFieldMapping({ ...fieldMapping, [f.id]: Number(e.target.value) })}
                          className="w-full"
                        >
                          <option value={-1}>— Not in file —</option>
                          {csv.headers.map((h, i) => (
                            <option key={i} value={i}>
                              {h}
                            </option>
                          ))}
                        </NativeSelect>
                      </label>
                    ))}
                  </div>
                </div>
              )}
              <p className="text-xs text-muted-foreground sm:col-span-3">
                Columns not used (
                {csv.headers
                  .filter((_, i) => !Object.values(mapping).includes(i) && !Object.values(fieldMapping).includes(i))
                  .join(", ") || "none"}
                ) are left out. To keep one, first{" "}
                <Link href="/admin/participants/fields" className="underline">
                  add it as a participant field
                </Link>
                .
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle>
                3. Review{" "}
                <span className="font-normal text-muted-foreground">
                  {valid.length} ready · {checked.length - valid.length} with
                  problems
                </span>
              </CardTitle>
              <Button
                onClick={runImport}
                disabled={!mappingComplete || valid.length === 0}
              >
                Import {valid.length} participant{valid.length === 1 ? "" : "s"}
              </Button>
            </CardHeader>
            <CardContent className="px-0">
              {!mappingComplete ? (
                <p className="px-4 py-6 text-sm text-muted-foreground">
                  Choose the Name and Email columns to see a preview.
                </p>
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead className="pl-4">Row</TableHead>
                      <TableHead>Name</TableHead>
                      <TableHead>Email</TableHead>
                      <TableHead>Team</TableHead>
                      {shownFields.map((f) => (
                        <TableHead key={f.id}>{f.label}</TableHead>
                      ))}
                      <TableHead className="pr-4">Check</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {checked.map((row, i) => (
                      <TableRow
                        key={i}
                        className={
                          row.error
                            ? "bg-red-50/60 dark:bg-red-500/10"
                            : undefined
                        }
                      >
                        <TableCell className="pl-4 text-muted-foreground tabular-nums">
                          {i + 2}
                        </TableCell>
                        <TableCell>{row.values.name || "—"}</TableCell>
                        <TableCell>{row.values.email || "—"}</TableCell>
                        <TableCell>{row.values.team || "—"}</TableCell>
                        {shownFields.map((f) => (
                          <TableCell key={f.id}>{formatFieldValue(f, row.fields[f.id])}</TableCell>
                        ))}
                        <TableCell className="pr-4 text-xs">
                          {row.error ? (
                            <span className="flex items-center gap-1 text-red-700 dark:text-red-400">
                              <XCircle className="size-3.5" /> {row.error}
                            </span>
                          ) : (
                            <span className="flex items-start gap-1 text-primary">
                              <CheckCircle2 className="mt-px size-3.5 shrink-0" />
                              <span>
                                {row.warnings.length === 0
                                  ? "Ready"
                                  : row.warnings.map((w) => <span key={w} className="block">{w}</span>)}
                              </span>
                            </span>
                          )}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>
        </>
      )}
    </>
  );
}
