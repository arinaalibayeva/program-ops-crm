// Custom record types, their records, calculations, rules and forms.

import { useCallback } from "react";
import { api } from "../../api";
import * as records from "../../record-actions";
import type {
  NewCalculation,
  NewRecordField,
  NewRecordForm,
  NewRecordType,
  NewRule,
} from "../../record-actions";
import type { FieldValue } from "../../types";
import { newId, newToken } from "../ids";
import type { Saving } from "../saving";

export function useRecordActions({ change, sync }: Saving) {
  // Each applies the change here, then sends it with the same id so the
  // backend's copy matches and pages can link to it straight away.

  const addRecordType = useCallback((input: NewRecordType) => {
    const id = newId("rt");
    change((d) => records.addRecordType(d, id, input));
    sync(() => api("/record-types", { body: { id, ...input } }));
    return id;
  }, [change, sync]);

  const updateRecordType = useCallback((id: string, patch: Partial<NewRecordType>) => {
    change((d) => records.updateRecordType(d, id, patch));
    sync(() => api(`/record-types/${id}`, { method: "PATCH", body: patch }));
  }, [change, sync]);

  const deleteRecordType = useCallback((id: string) => {
    change((d) => records.deleteRecordType(d, id));
    sync(() => api(`/record-types/${id}`, { method: "DELETE" }));
  }, [change, sync]);

  const addRecordField = useCallback((typeId: string, field: NewRecordField) => {
    const id = newId("rf");
    change((d) => records.addRecordField(d, typeId, id, field));
    sync(() => api(`/record-types/${typeId}/fields`, { body: { id, ...field } }));
    return id;
  }, [change, sync]);

  const updateRecordField = useCallback(
    (typeId: string, fieldId: string, patch: Partial<NewRecordField>) => {
      change((d) => records.updateRecordField(d, typeId, fieldId, patch));
      sync(() => api(`/record-fields/${fieldId}`, { method: "PATCH", body: patch }));
    },
    [change, sync],
  );

  const moveRecordField = useCallback((typeId: string, fieldId: string, toIndex: number) => {
    change((d) => records.moveRecordField(d, typeId, fieldId, toIndex));
    sync(() => api(`/record-fields/${fieldId}/move`, { body: { toIndex } }));
  }, [change, sync]);

  const deleteRecordField = useCallback((typeId: string, fieldId: string) => {
    change((d) => records.deleteRecordField(d, typeId, fieldId));
    sync(() => api(`/record-fields/${fieldId}`, { method: "DELETE" }));
  }, [change, sync]);

  const addRecord = useCallback((typeId: string, values: Record<string, FieldValue>) => {
    const id = newId("rec");
    change((d) => records.addRecord(d, id, typeId, values));
    sync(() => api("/records", { body: { id, typeId, values } }));
    return id;
  }, [change, sync]);

  const updateRecord = useCallback((id: string, values: Record<string, FieldValue>) => {
    change((d) => records.updateRecord(d, id, values));
    sync(() => api(`/records/${id}`, { method: "PUT", body: { values } }));
  }, [change, sync]);

  const deleteRecord = useCallback((id: string) => {
    change((d) => records.deleteRecord(d, id));
    sync(() => api(`/records/${id}`, { method: "DELETE" }));
  }, [change, sync]);

  const addCalculation = useCallback((calc: NewCalculation) => {
    const id = newId("calc");
    change((d) => records.addCalculation(d, id, calc));
    sync(() => api("/calculations", { body: { id, ...calc } }));
    return id;
  }, [change, sync]);

  const deleteCalculation = useCallback((id: string) => {
    change((d) => records.deleteCalculation(d, id));
    sync(() => api(`/calculations/${id}`, { method: "DELETE" }));
  }, [change, sync]);

  const addRule = useCallback((rule: NewRule) => {
    const id = newId("rule");
    change((d) => records.addRule(d, id, rule));
    sync(() => api("/rules", { body: { id, ...rule } }));
  }, [change, sync]);

  const deleteRule = useCallback((id: string) => {
    change((d) => records.deleteRule(d, id));
    sync(() => api(`/rules/${id}`, { method: "DELETE" }));
  }, [change, sync]);

  const addForm = useCallback((form: NewRecordForm) => {
    const id = newId("form");
    const token = newToken();
    change((d) => records.addForm(d, id, token, form));
    sync(() => api("/forms", { body: { id, token, ...form } }));
    return id;
  }, [change, sync]);

  const updateForm = useCallback((id: string, patch: Partial<NewRecordForm>) => {
    change((d) => records.updateForm(d, id, patch));
    sync(() => api(`/forms/${id}`, { method: "PATCH", body: patch }));
  }, [change, sync]);

  const deleteForm = useCallback((id: string) => {
    change((d) => records.deleteForm(d, id));
    sync(() => api(`/forms/${id}`, { method: "DELETE" }));
  }, [change, sync]);

  return {
    addRecordType,
    updateRecordType,
    deleteRecordType,
    addRecordField,
    updateRecordField,
    moveRecordField,
    deleteRecordField,
    addRecord,
    updateRecord,
    deleteRecord,
    addCalculation,
    deleteCalculation,
    addRule,
    deleteRule,
    addForm,
    updateForm,
    deleteForm,
  };
}
