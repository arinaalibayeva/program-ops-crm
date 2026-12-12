"use client";

// Pages read data and call actions through useCohort(). Each action updates
// the screen right away, then sends the change to the API and swaps in the
// saved cohort it returns, with its statuses. Saving is in ./saving.ts, and
// the actions are in ./actions/, a file for each area.

import { createContext, useContext, useMemo } from "react";
import type { SubjectStatus } from "../types";
import { useEventActions } from "./actions/events";
import { useLinkActions } from "./actions/links";
import { useNoteActions } from "./actions/notes";
import { usePeopleActions } from "./actions/people";
import { useProgramActions } from "./actions/program";
import { useRecordActions } from "./actions/records";
import { useRequirementActions } from "./actions/requirements";
import { useTeamActions } from "./actions/teams";
import { useSaving } from "./saving";
import type { CohortContextValue } from "./types";

export type { CohortSummary, NewContact, NewEvent, NewParticipant, NewPartner, NotePatch, SettingsPatch } from "./types";

/** For something added a moment ago, until the backend sends its status back. */
const NO_STATUS_YET: SubjectStatus = { status: "on_track", results: [], flags: [] };

const CohortContext = createContext<CohortContextValue | null>(null);

export function CohortProvider({ children }: { children: React.ReactNode }) {
  const {
    saving,
    data,
    loaded,
    loadError,
    load,
    syncError,
    setSyncError,
    viewing,
    viewCohort,
    createProgram,
    openProgram,
  } = useSaving();

  // Statuses come from the backend with the data (see lib/statuses.ts). A change
  // shows right away and its statuses follow when the backend replies.
  const { enrollments, teams: teamList, statuses } = data;
  const participantStatuses = useMemo(() => {
    const map = new Map<string, SubjectStatus>();
    for (const e of enrollments) {
      if (e.status === "active") map.set(e.id, statuses?.participants[e.id] ?? NO_STATUS_YET);
    }
    return map;
  }, [enrollments, statuses]);

  const teamStatuses = useMemo(
    () => new Map(teamList.map((t) => [t.id, statuses?.teams[t.id] ?? NO_STATUS_YET])),
    [teamList, statuses],
  );

  const value: CohortContextValue = {
    data,
    participantStatuses,
    teamStatuses,
    ...useRequirementActions(saving),
    ...usePeopleActions(saving),
    ...useEventActions(saving),
    ...useNoteActions(saving),
    ...useLinkActions(saving),
    ...useTeamActions(saving),
    ...useProgramActions(saving),
    ...useRecordActions(saving),
    createProgram,
    openProgram,
    viewing,
    viewCohort,
    syncError,
    clearSyncError: () => setSyncError(undefined),
  };

  if (!loaded) {
    return (
      <div className="flex min-h-screen items-center justify-center p-6 text-center text-sm text-muted-foreground">
        {loadError ? (
          <div className="space-y-2">
            <p>Couldn&apos;t reach the server: {loadError}</p>
            <button type="button" onClick={load} className="font-medium text-foreground underline">
              Try again
            </button>
          </div>
        ) : (
          "Loading…"
        )}
      </div>
    );
  }

  return <CohortContext.Provider value={value}>{children}</CohortContext.Provider>;
}

export function useCohort(): CohortContextValue {
  const ctx = useContext(CohortContext);
  if (!ctx) throw new Error("useCohort must be used inside <CohortProvider>");
  return ctx;
}

// ---- Convenience selectors ----

export function usePeopleIndex() {
  const { data } = useCohort();
  return useMemo(() => {
    const personById = new Map(data.people.map((p) => [p.id, p]));
    const enrollmentById = new Map(data.enrollments.map((e) => [e.id, e]));
    const teamById = new Map(data.teams.map((t) => [t.id, t]));
    const projectById = new Map(data.projects.map((p) => [p.id, p]));
    const partnerById = new Map(data.partners.map((p) => [p.id, p]));
    const personFor = (enrollmentId: string) => {
      const e = enrollmentById.get(enrollmentId);
      return e ? personById.get(e.personId) : undefined;
    };
    return { personById, enrollmentById, teamById, projectById, partnerById, personFor };
  }, [data]);
}
