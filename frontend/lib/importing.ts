// Bringing in the lists people already keep (backend/app/services/importing.py
// and spreadsheets.py). The server reads the file, guesses where each column
// goes and previews the result, so the page only shows and adjusts that.

import type { CohortData, FieldDefinition } from "./types";

export type ImportKind = "participants" | "teams" | "events";

export interface ImportSheet {
  name: string;
  headers: string[];
  rows: string[][];
  /** Per kind, per column: where it most likely goes (see TARGETS). */
  guesses: Partial<Record<ImportKind, string[]>>;
  /** The kind of list this most likely is. */
  kind: ImportKind;
}

export interface ImportRequest {
  kind: ImportKind;
  headers: string[];
  rows: string[][];
  columns: string[];
  update: boolean;
  syncUrl?: string;
  syncName?: string;
  /** Date columns to read as month/day or day/month instead of the guess. */
  dateOrders?: Record<string, DateOrder>;
}

export type DateOrder = "mdy" | "dmy";

export type ImportAction = "add" | "update" | "unchanged" | "skip";

export interface ImportPreviewRow {
  line: number;
  /** A person's name, a team's name or an event's title. */
  title: string;
  /** Their email, a team's member count, or an event's date and time. */
  detail?: string;
  team?: string;
  values: Record<string, string>;
  action: ImportAction;
  problem?: string;
  notes: string[];
}

export interface ImportPreview {
  rows: ImportPreviewRow[];
  added: number;
  updated: number;
  unchanged: number;
  skipped: number;
  newFields: { label: string; type: FieldDefinition["type"]; options?: string[] }[];
  addedOptions: { label: string; options: string[] }[];
  dateOrders: Record<string, DateOrder>;
}

export interface ImportSource {
  id: string;
  kind: ImportKind;
  name: string;
  url: string;
  lastSyncedAt?: string;
  lastResult?: string;
}

export interface ImportResult {
  added: number;
  updated: number;
  unchanged: number;
  skipped: number;
  newColumns: string[];
  source?: ImportSource;
  data: CohortData;
}

export const FIELD_TYPE_LABELS: Record<FieldDefinition["type"], string> = {
  text: "Text",
  long_text: "Long text",
  number: "Number",
  date: "Date",
  select: "Choice",
  multi_select: "Several choices",
  checkbox: "Yes / no",
  url: "Link",
};

/** Where a column can go for teams and events (people also have fields). */
export const TEAM_TARGETS = [
  { value: "team_name", label: "Team name" },
  { value: "member", label: "Members (names or emails)" },
  { value: "owner", label: "Staff member" },
  { value: "project", label: "Project" },
  { value: "partner", label: "Partner" },
];

export const EVENT_TARGETS = [
  { value: "title", label: "Title" },
  { value: "date", label: "Date" },
  { value: "end_date", label: "End date" },
  { value: "time", label: "Time (like 2–4pm)" },
  { value: "start_time", label: "Start time" },
  { value: "end_time", label: "End time" },
  { value: "location", label: "Location" },
  { value: "host", label: "Host or speaker" },
  { value: "category", label: "Type" },
  { value: "required", label: "Required (yes/no)" },
  { value: "link", label: "Link" },
  { value: "description", label: "Description" },
];

/**
 * A table copied from a web page (Google Docs, Notion, Airtable) as rows of
 * tab-separated text, which the server reads like any pasted table.
 */
export function htmlTableToText(html: string): string | undefined {
  const table = new DOMParser().parseFromString(html, "text/html").querySelector("table");
  if (!table) return undefined;
  const clean = (s: string) => s.replace(/[\t\r\n]+/g, " ").trim();
  return Array.from(table.querySelectorAll("tr"))
    .map((tr) => Array.from(tr.querySelectorAll("th,td")).map((cell) => clean(cell.textContent ?? "")).join("\t"))
    .filter((line) => line.replace(/\t/g, "").trim())
    .join("\n");
}

/** A list laid out the way people's own lists are, to try the import with. */
export const SAMPLE_LIST = `First Name,Last Name,Email Address,Group,Start Date,Major,Paid deposit,Notes
Leila,Haddad,leila.haddad@example.edu,Harbor,Sep 7 2026,Economics,yes,Prefers evening sessions
Tomás,Rivera,tomas.rivera@example.edu,Kestrel,Sep 7 2026,Computer Science,no,
Ines,Fischer,,Kestrel,Sep 8 2026,Economics,yes,Email to follow
Bruno,Mensah,bruno.mensah@example.edu,Lantern,Sep 7 2026,Design,yes,
Noah,Bergström,noah.bergstrom@example.edu,Kestrel,Sep 9 2026,Computer Science,no,Joining late
Noah,Bergström,noah.bergstrom@example.edu,Kestrel,Sep 9 2026,Computer Science,no,Joining late`;
