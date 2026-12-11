// Teams, their staff member and project, and partners with their contacts.

import { useCallback } from "react";
import { api } from "../../api";
import * as teams from "../../team-actions";
import { newId } from "../ids";
import type { Saving } from "../saving";
import type { NewContact, NewPartner } from "../types";

export function useTeamActions({ change, sync }: Saving) {
  const addPartner = useCallback((partner: NewPartner) => {
    const id = newId("partner");
    change((d) => ({ ...d, partners: [...d.partners, { ...partner, id, programId: d.program.id, contacts: [] }] }));
    sync(() => api("/partners", { body: { id, ...partner } }));
    return id;
  }, [change, sync]);

  const addTeam = useCallback((name: string) => {
    const id = newId("team");
    change((d) => ({ ...d, teams: [...d.teams, { id, cohortId: d.cohort.id, name: name.trim() }] }));
    sync(() => api("/teams", { body: { id, name } }));
    return id;
  }, [change, sync]);

  const renameTeam = useCallback((teamId: string, name: string) => {
    change((d) => teams.renameTeam(d, teamId, name));
    sync(() => api(`/teams/${teamId}`, { method: "PATCH", body: { name } }));
  }, [change, sync]);

  const setTeamMembers = useCallback((teamId: string, enrollmentIds: string[]) => {
    change((d) => teams.setTeamMembers(d, teamId, enrollmentIds));
    sync(() => api(`/teams/${teamId}/members`, { method: "PUT", body: { enrollmentIds } }));
  }, [change, sync]);

  const deleteTeam = useCallback((teamId: string) => {
    change((d) => teams.deleteTeam(d, teamId));
    sync(() => api(`/teams/${teamId}`, { method: "DELETE" }));
  }, [change, sync]);

  const updatePartner = useCallback((id: string, patch: Partial<NewPartner>) => {
    change((d) => ({
      ...d,
      partners: d.partners.map((p) => (p.id === id ? { ...p, ...patch } : p)),
    }));
    // Undefined means "clear this"; JSON would leave it out, so it's sent as null.
    const body = Object.fromEntries(Object.entries(patch).map(([k, v]) => [k, v ?? null]));
    sync(() => api(`/partners/${id}`, { method: "PATCH", body }));
  }, [change, sync]);

  const addContact = useCallback((partnerId: string, contact: NewContact) => {
    const id = newId("contact");
    change((d) => ({
      ...d,
      partners: d.partners.map((p) =>
        p.id === partnerId ? { ...p, contacts: [...p.contacts, { ...contact, id }] } : p,
      ),
    }));
    sync(() => api(`/partners/${partnerId}/contacts`, { body: { id, ...contact } }));
  }, [change, sync]);

  const deleteContact = useCallback((partnerId: string, contactId: string) => {
    change((d) => ({
      ...d,
      partners: d.partners.map((p) =>
        p.id === partnerId ? { ...p, contacts: p.contacts.filter((c) => c.id !== contactId) } : p,
      ),
    }));
    sync(() => api(`/partner-contacts/${contactId}`, { method: "DELETE" }));
  }, [change, sync]);

  const setProjectPartner = useCallback((projectId: string, partnerId: string | undefined) => {
    change((d) => ({
      ...d,
      projects: d.projects.map((p) => (p.id === projectId ? { ...p, partnerId } : p)),
    }));
    sync(() => api(`/projects/${projectId}/partner`, { method: "PUT", body: { partnerId: partnerId ?? null } }));
  }, [change, sync]);

  const setTeamOwner = useCallback((teamId: string, ownerId: string | undefined) => {
    change((d) => ({
      ...d,
      teams: d.teams.map((t) => (t.id === teamId ? { ...t, ownerId } : t)),
    }));
    sync(() => api(`/teams/${teamId}/owner`, { method: "PUT", body: { ownerId: ownerId ?? null } }));
  }, [change, sync]);

  return {
    addPartner,
    addTeam,
    renameTeam,
    setTeamMembers,
    deleteTeam,
    updatePartner,
    addContact,
    deleteContact,
    setProjectPartner,
    setTeamOwner,
  };
}
