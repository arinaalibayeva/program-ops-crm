// Helpers for the blank import template (app/admin/import/page.tsx). Reading
// imported values happens on the server (backend/app/services/importing.py).

import type { FieldDefinition } from "./types";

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
