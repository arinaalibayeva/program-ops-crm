"use client";

import { useState } from "react";
import { Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { NativeSelect } from "@/components/native-select";
import { useCohort } from "@/lib/store";
import { EVENT_CATEGORY_LABELS } from "@/lib/events";
import {
  EVENT_CATEGORIES,
  type Condition,
  type EventCategory,
  type FlagStatus,
  type RequirementType,
} from "@/lib/types";
import { activeFields } from "@/lib/fields";
import { DescriptionField, RecordFilterFields } from "./requirement-fields";

const TYPE_OPTIONS: { value: RequirementType; label: string; hint: string }[] =
  [
    {
      value: "attendance_min",
      label: "Attend a minimum number of events",
      hint: 'e.g. "attend at least 3 workshops"',
    },
    {
      value: "complete_by",
      label: "Complete something by a date",
      hint: 'e.g. "project brief by Week 4" or "final report by Dec 11"',
    },
    {
      value: "team_min_size",
      label: "Team keeps a minimum size",
      hint: 'e.g. "every team has at least 3 active members"',
    },
    {
      value: "record_by",
      label: "Log records by a date",
      hint: 'e.g. "one meeting report per team by Oct 31". Logging the record meets it, with no box to tick.',
    },
    {
      value: "field_check",
      label: "A participant field is filled in",
      hint: 'e.g. "deposit paid" or "dietary needs given". Flags everyone whose field isn\'t set.',
    },
  ];

export function NewRequirementDialog() {
  const { data, addRequirement } = useCohort();
  const [open, setOpen] = useState(false);
  const [type, setType] = useState<RequirementType>("attendance_min");
  const [name, setName] = useState("");
  const [category, setCategory] = useState<EventCategory>("workshop");
  const [minCount, setMinCount] = useState(3);
  const [scope, setScope] = useState<"participant" | "team">("participant");
  const [dueDate, setDueDate] = useState(data.today);
  const [minActive, setMinActive] = useState(3);
  const [recordTypeId, setRecordTypeId] = useState("");
  const [minRecords, setMinRecords] = useState(1);
  const [filter, setFilter] = useState<Condition>();
  const [description, setDescription] = useState("");
  const [fieldId, setFieldId] = useState("");
  const [check, setCheck] = useState<"filled" | "checked" | "is">("filled");
  const [checkValue, setCheckValue] = useState("");
  const [flagAs, setFlagAs] = useState<FlagStatus>("at_risk");
  const [message, setMessage] = useState("");
  const [error, setError] = useState<string>();
  const fields = activeFields(data);
  const field = fields.find((f) => f.id === fieldId) ?? fields[0];

  // Only record types that link to what the requirement applies to can count.
  const recordTypes = data.recordTypes.filter((t) =>
    t.fields.some((f) => f.type === "link" && f.linkTo === scope),
  );
  const recordType =
    recordTypes.find((t) => t.id === recordTypeId) ?? recordTypes[0];

  const categoryTotal = data.events.filter(
    (e) => e.category === category,
  ).length;

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) return;
    if (type === "attendance_min") {
      addRequirement({
        name: name.trim(),
        scope: "participant",
        type,
        params: { category, minCount },
      });
    } else if (type === "complete_by") {
      addRequirement({
        name: name.trim(),
        scope,
        type,
        params: {
          dueDate,
          ...(description.trim() ? { description: description.trim() } : {}),
        },
      });
    } else if (type === "record_by") {
      const via = recordType?.fields.find(
        (f) => f.type === "link" && f.linkTo === scope,
      );
      if (!recordType || !via)
        return setError(`No record type links to each ${scope} yet.`);
      addRequirement({
        name: name.trim(),
        scope,
        type,
        params: {
          typeId: recordType.id,
          viaFieldId: via.id,
          minCount: minRecords,
          dueDate,
          dateFieldId: recordType.fields.find((f) => f.type === "date")?.id,
          ...(filter ? { filter } : {}),
          ...(description.trim() ? { description: description.trim() } : {}),
        },
      });
    } else if (type === "field_check") {
      if (!field) return setError("Add a participant field first.");
      const how = field.type === "checkbox" ? "checked" : check;
      if (how === "is" && !checkValue) return setError("Choose the value it must be.");
      addRequirement({
        name: name.trim(),
        scope: "participant",
        type,
        params: {
          fieldId: field.id,
          check: how,
          ...(how === "is" ? { value: checkValue } : {}),
          status: flagAs,
          ...(message.trim() ? { message: message.trim() } : {}),
        },
      });
    } else {
      addRequirement({
        name: name.trim(),
        scope: "team",
        type,
        params: { minActive },
      });
    }
    setOpen(false);
    setName("");
    setError(undefined);
  }

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger render={<Button />} data-tour="new-requirement">
        <Plus />
        New requirement
      </DialogTrigger>
      <DialogContent className="sm:max-w-md">
        <form onSubmit={submit} className="space-y-4">
          <DialogHeader>
            <DialogTitle>New requirement</DialogTitle>
            <DialogDescription>
              {TYPE_OPTIONS.find((t) => t.value === type)?.hint}
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-1.5">
            <Label htmlFor="type">Type</Label>
            <NativeSelect
              id="type"
              value={type}
              onChange={(e) => setType(e.target.value as RequirementType)}
              className="w-full"
            >
              {TYPE_OPTIONS.map((t) => (
                <option key={t.value} value={t.value}>
                  {t.label}
                </option>
              ))}
            </NativeSelect>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="req-name">Name</Label>
            <Input
              id="req-name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Shown on the dashboard"
            />
          </div>

          {type === "attendance_min" && (
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="cat">Event category</Label>
                <NativeSelect
                  id="cat"
                  value={category}
                  onChange={(e) => setCategory(e.target.value as EventCategory)}
                  className="w-full"
                >
                  {EVENT_CATEGORIES.filter((c) => c !== "deadline").map((c) => (
                    <option key={c} value={c}>
                      {EVENT_CATEGORY_LABELS[c]}
                    </option>
                  ))}
                </NativeSelect>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="min">At least</Label>
                <Input
                  id="min"
                  type="number"
                  min={1}
                  value={minCount}
                  onChange={(e) => setMinCount(Number(e.target.value))}
                />
                <p className="text-xs text-muted-foreground">
                  of {categoryTotal} {category} events scheduled
                </p>
              </div>
            </div>
          )}

          {(type === "complete_by" || type === "record_by") && (
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="scope">Applies to</Label>
                <NativeSelect
                  id="scope"
                  value={scope}
                  onChange={(e) => {
                    setScope(e.target.value as "participant" | "team");
                    setFilter(undefined);
                  }}
                  className="w-full"
                >
                  <option value="participant">Each participant</option>
                  <option value="team">Each team</option>
                </NativeSelect>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="due">Due date</Label>
                <Input
                  id="due"
                  type="date"
                  value={dueDate}
                  onChange={(e) => setDueDate(e.target.value)}
                />
              </div>
            </div>
          )}

          {type === "record_by" && (
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="record-type">Records</Label>
                <NativeSelect
                  id="record-type"
                  value={recordType?.id ?? ""}
                  onChange={(e) => {
                    setRecordTypeId(e.target.value);
                    setFilter(undefined);
                  }}
                  className="w-full"
                >
                  {recordTypes.length === 0 && (
                    <option value="">None link here</option>
                  )}
                  {recordTypes.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name}
                    </option>
                  ))}
                </NativeSelect>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="min-records">At least</Label>
                <Input
                  id="min-records"
                  type="number"
                  min={1}
                  value={minRecords}
                  onChange={(e) => setMinRecords(Number(e.target.value))}
                />
              </div>
            </div>
          )}

          {type === "record_by" && (
            <RecordFilterFields
              data={data}
              typeId={recordType?.id}
              filter={filter}
              onChange={setFilter}
            />
          )}

          {(type === "complete_by" || type === "record_by") && (
            <DescriptionField value={description} onChange={setDescription} />
          )}

          {type === "field_check" && (
            <>
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1.5">
                  <Label htmlFor="field">Field</Label>
                  <NativeSelect
                    id="field"
                    value={field?.id ?? ""}
                    onChange={(e) => {
                      setFieldId(e.target.value);
                      setCheckValue("");
                    }}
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
                      value={check}
                      onChange={(e) => setCheck(e.target.value as "filled" | "is")}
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
                    value={checkValue}
                    onChange={(e) => setCheckValue(e.target.value)}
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
                    value={flagAs}
                    onChange={(e) => setFlagAs(e.target.value as FlagStatus)}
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
                    value={message}
                    onChange={(e) => setMessage(e.target.value)}
                    placeholder="e.g. Deposit not paid"
                  />
                </div>
              </div>
            </>
          )}

          {error && <p className="text-sm text-destructive">{error}</p>}

          {type === "team_min_size" && (
            <div className="space-y-1.5">
              <Label htmlFor="min-active">Minimum active members</Label>
              <Input
                id="min-active"
                type="number"
                min={1}
                value={minActive}
                onChange={(e) => setMinActive(Number(e.target.value))}
              />
            </div>
          )}

          <DialogFooter>
            <Button type="submit">Create requirement</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
