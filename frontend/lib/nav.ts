import {
  CalendarDays,
  CircleUserRound,
  ClipboardCheck,
  Handshake,
  Rows3,
  Settings2,
  SlidersHorizontal,
  Sun,
  Upload,
  Users,
  UsersRound,
} from "lucide-react";
import type { IosColor } from "./ios-colors";
import type { RecordType } from "./types";
import type { Setup } from "./workspace";

export interface NavLink {
  /** Stays the same when the organization renames things, e.g. for the guided tour. */
  key: string;
  href: string;
  label: string;
  /** Shown in the dock on phones, where the full label won't fit. */
  short?: string;
  icon: typeof Sun;
  /** The section's colour, used in the dock and the tour. */
  color?: IosColor;
}

/** A dock item is a link, or a stack of links that fans out above it like a macOS dock folder. */
export type DockItem = NavLink & { stack?: NavLink[] };

/** The main sections, in dock order. */
const DOCK_ITEMS: DockItem[] = [
  { key: "today", href: "/admin", label: "Today", icon: Sun, color: "blue" },
  {
    key: "people",
    href: "/admin/participants",
    label: "People",
    icon: Users,
    color: "orange",
    stack: [
      { key: "participants", href: "/admin/participants", label: "Participants", icon: Users, color: "orange" },
      { key: "teams", href: "/admin/teams", label: "Teams", icon: UsersRound, color: "pink" },
      { key: "import", href: "/admin/import", label: "Import", icon: Upload, color: "teal" },
    ],
  },
  { key: "calendar", href: "/admin/events", label: "Calendar", icon: CalendarDays, color: "red" },
  // Deadlines are requirements with a due date, so they live here too.
  { key: "requirements", href: "/admin/requirements", label: "Requirements", short: "Rules", icon: ClipboardCheck, color: "green" },
  { key: "partners", href: "/admin/partners", label: "Partners", icon: Handshake, color: "indigo" },
  { key: "profile", href: "/admin/profile", label: "Profile", icon: CircleUserRound, color: "purple" },
];

/** Hides what the organization switched off and uses its words, like "Students". */
function forWorkspace(items: DockItem[], setup: Setup): DockItem[] {
  const { terms, features } = setup;
  const rename: Record<string, string> = {
    participants: terms.participant.many,
    teams: terms.team.many,
    partners: terms.partner.many,
  };
  const off = new Set([!features.teams && "teams", !features.partners && "partners"].filter(Boolean));
  const fit = (link: NavLink): NavLink => ({ ...link, label: rename[link.key] ?? link.label });
  return items
    .filter((item) => !off.has(item.key))
    .map((item) => ({ ...fit(item), stack: item.stack?.filter((l) => !off.has(l.key)).map(fit) }));
}

/** The dock. Records are left out of it for now; search still finds them. */
export function dockItems(setup: Setup): DockItem[] {
  return forWorkspace(DOCK_ITEMS, setup);
}

/** Every page search can jump to: the dock's pages, then each kind of record. */
export function navLinks(recordTypes: RecordType[], setup: Setup): NavLink[] {
  return [
    ...dockItems(setup).flatMap((item) => item.stack ?? [item]),
    ...recordTypes.map((t) => ({
      key: `records-${t.id}`,
      href: `/admin/records/${t.id}`,
      label: t.name,
      icon: Rows3,
    })),
    { key: "customize", href: "/admin/customize", label: "Customize", icon: Settings2 },
    { key: "settings", href: "/admin/settings", label: "Program settings", icon: SlidersHorizontal },
  ];
}
