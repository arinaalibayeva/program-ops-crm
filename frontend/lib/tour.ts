// The guided tour a new organization sees after signing up. Each step points
// at an element tagged with data-tour="…", on the page given by `path`.
// Steps with `action: "click"` wait for the person to click the highlighted
// thing themselves, which is how the tour moves between pages.

import {
  CalendarDays,
  CircleUserRound,
  ClipboardCheck,
  KeyRound,
  ListChecks,
  PanelBottom,
  PartyPopper,
  Plus,
  Search,
  Sparkles,
  Users,
  type LucideIcon,
} from "lucide-react";

import { IOS, type IosColor } from "./ios-colors";

/** Each step wears a section's colour, matching the dock. */
export const TOUR_COLORS = IOS;

export type TourColor = IosColor;

export interface TourStep {
  id: string;
  /** The page the step is on. The tour goes there if it isn't already. */
  path?: string;
  /** The data-tour name of what to highlight. None: a card in the middle of the screen. */
  target?: string;
  title: string;
  body: string;
  /** Wait for a click on the target instead of a Next button. */
  action?: "click";
  color: TourColor;
  icon: LucideIcon;
}

export const TOUR_STEPS: TourStep[] = [
  {
    id: "welcome",
    color: "blue",
    icon: Sparkles,
    path: "/admin",
    title: "Welcome to your program",
    body: "Here's a quick look around. It takes about a minute, and you can skip it any time.",
  },
  {
    id: "checklist",
    color: "green",
    icon: ListChecks,
    path: "/admin",
    target: "get-started",
    title: "Your setup checklist",
    body: "These steps tick themselves off as you go. Let's visit each place now.",
  },
  {
    id: "dock",
    color: "indigo",
    icon: PanelBottom,
    target: "dock",
    title: "This is your dock",
    body: "Every part of the app is one click away, on every page.",
  },
  {
    id: "people",
    color: "orange",
    icon: Users,
    target: "dock-people",
    action: "click",
    title: "Start with your people",
    body: "Click People to open it.",
  },
  {
    id: "participants",
    color: "orange",
    icon: Users,
    target: "dock-participants",
    action: "click",
    title: "Participants, teams and imports",
    body: "Everything about people lives here. Click Participants.",
  },
  {
    id: "add-participant",
    color: "orange",
    icon: Plus,
    path: "/admin/participants",
    target: "add-participant",
    title: "Add your participants",
    body: "Add people one at a time here, or import a spreadsheet with everyone and their teams.",
  },
  {
    id: "calendar",
    color: "red",
    icon: CalendarDays,
    target: "dock-calendar",
    action: "click",
    title: "Next, the calendar",
    body: "Click Calendar.",
  },
  {
    id: "new-event",
    color: "red",
    icon: CalendarDays,
    path: "/admin/events",
    target: "new-event",
    title: "Schedule events",
    body: "Workshops, meetings and deadlines. Each event gets a check-in link participants open on their phone.",
  },
  {
    id: "requirements",
    color: "green",
    icon: ClipboardCheck,
    target: "dock-requirements",
    action: "click",
    title: "Then, your rules",
    body: "Click Requirements.",
  },
  {
    id: "new-requirement",
    color: "green",
    icon: ClipboardCheck,
    path: "/admin/requirements",
    target: "new-requirement",
    title: "Decide what on track means",
    body: "Like attending 3 workshops or handing in a brief. The app flags anyone falling behind, before it's too late.",
  },
  {
    id: "profile",
    color: "purple",
    icon: CircleUserRound,
    target: "dock-profile",
    action: "click",
    title: "Almost done",
    body: "Click Profile.",
  },
  {
    id: "team-access",
    color: "purple",
    icon: KeyRound,
    path: "/admin/profile",
    target: "team-access",
    title: "Bring your team",
    body: "Invite staff from Team access, so each of them can look after their own teams.",
  },
  {
    id: "search",
    color: "teal",
    icon: Search,
    target: "dock-search",
    title: "Find anything",
    body: "Press ⌘K from any page to jump to a person, team or page.",
  },
  {
    id: "done",
    color: "pink",
    icon: PartyPopper,
    path: "/admin",
    title: "You're all set",
    body: "Start by adding your participants. You can take this tour again from search.",
  },
];
