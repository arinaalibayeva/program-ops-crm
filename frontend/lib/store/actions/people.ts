// Participants, bringing in lists, and the fields kept about participants.

import { useCallback } from "react";
import { api } from "../../api";
import type { ImportRequest, ImportResult } from "../../importing";
import { applyDraft, type ParticipantDraft } from "../../participant-draft";
import type { CohortData, FieldDefinition } from "../../types";
import { newId } from "../ids";
import { PAST_COHORT, type Saving } from "../saving";
import type { CohortContextValue, NewParticipant } from "../types";

export function usePeopleActions({ change, sync, accept, readOnly }: Saving) {
  const updateParticipant = useCallback(
    (enrollmentId: string, draft: ParticipantDraft) => {
      change((d) => applyDraft(d, enrollmentId, draft));
      sync(() => api(`/participants/${enrollmentId}`, { method: "PUT", body: draft }));
    },
    [change, sync],
  );

  const addParticipants = useCallback(
    async (rows: NewParticipant[]) => {
      if (readOnly.current) throw new Error(PAST_COHORT);
      const result = await api<{ added: number; data: CohortData }>("/participants", {
        body: { rows },
      });
      accept(result.data);
      return result.added;
    },
    [accept, readOnly],
  );

  const importList = useCallback(
    async (body: ImportRequest) => {
      if (readOnly.current) throw new Error(PAST_COHORT);
      const result = await api<ImportResult>("/import/run", { body });
      accept(result.data);
      return result;
    },
    [accept, readOnly],
  );

  const syncSource = useCallback(
    async (sourceId: string) => {
      if (readOnly.current) throw new Error(PAST_COHORT);
      const result = await api<ImportResult>(`/import/sources/${sourceId}/sync`, { method: "POST" });
      accept(result.data);
      return result;
    },
    [accept, readOnly],
  );

  const addField = useCallback((field: Omit<FieldDefinition, "id">) => {
    change((d) => ({ ...d, fields: [...d.fields, { ...field, id: newId("field") }] }));
    sync(() => api("/fields", { body: field }));
  }, [change, sync]);

  const updateField = useCallback<CohortContextValue["updateField"]>((id, patch) => {
    change((d) => ({
      ...d,
      fields: d.fields.map((f) => (f.id === id ? { ...f, ...patch } : f)),
    }));
    sync(() => api(`/fields/${id}`, { method: "PATCH", body: patch }));
  }, [change, sync]);

  const moveField = useCallback((id: string, toIndex: number) => {
    change((d) => {
      const fields = [...d.fields];
      const from = fields.findIndex((f) => f.id === id);
      if (from === -1 || from === toIndex) return d;
      const [field] = fields.splice(from, 1);
      fields.splice(toIndex, 0, field);
      return { ...d, fields };
    });
    sync(() => api(`/fields/${id}/move`, { body: { toIndex } }));
  }, [change, sync]);

  // Permanent: also removes every participant's value for the field.
  const deleteField = useCallback((id: string) => {
    change((d) => ({
      ...d,
      fields: d.fields.filter((f) => f.id !== id),
      enrollments: d.enrollments.map((e) => {
        if (!e.fields || !(id in e.fields)) return e;
        const fields = { ...e.fields };
        delete fields[id];
        return { ...e, fields };
      }),
    }));
    sync(() => api(`/fields/${id}`, { method: "DELETE" }));
  }, [change, sync]);

  return {
    updateParticipant,
    addParticipants,
    importList,
    syncSource,
    addField,
    updateField,
    moveField,
    deleteField,
  };
}
