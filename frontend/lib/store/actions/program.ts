// The program's settings, starting its next cohort, and resetting the demo.

import { useCallback } from "react";
import { api } from "../../api";
import { startNextCohort as nextCohort, type NewCohort } from "../../next-cohort";
import type { Setup } from "../../workspace";
import { newId } from "../ids";
import { PAST_COHORT, type Saving } from "../saving";
import type { SettingsPatch } from "../types";

export function useProgramActions({ change, sync, readOnly, setSyncError }: Saving) {
  const startNextCohort = useCallback((cohort: NewCohort) => {
    change((d) => nextCohort(d, cohort, newId));
    sync(() => api("/cohorts", { body: cohort }));
  }, [change, sync]);

  const updateSettings = useCallback((patch: SettingsPatch) => {
    change((d) => ({
      ...d,
      organization: d.organization && {
        ...d.organization,
        ...(patch.organizationName !== undefined && { name: patch.organizationName.trim() }),
        ...(patch.timezone !== undefined && { timezone: patch.timezone }),
      },
      program: { ...d.program, ...(patch.programName !== undefined && { name: patch.programName.trim() }) },
      cohort: {
        ...d.cohort,
        ...(patch.cohortName !== undefined && { name: patch.cohortName.trim() }),
        ...(patch.startDate !== undefined && { startDate: patch.startDate }),
        ...(patch.endDate !== undefined && { endDate: patch.endDate }),
      },
    }));
    sync(() => api("/settings", { method: "PATCH", body: patch }));
  }, [change, sync]);

  const updateSetup = useCallback((setup: Setup) => {
    change((d) => ({ ...d, organization: d.organization && { ...d.organization, setup } }));
    sync(() => api("/settings", { method: "PATCH", body: { setup } }));
  }, [change, sync]);

  const reset = useCallback(() => {
    if (readOnly.current) return setSyncError(PAST_COHORT);
    sync(() => api("/reset", { method: "POST" }));
  }, [readOnly, setSyncError, sync]);

  return {
    startNextCohort,
    updateSettings,
    updateSetup,
    reset,
  };
}
