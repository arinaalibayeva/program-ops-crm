// Reading participant field values from spreadsheet text when importing.
// Each value becomes the field's own type; anything that can't be read is
// left out with a note, so one odd cell doesn't stop the whole row.

import type { FieldDefinition, FieldValue } from "./types";

export interface ReadValue {
  value?: FieldValue;
  /** Why the cell was left out, like `"D" isn't a Section option`. */
  problem?: string;
}

const YES = new Set(["yes", "y", "true", "1", "x", "✓"]);
const NO = new Set(["no", "n", "false", "0", ""]);

function pad(n: number): string {
  return String(n).padStart(2, "0");
}

/** YYYY-MM-DD, or a date with the month written out, like "Oct 5, 2026". */
function readDate(text: string): string | undefined {
  const iso = text.match(/^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})$/);
  if (iso) {
    const [, y, m, d] = iso.map(Number);
    const date = new Date(Date.UTC(y, m - 1, d));
    return date.getUTCMonth() === m - 1 ? `${y}-${pad(m)}-${pad(d)}` : undefined;
  }
  // Only dates with a month name: 03/04/2026 could be March or April.
  if (!/[a-z]/i.test(text)) return undefined;
  const parsed = new Date(`${text} 12:00`);
  if (Number.isNaN(parsed.getTime())) return undefined;
  return `${parsed.getFullYear()}-${pad(parsed.getMonth() + 1)}-${pad(parsed.getDate())}`;
}

function matchOption(field: FieldDefinition, text: string): string | undefined {
  return field.options?.find((o) => o.toLowerCase() === text.toLowerCase());
}

export function readFieldValue(field: FieldDefinition, raw: string): ReadValue {
  const text = raw.trim();
  if (field.type === "checkbox") {
    const lower = text.toLowerCase();
    if (YES.has(lower)) return { value: true };
    if (NO.has(lower)) return {};
    return { problem: `"${text}" isn't yes or no for ${field.label}` };
  }
  if (!text) return {};
  switch (field.type) {
    case "number": {
      const n = Number(text.replace(/,/g, ""));
      return Number.isFinite(n) ? { value: n } : { problem: `"${text}" isn't a number for ${field.label}` };
    }
    case "date": {
      const date = readDate(text);
      return date ? { value: date } : { problem: `Use a date like 2026-10-05 for ${field.label}, not "${text}"` };
    }
    case "select": {
      const option = matchOption(field, text);
      return option ? { value: option } : { problem: `"${text}" isn't a ${field.label} option` };
    }
    case "multi_select": {
      const parts = text.split(/[;,]/).map((p) => p.trim()).filter(Boolean);
      const found = parts.map((p) => matchOption(field, p));
      const unknown = parts.filter((_, i) => !found[i]);
      const value = found.filter((o): o is string => Boolean(o));
      return {
        value: value.length ? [...new Set(value)] : undefined,
        problem: unknown.length ? `${unknown.map((u) => `"${u}"`).join(", ")} isn't a ${field.label} option` : undefined,
      };
    }
    default:
      return { value: text };
  }
}

/** Matches a column to a field by its label, ignoring capitals and spaces. */
export function guessColumn(headers: string[], field: FieldDefinition): number {
  const plain = (s: string) => s.toLowerCase().replace(/[^a-z0-9]/g, "");
  return headers.findIndex((h) => plain(h) === plain(field.label));
}

/** A CSV cell, quoted when it needs to be. */
export function csvCell(text: string): string {
  return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

/** An example value for the template spreadsheet. */
export function exampleValue(field: FieldDefinition): string {
  switch (field.type) {
    case "number":
      return "1";
    case "date":
      return "2026-10-05";
    case "select":
      return field.options?.[0] ?? "";
    case "multi_select":
      return (field.options ?? []).slice(0, 2).join("; ");
    case "checkbox":
      return "yes";
    case "url":
      return "https://example.com";
    default:
      return "";
  }
}
