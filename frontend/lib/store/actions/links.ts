// Replacing private links and check-in codes, say after one was shared by
// mistake. The new ones are made on the server, so they show once it answers.

import { useCallback } from "react";
import { api } from "../../api";
import type { Saving } from "../saving";
import type { CohortContextValue } from "../types";

export function useLinkActions({ sync }: Saving) {
  const newPageLink = useCallback<CohortContextValue["newPageLink"]>((kind, id) => {
    sync(() => api(kind === "participant" ? `/participants/${id}/new-link` : `/teams/${id}/new-link`, { body: {} }));
  }, [sync]);

  const newCheckinCode = useCallback<CohortContextValue["newCheckinCode"]>((eventId) => {
    sync(() => api(`/events/${eventId}/new-code`, { body: {} }));
  }, [sync]);

  return { newPageLink, newCheckinCode };
}
