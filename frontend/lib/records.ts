// Custom record types: labels, links, and how calculations and rules read.
// Their values and flags are worked out by the backend; see lib/statuses.ts.

import { formatFieldValue, isEmptyValue } from "./fields";
import { formatDate } from "./format";
import type {
  BuiltInTarget,
  Calculation,
  CalculationKind,
  CohortData,
  Condition,
  ConditionOp,
  CustomRecord,
  FieldDefinition,
  FieldValue,
  RecordField,
  RecordFieldType,
  RecordType,
  Rule,
  RuleOp,
} from "./types";

export const RECORD_FIELD_TYPE_LABELS: Record<RecordFieldType, string> = {
  text: "Short text",
  long_text: "Long text",
  number: "Number",
  date: "Date",
  select: "Pick one",
  multi_select: "Pick several",
  checkbox: "Yes / no",
  url: "Link to a website",
  link: "Link to records",
};

export const BUILT_IN_LABELS: Record<
  BuiltInTarget,
  { one: string; many: string }
> = {
  participant: { one: "Participant", many: "Participants" },
  team: { one: "Team", many: "Teams" },
  event: { one: "Event", many: "Events" },
};

export const CALCULATION_LABELS: Record<CalculationKind, string> = {
  count: "Count",
  latest: "Latest date",
  days_since: "Days since latest",
  percent: "Percent that match",
};

export const CONDITION_LABELS: Record<ConditionOp, string> = {
  is: "is",
  is_not: "is not",
  is_empty: "is empty",
  is_not_empty: "is not empty",
};

export const RULE_OP_LABELS: Record<RuleOp, string> = {
  gt: "is more than",
  gte: "is at least",
  lt: "is less than",
  lte: "is at most",
  eq: "is exactly",
};

function isBuiltIn(target: string): target is BuiltInTarget {
  return target === "participant" || target === "team" || target === "event";
}

export function typeById(data: CohortData, id: string): RecordType | undefined {
  return data.recordTypes.find((t) => t.id === id);
}

/** "Teams", "Participants" or a record type's name. */
export function targetName(
  data: CohortData,
  target: string,
  one = false,
): string {
  if (isBuiltIn(target)) return BUILT_IN_LABELS[target][one ? "one" : "many"];
  const type = typeById(data, target);
  return type ? (one ? type.singular : type.name) : "Deleted type";
}

/** Where a built-in or custom record lives in the admin. */
export function targetHref(target: string, id: string): string {
  if (target === "participant") return `/admin/participants/${id}`;
  if (target === "team") return `/admin/teams/${id}`;
  if (target === "event") return `/admin/events/${id}`;
  return `/admin/records/${target}/${id}`;
}

export function linkedIds(value: FieldValue | undefined): string[] {
  if (Array.isArray(value)) return value;
  return typeof value === "string" && value ? [value] : [];
}

/** A record field shaped like a participant field, so the shared field helpers and inputs work. */
export function asFieldDefinition(field: RecordField): FieldDefinition {
  return {
    id: field.id,
    label: field.label,
    type: field.type === "link" ? "text" : field.type,
    options: field.options,
    required: field.required,
    showInList: true,
    visibleToParticipant: false,
  };
}

export function recordTitle(data: CohortData, record: CustomRecord): string {
  const type = typeById(data, record.typeId);
  if (!type) return "Record";
  const titleField = type.fields.find(
    (f) => f.type !== "link" && f.type !== "checkbox",
  );
  const value = titleField ? record.values[titleField.id] : undefined;
  if (titleField && !isEmptyValue(value))
    return formatFieldValue(asFieldDefinition(titleField), value);
  return `${type.singular} ${formatDate(record.createdAt.slice(0, 10))}`;
}

/** Name of one linked thing, for chips and tables. */
export function linkLabel(
  data: CohortData,
  target: string,
  id: string,
): string {
  if (target === "participant") {
    const e = data.enrollments.find((x) => x.id === id);
    return data.people.find((p) => p.id === e?.personId)?.name ?? "Unknown";
  }
  if (target === "team") {
    const team = data.teams.find((t) => t.id === id);
    return team ? `Team ${team.name}` : "Unknown team";
  }
  if (target === "event")
    return data.events.find((e) => e.id === id)?.title ?? "Unknown event";
  const record = data.records.find((r) => r.id === id);
  return record ? recordTitle(data, record) : "Deleted record";
}

/** Everything a link field can point at, sorted by name. */
export function linkOptions(
  data: CohortData,
  target: string,
): { id: string; label: string }[] {
  let ids: string[];
  if (target === "participant") {
    ids = data.enrollments
      .filter((e) => e.status === "active")
      .map((e) => e.id);
  } else if (target === "team") {
    ids = data.teams.map((t) => t.id);
  } else if (target === "event") {
    return data.events.map((e) => ({
      id: e.id,
      label: `${e.title} · ${formatDate(e.date)}`,
    }));
  } else {
    ids = data.records.filter((r) => r.typeId === target).map((r) => r.id);
  }
  return ids
    .map((id) => ({ id, label: linkLabel(data, target, id) }))
    .sort((a, b) => a.label.localeCompare(b.label));
}

export function formatRecordValue(
  data: CohortData,
  field: RecordField,
  value: FieldValue | undefined,
): string {
  if (field.type === "link") {
    const ids = linkedIds(value);
    return ids.length
      ? ids.map((id) => linkLabel(data, field.linkTo!, id)).join(", ")
      : "—";
  }
  return formatFieldValue(asFieldDefinition(field), value);
}

export function describeCondition(
  data: CohortData,
  type: RecordType | undefined,
  c: Condition,
): string {
  const field = type?.fields.find((f) => f.id === c.fieldId);
  const label = field?.label ?? "a deleted field";
  if (c.op === "is_empty" || c.op === "is_not_empty")
    return `${label} ${CONDITION_LABELS[c.op]}`;
  const value =
    field?.type === "link" && c.value
      ? linkLabel(data, field.linkTo!, c.value)
      : c.value;
  return `${label} ${CONDITION_LABELS[c.op]} ${value || "(blank)"}`;
}

export function formatCalculation(
  calc: Calculation,
  value: number | string | undefined,
): string {
  if (value === undefined) {
    return calc.kind === "percent" ? "No records yet" : "Never";
  }
  if (calc.kind === "latest") return formatDate(String(value));
  if (calc.kind === "percent") return `${value}%`;
  if (calc.kind === "days_since") {
    if (value === 0) return "Today";
    return `${value} day${value === 1 ? "" : "s"} ago`;
  }
  return String(value);
}

export function describeCalculation(
  data: CohortData,
  calc: Calculation,
): string {
  const type = typeById(data, calc.sourceTypeId);
  const via =
    type?.fields.find((f) => f.id === calc.viaFieldId)?.label ??
    "a deleted field";
  const source = type?.name ?? "deleted records";
  const filter = calc.filter
    ? ` where ${describeCondition(data, type, calc.filter)}`
    : "";
  const date =
    type?.fields.find((f) => f.id === calc.dateFieldId)?.label ?? "date";
  const what = {
    count: `Number of ${source}${filter}`,
    percent: `Share of ${source}${filter}`,
    latest: `Latest ${date} of ${source}${filter}`,
    days_since: `Days since the latest ${date} of ${source}${filter}`,
  }[calc.kind];
  return `${what}, linked by ${via}`;
}

/** Only numbers can cross a threshold. */
export function canHaveRules(kind: CalculationKind): boolean {
  return kind !== "latest";
}

export function describeRule(
  rule: Rule,
  calc: Calculation | undefined,
): string {
  const label = calc?.label ?? "A deleted calculation";
  const unit = calc?.kind === "percent" ? "%" : "";
  const main = `${label} ${RULE_OP_LABELS[rule.op]} ${rule.value}${unit}`;
  return rule.whenEmpty ? `${main}, or there's nothing yet` : main;
}

/** Record types with a link field pointing at `target`, for "related records" sections. */
export function incomingLinks(
  data: CohortData,
  target: string,
): { type: RecordType; field: RecordField }[] {
  return data.recordTypes.flatMap((type) =>
    type.fields
      .filter((f) => f.type === "link" && f.linkTo === target)
      .map((field) => ({ type, field })),
  );
}

/** Returns an error for a required field left empty. */
export function validateRecord(
  type: RecordType,
  values: Record<string, FieldValue>,
): string | undefined {
  const missing = type.fields.filter(
    (f) => f.required && f.type !== "checkbox" && isEmptyValue(values[f.id]),
  );
  if (missing.length)
    return `Fill in ${missing.map((f) => f.label).join(", ")}.`;
}

/**
 * The day a record is about: its first date field (a meeting's date, a
 * report's submission date), or the day it was entered if it has none.
 */
export function recordDate(data: CohortData, record: CustomRecord): string {
  const type = data.recordTypes.find((t) => t.id === record.typeId);
  const field = type?.fields.find((f) => f.type === "date");
  const value = field ? record.values[field.id] : undefined;
  return typeof value === "string" && value
    ? value
    : record.createdAt.slice(0, 10);
}
