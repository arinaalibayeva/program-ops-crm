"use client";

// The signed-in admin's own details, saved through the backend.

import { useCallback, useEffect, useState } from "react";
import { api } from "./api";

export interface Profile {
  /** The staff member this is, so pages can show what's yours. */
  id?: string;
  name: string;
  email: string;
  jobTitle?: string;
  pronouns?: string;
  phone?: string;
  /** From the backend: manager, admin or participant. */
  role?: string;
  /** False until they open the confirmation link emailed to them. */
  emailVerified?: boolean;
}

// Shown if the backend can't say who's signed in, e.g. with sign-in turned off.
const DEMO: Profile = {
  id: "staff-demo",
  name: "Arina Alibayeva",
  email: "admin@demo.test",
  jobTitle: "Program coordinator",
};

export function useProfile() {
  const [profile, setProfile] = useState<Profile>();

  useEffect(() => {
    api<Profile>("/me")
      .then(setProfile)
      .catch(() => setProfile(DEMO));
  }, []);

  /** Saves and returns the stored profile; throws with a readable message if refused. */
  const save = useCallback(async (next: Profile) => {
    const saved = await api<Profile>("/me", { method: "PUT", body: next });
    setProfile(saved);
    return saved;
  }, []);

  return { profile, save };
}
