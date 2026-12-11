"use client";

// How an organization runs its program, from the questions at sign-up: what it
// calls people and groups, which parts of the app it uses, and how it writes
// times. Pages read it through useWorkspace(), so a course sees "Students" and
// no Partners page, while a hackathon sees "Hackers" and "Sponsors".
// Saved on the organization (backend/app/schemas.py Setup) and changeable in
// Program settings.

import {
  Building2,
  Code2,
  GraduationCap,
  HandHeart,
  Lightbulb,
  Rocket,
  Shapes,
  Sparkles,
  type LucideIcon,
} from "lucide-react";
import type { IosColor } from "./ios-colors";
import { useMemo } from "react";
import { useCohort } from "./store";

export type ProgramKind =
  | "fellowship"
  | "internship"
  | "accelerator"
  | "hackathon"
  | "course"
  | "bootcamp"
  | "volunteer"
  | "other";

export interface Term {
  one: string;
  many: string;
}

export interface Terms {
  participant: Term;
  team: Term;
  staff: Term;
  partner: Term;
}

export interface Features {
  teams: boolean;
  partners: boolean;
  forms: boolean;
}

export type TimeFormat = "12h" | "24h";

export interface Setup {
  kind: ProgramKind;
  terms: Terms;
  features: Features;
  timeFormat: TimeFormat;
}

/** Sign-up templates on the backend (backend/app/services/templates.py). */
export type Template = "blank" | "fellowship" | "hackathon" | "course";

export const DEFAULT_SETUP: Setup = {
  kind: "other",
  terms: {
    participant: { one: "Participant", many: "Participants" },
    team: { one: "Team", many: "Teams" },
    staff: { one: "Staff member", many: "Staff" },
    partner: { one: "Partner", many: "Partners" },
  },
  features: { teams: true, partners: true, forms: true },
  timeFormat: "12h",
};

export interface Preset {
  kind: ProgramKind;
  label: string;
  hint: string;
  icon: LucideIcon;
  color: IosColor;
  terms: Terms;
  features: Features;
  /** Suggested starting requirements and fields; blank means none to offer. */
  template: Template;
}

const t = (one: string, many: string): Term => ({ one, many });

/** The kinds of program sign-up offers, each with the words and features it usually wants. */
export const PRESETS: Preset[] = [
  {
    kind: "fellowship",
    label: "Fellowship",
    hint: "Cohorts working on projects, often with partners",
    icon: Sparkles,
    color: "blue",
    terms: { participant: t("Fellow", "Fellows"), team: t("Team", "Teams"), staff: t("Staff member", "Staff"), partner: t("Partner", "Partners") },
    features: { teams: true, partners: true, forms: true },
    template: "fellowship",
  },
  {
    kind: "internship",
    label: "Internship program",
    hint: "Interns placed with host organizations",
    icon: Building2,
    color: "indigo",
    terms: { participant: t("Intern", "Interns"), team: t("Team", "Teams"), staff: t("Manager", "Managers"), partner: t("Host organization", "Host organizations") },
    features: { teams: false, partners: true, forms: true },
    template: "blank",
  },
  {
    kind: "accelerator",
    label: "Accelerator",
    hint: "Startups, founders and mentors",
    icon: Rocket,
    color: "orange",
    terms: { participant: t("Founder", "Founders"), team: t("Startup", "Startups"), staff: t("Program manager", "Program managers"), partner: t("Partner", "Partners") },
    features: { teams: true, partners: true, forms: true },
    template: "fellowship",
  },
  {
    kind: "hackathon",
    label: "Hackathon",
    hint: "Short and intense, teams build and submit",
    icon: Code2,
    color: "purple",
    terms: { participant: t("Hacker", "Hackers"), team: t("Team", "Teams"), staff: t("Organizer", "Organizers"), partner: t("Sponsor", "Sponsors") },
    features: { teams: true, partners: true, forms: true },
    template: "hackathon",
  },
  {
    kind: "course",
    label: "University course",
    hint: "Students, sections, office hours and projects",
    icon: GraduationCap,
    color: "green",
    terms: { participant: t("Student", "Students"), team: t("Group", "Groups"), staff: t("TA", "TAs"), partner: t("Client", "Clients") },
    features: { teams: true, partners: false, forms: true },
    template: "course",
  },
  {
    kind: "bootcamp",
    label: "Bootcamp or training",
    hint: "Learners going through a curriculum",
    icon: Lightbulb,
    color: "teal",
    terms: { participant: t("Learner", "Learners"), team: t("Squad", "Squads"), staff: t("Instructor", "Instructors"), partner: t("Hiring partner", "Hiring partners") },
    features: { teams: false, partners: false, forms: true },
    template: "course",
  },
  {
    kind: "volunteer",
    label: "Volunteer program",
    hint: "Volunteers, shifts and community partners",
    icon: HandHeart,
    color: "pink",
    terms: { participant: t("Volunteer", "Volunteers"), team: t("Team", "Teams"), staff: t("Coordinator", "Coordinators"), partner: t("Partner", "Partners") },
    features: { teams: true, partners: true, forms: true },
    template: "blank",
  },
  {
    kind: "other",
    label: "Something else",
    hint: "Start general and rename things yourself",
    icon: Shapes,
    color: "red",
    terms: DEFAULT_SETUP.terms,
    features: DEFAULT_SETUP.features,
    template: "blank",
  },
];

export function presetFor(kind: ProgramKind): Preset {
  return PRESETS.find((p) => p.kind === kind) ?? PRESETS[PRESETS.length - 1];
}

/** Other words people commonly use, offered as one-click suggestions. */
export const SUGGESTIONS: Record<keyof Terms, Term[]> = {
  participant: [t("Participant", "Participants"), t("Fellow", "Fellows"), t("Student", "Students"), t("Intern", "Interns"), t("Member", "Members")],
  team: [t("Team", "Teams"), t("Group", "Groups"), t("Squad", "Squads"), t("Pod", "Pods"), t("Project", "Projects")],
  staff: [t("Staff member", "Staff"), t("Mentor", "Mentors"), t("TA", "TAs"), t("Coach", "Coaches"), t("Coordinator", "Coordinators")],
  partner: [t("Partner", "Partners"), t("Client", "Clients"), t("Sponsor", "Sponsors"), t("Host organization", "Host organizations")],
};

/** 24-hour where the browser's own clock is, like most of Europe and Asia. */
export function browserTimeFormat(): TimeFormat {
  try {
    const cycle = new Intl.DateTimeFormat(undefined, { hour: "numeric" }).resolvedOptions().hourCycle;
    return cycle === "h23" || cycle === "h24" ? "24h" : "12h";
  } catch {
    return "12h";
  }
}

/**
 * A word for the middle of a sentence: "your fellows", but "your TAs".
 * Acronyms and names keep their capitals.
 */
export function lower(word: string): string {
  return /^[A-Z]{2}/.test(word) ? word : word.charAt(0).toLowerCase() + word.slice(1);
}

/** Fills in anything an older or partial setup leaves out. */
export function withDefaults(setup?: Partial<Setup> | null): Setup {
  return {
    kind: setup?.kind ?? DEFAULT_SETUP.kind,
    terms: { ...DEFAULT_SETUP.terms, ...setup?.terms },
    features: { ...DEFAULT_SETUP.features, ...setup?.features },
    timeFormat: setup?.timeFormat ?? DEFAULT_SETUP.timeFormat,
  };
}

/** This organization's words and features. */
export function useWorkspace(): Setup {
  const setup = useCohort().data.organization?.setup;
  return useMemo(() => withDefaults(setup), [setup]);
}
