// Loading the cohort, and saving changes: each shows on screen right away,
// then goes to the API, and the saved cohort it returns (usually only what
// changed) replaces it. Also opening past cohorts and other programs.

import { useCallback, useEffect, useRef, useState, type RefObject } from "react";
import { SignInRequired, api, goToSignIn, setCohortVersion } from "../api";
import { setTimeFormat } from "../clock";
import { applyPatch, isPatch, type PatchReply } from "../patch";
import { todayIn } from "../time";
import type { CohortData, NewProgram } from "../types";
import type { CohortSummary } from "./types";

export const PAST_COHORT = "You're looking at a past cohort. Go back to the current one to make changes.";

/** Stands in until the cohort loads; nothing is shown before then. */
const NOT_LOADED: CohortData = {
  program: { id: "", name: "" },
  cohort: { id: "", programId: "", name: "", startDate: "", endDate: "" },
  today: "",
  people: [],
  enrollments: [],
  projects: [],
  teams: [],
  memberships: [],
  events: [],
  attendance: [],
  requirements: [],
  completions: [],
  exemptions: [],
  fields: [],
  partners: [],
  staff: [],
  notes: [],
  recordTypes: [],
  records: [],
  calculations: [],
  rules: [],
  forms: [],
};

/** What the actions use to change the cohort. */
export interface Saving {
  /** Applies a change on screen, unless a past cohort is open. */
  change: (update: (d: CohortData) => CohortData) => void;
  /** Sends a change to the backend and shows what it saved. */
  sync: (request: () => Promise<CohortData | PatchReply>) => void;
  /** Shows a cohort the server sent. */
  accept: (saved: CohortData) => void;
  /** Set while a past cohort is open, when nothing can be changed. */
  readOnly: RefObject<boolean>;
  setSyncError: (message: string | undefined) => void;
}

export function useSaving() {
  const [data, setData] = useState<CohortData>(NOT_LOADED);
  // Before anything renders a time, so every page writes times the same way.
  setTimeFormat(data.organization?.setup?.timeFormat);
  const [loaded, setLoaded] = useState(false);
  const [loadError, setLoadError] = useState<string>();
  const [syncError, setSyncError] = useState<string>();

  // A past cohort being looked at. Changes always go to the current cohort,
  // so nothing can be changed until going back to it.
  const [viewing, setViewing] = useState<CohortSummary>();
  const readOnly = useRef(false);

  /** Applies a change on screen, unless a past cohort is open. */
  const change = useCallback((update: (d: CohortData) => CohortData) => {
    if (readOnly.current) {
      setSyncError(PAST_COHORT);
      return;
    }
    setData(update);
  }, []);

  // The cohort as the server last confirmed it: patches apply to this, not to
  // the screen, which may also show changes still on their way.
  const confirmed = useRef<CohortData | undefined>(undefined);

  /** Shows the cohort the server sent, unless a newer one already arrived
   *  (replies to changes sent together can come back in any order). */
  const accept = useCallback((saved: CohortData) => {
    const last = confirmed.current;
    if (last && last.cohort.id === saved.cohort.id && (saved.version ?? 0) < (last.version ?? 0)) return;
    confirmed.current = saved;
    setCohortVersion(saved.version);
    if (!readOnly.current) setData(saved);
  }, []);

  const load = useCallback(() => {
    setLoadError(undefined);
    api<CohortData>("/cohort")
      .then((saved) => {
        readOnly.current = false;
        setViewing(undefined);
        confirmed.current = undefined;
        accept(saved);
        setLoaded(true);
      })
      .catch((e: Error) => {
        if (e instanceof SignInRequired) goToSignIn();
        else setLoadError(e.message);
      });
  }, [accept]);

  /** Catches up with the whole cohort, after a refusal or a patch that doesn't fit. */
  const refresh = useCallback(() => {
    api<CohortData>("/cohort").then(accept).catch(() => {});
  }, [accept]);

  /** Sends a change to the backend and shows what it saved: usually only what
   *  changed, applied to the last confirmed cohort. If it's refused (also when
   *  someone else changed the same thing first), says why and reloads so the
   *  screen matches the database again. */
  const sync = useCallback(
    (request: () => Promise<CohortData | PatchReply>) => {
      if (readOnly.current) return;
      request()
        .then((reply) => {
          if (!isPatch(reply)) return accept(reply);
          const last = confirmed.current;
          if (last && (last.version ?? 0) === reply.base) accept(applyPatch(last, reply));
          else if (!last || (last.version ?? 0) < reply.version) refresh();
          // Otherwise a newer cohort already arrived, which includes this change.
        })
        .catch((e: Error) => {
          if (e instanceof SignInRequired) return goToSignIn();
          setSyncError(e.message);
          refresh();
        });
    },
    [accept, refresh],
  );

  useEffect(() => {
    load();
  }, [load]);

  const viewCohort = useCallback(
    async (cohort: CohortSummary) => {
      if (cohort.current) return load();
      const past = await api<CohortData>(`/cohorts/${cohort.id}`);
      readOnly.current = true;
      setViewing(cohort);
      setData(past);
    },
    [load],
  );

  /** Shows another program's cohort; everything else then works on it. */
  const switchTo = useCallback(
    (next: CohortData) => {
      readOnly.current = false;
      setViewing(undefined);
      confirmed.current = undefined;
      accept(next);
    },
    [accept],
  );

  const createProgram = useCallback(
    async (program: NewProgram) => switchTo(await api<CohortData>("/programs", { body: program })),
    [switchTo],
  );

  const openProgram = useCallback(
    async (programId: string) =>
      switchTo(await api<CohortData>(`/programs/${programId}/open`, { method: "POST" })),
    [switchTo],
  );

  // Move to the new day when the date changes where the program runs, for
  // pages left open overnight. Checked every minute and on coming back to the
  // tab; each new date is fetched once, so a wrong computer clock can't loop.
  const lastDateTried = useRef<string>(undefined);
  const timezone = data.organization?.timezone;
  useEffect(() => {
    if (!loaded || data.demo || !timezone || viewing) return;
    const zone = timezone;
    function check() {
      const now = todayIn(zone);
      if (now !== data.today && now !== lastDateTried.current) {
        lastDateTried.current = now;
        load();
      }
    }
    const timer = setInterval(check, 60_000);
    window.addEventListener("focus", check);
    document.addEventListener("visibilitychange", check);
    return () => {
      clearInterval(timer);
      window.removeEventListener("focus", check);
      document.removeEventListener("visibilitychange", check);
    };
  }, [loaded, data.demo, data.today, timezone, viewing, load]);

  const saving: Saving = { change, sync, accept, readOnly, setSyncError };
  return {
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
  };
}
