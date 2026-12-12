"use client";

import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/native-select";
import { activeFields } from "@/lib/fields";
import type { CohortData, Condition, FlagStatus, Requirement } from "@/lib/types";

type FieldCheckParams = Extract<Requirement, { type: "field_check" }>["params"];

/** What a field rule checks, as the dialogs hold it while it's being edited. */
export interface FieldCheck {
  fieldId: string;
  check: "filled" | "checked" | "is";
  value: string;
  status: FlagStatus;
  message: string;
}

export function fieldCheckFrom(params: Record<string, unknown>): FieldCheck {
  return {
    fieldId: String(params.fieldId ?? ""),
    check: (params.check as FieldCheck["check"]) ?? "filled",
    value: String(params.value ?? ""),
    status: (params.status as FlagStatus) ?? "at_risk",
    message: String(params.message ?? ""),
  };
}

/** The rule's params, or what's missing. A checkbox can only be "ticked". */
export function fieldCheckParams(
  data: CohortData,
  v: FieldCheck,
): { params: FieldCheckParams } | { error: string } {
  const fields = activeFields(data);
  const field = fields.find((f) => f.id === v.fieldId) ?? fields[0];
  if (!field) return { error: "Add a participant field first." };
  const how: FieldCheckParams["check"] =
    field.type === "checkbox" ? "checked" : v.check === "checked" ? "filled" : v.check;
  if (how === "is" && !v.value) return { error: "Choose the value it must be." };
  return {
    params: {
      fieldId: field.id,
      check: how,
      ...(how === "is" ? { value: v.value } : {}),
      status: v.status,
      ...(v.message.trim() ? { message: v.message.trim() } : {}),
    },
  };
}

/** Which participant field must be set, how, and what to flag when it isn't. */
export function FieldCheckFields({
  data,
  value,
  onChange,
}: {
  data: CohortData;
  value: FieldCheck;
  onChange: (patch: Partial<FieldCheck>) => void;
}) {
  const fields = activeFields(data);
  const field = fields.find((f) => f.id === value.fieldId) ?? fields[0];
  const check = field?.type === "checkbox" ? "checked" : value.check;
  return (
    <>
      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-1.5">
          <Label htmlFor="field">Field</Label>
          <NativeSelect
            id="field"
            value={field?.id ?? ""}
            onChange={(e) => onChange({ fieldId: e.target.value, value: "" })}
            className="w-full"
          >
            {fields.length === 0 && <option value="">No fields yet</option>}
            {fields.map((f) => (
              <option key={f.id} value={f.id}>
                {f.label}
              </option>
            ))}
          </NativeSelect>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="check">Must be</Label>
          {field?.type === "checkbox" ? (
            <p className="pt-2 text-sm">Ticked</p>
          ) : (
            <NativeSelect
              id="check"
              value={check === "checked" ? "filled" : check}
              onChange={(e) => onChange({ check: e.target.value as "filled" | "is" })}
              className="w-full"
            >
              <option value="filled">Filled in</option>
              {field?.options && <option value="is">A set value</option>}
            </NativeSelect>
          )}
        </div>
      </div>
      {check === "is" && field?.options && field.type !== "checkbox" && (
        <div className="space-y-1.5">
          <Label htmlFor="check-value">Value</Label>
          <NativeSelect
            id="check-value"
            value={value.value}
            onChange={(e) => onChange({ value: e.target.value })}
            className="w-full"
          >
            <option value="">Choose…</option>
            {field.options.map((o) => (
              <option key={o} value={o}>
                {o}
              </option>
            ))}
          </NativeSelect>
        </div>
      )}
      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-1.5">
          <Label htmlFor="flag-as">If not, flag as</Label>
          <NativeSelect
            id="flag-as"
            value={value.status}
            onChange={(e) => onChange({ status: e.target.value as FlagStatus })}
            className="w-full"
          >
            <option value="at_risk">At risk</option>
            <option value="late">Late</option>
          </NativeSelect>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="message">Reason shown</Label>
          <Input
            id="message"
            value={value.message}
            onChange={(e) => onChange({ message: e.target.value })}
            placeholder="e.g. Deposit not paid"
          />
        </div>
      </div>
    </>
  );
}

/** "Only count records where [Month] is [October]", for record deadlines. */
export function RecordFilterFields({
  data,
  typeId,
  filter,
  onChange,
}: {
  data: CohortData;
  typeId: string | undefined;
  filter: Condition | undefined;
  onChange: (filter: Condition | undefined) => void;
}) {
  const type = data.recordTypes.find((t) => t.id === typeId);
  const choices = type?.fields.filter((f) => f.type === "select") ?? [];
  if (choices.length === 0) return null;
  const field = choices.find((f) => f.id === filter?.fieldId);

  return (
    <div className="grid grid-cols-2 gap-3">
      <div className="space-y-1.5">
        <Label htmlFor="filter-field">Only count records where</Label>
        <NativeSelect
          id="filter-field"
          value={filter?.fieldId ?? ""}
          onChange={(e) => {
            const next = choices.find((f) => f.id === e.target.value);
            onChange(
              next
                ? { fieldId: next.id, op: "is", value: next.options?.[0] ?? "" }
                : undefined,
            );
          }}
          className="w-full"
        >
          <option value="">Any record counts</option>
          {choices.map((f) => (
            <option key={f.id} value={f.id}>
              {f.label}
            </option>
          ))}
        </NativeSelect>
      </div>
      {field && (
        <div className="space-y-1.5">
          <Label htmlFor="filter-value">is</Label>
          <NativeSelect
            id="filter-value"
            value={filter?.value ?? ""}
            onChange={(e) =>
              onChange({ fieldId: field.id, op: "is", value: e.target.value })
            }
            className="w-full"
          >
            {field.options?.map((o) => (
              <option key={o} value={o}>
                {o}
              </option>
            ))}
          </NativeSelect>
        </div>
      )}
    </div>
  );
}

export function DescriptionField({
  value,
  onChange,
}: {
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <div className="space-y-1.5">
      <Label htmlFor="req-description">What to hand in</Label>
      <textarea
        id="req-description"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        rows={3}
        placeholder="Shown on the calendar, e.g. one PDF on Forum"
        className="w-full rounded-lg border border-input bg-transparent px-2.5 py-1.5 text-sm outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
      />
    </div>
  );
}

export function NumberField({
  id,
  label,
  value,
  onChange,
}: {
  id: string;
  label: string;
  value: number;
  onChange: (value: number) => void;
}) {
  return (
    <div className="space-y-1.5">
      <Label htmlFor={id}>{label}</Label>
      <Input
        id={id}
        type="number"
        min={1}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
      />
    </div>
  );
}
