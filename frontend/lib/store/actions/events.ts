// The calendar's events.

import { useCallback } from "react";
import { api } from "../../api";
import * as records from "../../record-actions";
import type { ProgramEvent } from "../../types";
import { newId } from "../ids";
import type { Saving } from "../saving";
import type { CohortContextValue } from "../types";

export function useEventActions({ change, sync }: Saving) {
  const addEvent = useCallback<CohortContextValue["addEvent"]>((event) => {
    change((d) => {
      const id = newId("ev");
      const newEvent: ProgramEvent = {
        ...event,
        id,
        cohortId: d.cohort.id,
        checkinToken: newId("chk"),
      };
      return {
        ...d,
        events: [...d.events, newEvent].sort((a, b) => a.date.localeCompare(b.date)),
      };
    });
    sync(() => api("/events", { body: event }));
  }, [change, sync]);

  const updateEvent = useCallback<CohortContextValue["updateEvent"]>((id, event) => {
    change((d) => ({
      ...d,
      events: d.events
        .map((e) => (e.id === id ? { ...e, ...event } : e))
        .sort((a, b) => a.date.localeCompare(b.date)),
    }));
    // Undefined means "clear this"; JSON would leave it out, so it's sent as null.
    const body = Object.fromEntries(Object.entries(event).map(([k, v]) => [k, v ?? null]));
    sync(() => api(`/events/${id}`, { method: "PATCH", body }));
  }, [change, sync]);

  const deleteEvent = useCallback((id: string) => {
    change((d) => records.deleteEvent(d, id));
    sync(() => api(`/events/${id}`, { method: "DELETE" }));
  }, [change, sync]);

  return {
    addEvent,
    updateEvent,
    deleteEvent,
  };
}
