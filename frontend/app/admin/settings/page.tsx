"use client";

// Program settings: the names chosen at sign-up, the cohort's dates, and the
// time zone the program runs in. Managers change them; everyone else can see them.

import { useMemo, useState } from "react";
import { Check } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/native-select";
import { PageHeader } from "@/components/page-header";
import { CohortListCard } from "@/components/settings/cohort-list";
import { NextCohortCard } from "@/components/settings/next-cohort";
import { ProgramsCard } from "@/components/settings/programs-card";
import { WorkspaceCard } from "@/components/settings/workspace-card";
import { DeleteOrganizationCard, ExportCard } from "@/components/settings/organization-data";
import { formatDate } from "@/lib/format";
import { useProfile } from "@/lib/profile";
import { useCohort, type SettingsPatch } from "@/lib/store";
import { allTimeZones, timeZoneLabel } from "@/lib/time";

export default function SettingsPage() {
  const { data, viewing } = useCohort();
  const { profile } = useProfile();
  // Without the backend there's no sign-in, so the one person here can change everything.
  // A past cohort can only be looked at.
  const canEdit = (!profile?.role || profile.role === "manager") && !viewing;

  // What's saved. The form starts from it and compares against it to know what changed.
  const saved = {
    organizationName: data.organization?.name ?? "",
    programName: data.program.name,
    cohortName: data.cohort.name,
    startDate: data.cohort.startDate,
    endDate: data.cohort.endDate,
    timezone: data.organization?.timezone ?? "",
  };
  return (
    <div className="max-w-2xl">
      <PageHeader
        title="Program settings"
        description={
          viewing
            ? "You're looking at a past cohort, so these can't be changed."
            : canEdit
              ? "Names, dates, time zone and how your workspace looks."
              : "Only a manager can change these. Ask one if something needs updating."
        }
      />
      {/* Keyed by cohort, so starting the next one resets the form to its values. */}
      <SettingsForm key={data.cohort.id} saved={saved} canEdit={canEdit} />
      <div className="mt-5 space-y-5">
        {!viewing && <ProgramsCard canAdd={canEdit} />}
        {!viewing && <WorkspaceCard canEdit={canEdit} />}
        <CohortListCard />
        {!viewing && <NextCohortCard canEdit={canEdit} />}
        {canEdit && (
          <>
            <ExportCard />
            <DeleteOrganizationCard />
          </>
        )}
      </div>
    </div>
  );
}

type Values = Required<SettingsPatch>;

function SettingsForm({ saved, canEdit }: { saved: Values; canEdit: boolean }) {
  const { data, updateSettings } = useCohort();
  const [values, setValues] = useState<Values>(saved);
  const [error, setError] = useState<string>();
  const [justSaved, setJustSaved] = useState(false);
  const hasOrganization = Boolean(data.organization);

  const zones = useMemo(() => {
    const all = allTimeZones();
    // Browsers leave UTC out of their list, but it's where existing organizations start.
    return values.timezone && !all.includes(values.timezone) ? [values.timezone, ...all] : all;
  }, [values.timezone]);

  const changed = (Object.keys(values) as (keyof Values)[]).filter((k) => values[k] !== saved[k]);

  function set<K extends keyof Values>(key: K) {
    return (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
      setJustSaved(false);
      setValues((v) => ({ ...v, [key]: e.target.value }));
    };
  }

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (hasOrganization && !values.organizationName.trim()) return setError("Enter your organization's name.");
    if (!values.programName.trim()) return setError("Enter your program's name.");
    if (!values.cohortName.trim()) return setError("Enter a name for this cohort.");
    if (!values.startDate || !values.endDate) return setError("Choose a start and an end date.");
    if (values.endDate <= values.startDate) return setError("The end date must be after the start date.");
    setError(undefined);
    updateSettings(Object.fromEntries(changed.map((k) => [k, values[k]])) as SettingsPatch);
    setJustSaved(true);
  }

  return (
    <form onSubmit={submit}>
      <Card className="gap-6 rounded-2xl px-6 py-6">
        <fieldset disabled={!canEdit} className="space-y-6">
          {hasOrganization && (
            <section className="space-y-3">
              <h2 className="font-semibold">Organization</h2>
              <div className="space-y-1.5">
                <Label htmlFor="organization-name">Organization name</Label>
                <Input
                  id="organization-name"
                  maxLength={200}
                  value={values.organizationName}
                  onChange={set("organizationName")}
                />
              </div>
            </section>
          )}

          <section className="space-y-3">
            <h2 className="font-semibold">Program and cohort</h2>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="program-name">Program name</Label>
                <Input id="program-name" maxLength={200} value={values.programName} onChange={set("programName")} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="cohort-name">Cohort name</Label>
                <Input
                  id="cohort-name"
                  maxLength={200}
                  value={values.cohortName}
                  onChange={set("cohortName")}
                  placeholder="Fall 2026"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="start-date">Starts</Label>
                <Input id="start-date" type="date" value={values.startDate} onChange={set("startDate")} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="end-date">Ends</Label>
                <Input id="end-date" type="date" value={values.endDate} onChange={set("endDate")} />
              </div>
            </div>
            <p className="text-xs text-muted-foreground">
              The dates set the week count on Today and your Profile.
            </p>
          </section>

          {hasOrganization && (
            <section className="space-y-3">
              <h2 className="font-semibold">Time zone</h2>
              <div className="space-y-1.5">
                <Label htmlFor="timezone">Where your program runs</Label>
                <NativeSelect id="timezone" value={values.timezone} onChange={set("timezone")} className="w-full">
                  {zones.map((zone) => (
                    <option key={zone} value={zone}>
                      {zone.replaceAll("_", " ")}
                    </option>
                  ))}
                </NativeSelect>
              </div>
              <p className="text-xs text-muted-foreground">
                {data.demo
                  ? "The demo stays on a fixed date so its sample data always looks the same."
                  : `Everyone on your team sees the same date: today is ${formatDate(data.today, { weekday: true })} in ${timeZoneLabel(saved.timezone)}. Deadlines and event times follow this time zone.`}
              </p>
            </section>
          )}
        </fieldset>

        {canEdit && (
          <div className="flex flex-wrap items-center gap-3 border-t pt-5">
            <Button type="submit" disabled={changed.length === 0}>
              Save changes
            </Button>
            {justSaved && changed.length === 0 && (
              <span className="flex items-center gap-1 text-sm text-muted-foreground">
                <Check className="size-4" /> Saved
              </span>
            )}
            {error && (
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
            )}
          </div>
        )}
      </Card>
    </form>
  );
}
