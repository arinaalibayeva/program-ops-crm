// Replies to a change carry only what changed (backend/app/changes.py). This
// applies such a patch to the cohort the browser last had from the server.

import type { CohortData } from "./types";

type Row = Record<string, unknown> & { id: string };

type Part =
  | { value: unknown }
  | { remove: true }
  | { rows: { upsert: Row[]; remove?: string[]; order?: string[] } }
  | { marks: { add: unknown[]; drop: unknown[] } }
  | { statuses: Record<string, { set: Record<string, unknown>; remove?: string[] }> };

export interface PatchReply {
  patch: Record<string, Part>;
  /** The version the patch applies to. */
  base: number;
  /** The version after it. */
  version: number;
}

export function isPatch(reply: unknown): reply is PatchReply {
  return typeof reply === "object" && reply !== null && "patch" in reply && "base" in reply;
}

/** JSON with sorted keys, so equal rows compare equal (like the server's). */
function canonical(value: unknown): string {
  return JSON.stringify(value, (_key, v) =>
    v && typeof v === "object" && !Array.isArray(v)
      ? Object.fromEntries(Object.entries(v).sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0)))
      : v,
  );
}

function rows(old: Row[], { upsert, remove = [], order }: { upsert: Row[]; remove?: string[]; order?: string[] }): Row[] {
  const byId = new Map(old.map((r) => [r.id, r]));
  const gone = new Set(remove);
  for (const id of gone) byId.delete(id);
  const added: string[] = [];
  for (const row of upsert) {
    if (!byId.has(row.id)) added.push(row.id);
    byId.set(row.id, row);
  }
  const ids = order ?? [...old.map((r) => r.id).filter((id) => !gone.has(id)), ...added];
  return ids.map((id) => byId.get(id)!).filter(Boolean);
}

function marks(old: unknown[], { add, drop }: { add: unknown[]; drop: unknown[] }): unknown[] {
  const dropped = new Set(drop.map(canonical));
  return [...old.filter((r) => !dropped.has(canonical(r))), ...add];
}

export function applyPatch(data: CohortData, { patch, version }: PatchReply): CohortData {
  const next: Record<string, unknown> = { ...data, version };
  const old = data as unknown as Record<string, unknown>;
  for (const [key, part] of Object.entries(patch)) {
    if ("value" in part) next[key] = part.value;
    else if ("remove" in part) delete next[key];
    else if ("rows" in part) next[key] = rows((old[key] as Row[]) ?? [], part.rows);
    else if ("marks" in part) next[key] = marks((old[key] as unknown[]) ?? [], part.marks);
    else if ("statuses" in part) {
      const statuses = { ...((old[key] as Record<string, Record<string, unknown>>) ?? {}) };
      for (const [name, change] of Object.entries(part.statuses)) {
        const map = { ...statuses[name], ...change.set };
        for (const id of change.remove ?? []) delete map[id];
        statuses[name] = map;
      }
      next[key] = statuses;
    }
  }
  return next as unknown as CohortData;
}
