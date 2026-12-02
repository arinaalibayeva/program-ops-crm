// Notes and reminders about participants and teams.

import { useCallback } from "react";
import { api } from "../../api";
import type { Note } from "../../types";
import { newId } from "../ids";
import type { Saving } from "../saving";
import type { CohortContextValue } from "../types";

export function useNoteActions({ change, sync }: Saving) {
  const addNudge = useCallback<CohortContextValue["addNudge"]>((subjectId, requirementId) => {
    const id = newId("nudge");
    change((d) => ({
      ...d,
      nudges: [...(d.nudges ?? []), { id, subjectId, requirementId, sentOn: d.today }],
    }));
    sync(() => api("/nudges", { body: { id, subjectId, requirementId } }));
  }, [change, sync]);

  const addNote = useCallback<CohortContextValue["addNote"]>((subjectType, subjectId, body, followUpDate) => {
    const id = newId("note");
    const note: Note = {
      id,
      subjectType,
      subjectId,
      body: body.trim(),
      followUpDate,
      followUpDone: false,
      createdAt: new Date().toISOString(),
    };
    change((d) => ({ ...d, notes: [note, ...d.notes] }));
    sync(() => api("/notes", { body: { id, subjectType, subjectId, body, followUpDate } }));
  }, [change, sync]);

  const updateNote = useCallback<CohortContextValue["updateNote"]>((id, patch) => {
    change((d) => ({
      ...d,
      notes: d.notes.map((n) => {
        if (n.id !== id) return n;
        const next = { ...n, ...patch, followUpDate: "followUpDate" in patch ? (patch.followUpDate ?? undefined) : n.followUpDate };
        return patch.body === undefined
          ? next
          : { ...next, body: patch.body.trim(), updatedAt: new Date().toISOString() };
      }),
    }));
    sync(() => api(`/notes/${id}`, { method: "PATCH", body: patch }));
  }, [change, sync]);

  const deleteNote = useCallback((id: string) => {
    change((d) => ({ ...d, notes: d.notes.filter((n) => n.id !== id) }));
    sync(() => api(`/notes/${id}`, { method: "DELETE" }));
  }, [change, sync]);

  return {
    addNudge,
    addNote,
    updateNote,
    deleteNote,
  };
}
