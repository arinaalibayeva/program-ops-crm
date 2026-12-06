// Attendance, requirements, and who's done or excused from them.

import { useCallback } from "react";
import { api } from "../../api";
import type { Requirement } from "../../types";
import { newId } from "../ids";
import type { Saving } from "../saving";

export function useRequirementActions({ change, sync }: Saving) {
  const toggleAttendance = useCallback((eventId: string, enrollmentId: string) => {
    change((d) => {
      const exists = d.attendance.some(
        (a) => a.eventId === eventId && a.enrollmentId === enrollmentId,
      );
      return {
        ...d,
        attendance: exists
          ? d.attendance.filter(
              (a) => !(a.eventId === eventId && a.enrollmentId === enrollmentId),
            )
          : [...d.attendance, { eventId, enrollmentId, source: "manual" }],
      };
    });
    sync(() => api("/attendance/toggle", { body: { eventId, enrollmentId } }));
  }, [change, sync]);

  const toggleCompletion = useCallback((requirementId: string, subjectId: string) => {
    change((d) => {
      const exists = d.completions.some(
        (c) => c.requirementId === requirementId && c.subjectId === subjectId,
      );
      return {
        ...d,
        completions: exists
          ? d.completions.filter(
              (c) => !(c.requirementId === requirementId && c.subjectId === subjectId),
            )
          : [...d.completions, { requirementId, subjectId, completedAt: d.today }],
      };
    });
    sync(() => api("/completions/toggle", { body: { requirementId, subjectId } }));
  }, [change, sync]);

  const setExemption = useCallback((requirementId: string, subjectId: string, reason: string | undefined, until?: string) => {
    change((d) => {
      const others = d.exemptions.filter((x) => !(x.requirementId === requirementId && x.subjectId === subjectId));
      return {
        ...d,
        exemptions:
          reason === undefined
            ? others
            : [...others, { requirementId, subjectId, reason: reason.trim() || undefined, until: until || undefined }],
      };
    });
    sync(() =>
      api("/exemptions", {
        method: "PUT",
        body: { requirementId, subjectId, excused: reason !== undefined, reason, until: until || null },
      }),
    );
  }, [change, sync]);

  const setAttendanceTaken = useCallback((eventId: string, taken: boolean) => {
    change((d) => ({
      ...d,
      events: d.events.map((e) => (e.id === eventId ? { ...e, attendanceTaken: taken } : e)),
    }));
    sync(() => api("/attendance/taken", { body: { eventId, taken } }));
  }, [change, sync]);

  const addRequirement = useCallback((req: Omit<Requirement, "id">) => {
    change((d) => ({
      ...d,
      requirements: [...d.requirements, { ...req, id: newId("req") } as Requirement],
    }));
    sync(() => api("/requirements", { body: req }));
  }, [change, sync]);

  const updateRequirement = useCallback((req: Requirement) => {
    change((d) => ({ ...d, requirements: d.requirements.map((r) => (r.id === req.id ? req : r)) }));
    const { id, ...body } = req;
    sync(() => api(`/requirements/${id}`, { method: "PUT", body }));
  }, [change, sync]);

  const deleteRequirement = useCallback((id: string) => {
    change((d) => ({
      ...d,
      requirements: d.requirements.filter((r) => r.id !== id),
      completions: d.completions.filter((c) => c.requirementId !== id),
      exemptions: d.exemptions.filter((x) => x.requirementId !== id),
    }));
    sync(() => api(`/requirements/${id}`, { method: "DELETE" }));
  }, [change, sync]);

  return {
    toggleAttendance,
    toggleCompletion,
    setExemption,
    setAttendanceTaken,
    addRequirement,
    updateRequirement,
    deleteRequirement,
  };
}
