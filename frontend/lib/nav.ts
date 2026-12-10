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

export interface NavLink {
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
  { href: "/admin", label: "Today", icon: Sun, color: "blue" },
  {
    href: "/admin/participants",
    label: "People",
    icon: Users,
    color: "orange",
    stack: [
      { href: "/admin/participants", label: "Participants", icon: Users, color: "orange" },
      { href: "/admin/teams", label: "Teams", icon: UsersRound, color: "pink" },
      { href: "/admin/import", label: "Import", icon: Upload, color: "teal" },
    ],
  },
  { href: "/admin/events", label: "Calendar", icon: CalendarDays, color: "red" },
  // Deadlines are requirements with a due date, so they live here too.
  { href: "/admin/requirements", label: "Requirements", short: "Rules", icon: ClipboardCheck, color: "green" },
  { href: "/admin/partners", label: "Partners", icon: Handshake, color: "indigo" },
  { href: "/admin/profile", label: "Profile", icon: CircleUserRound, color: "purple" },
];

/** The dock. Records are left out of it for now; search still finds them. */
export function dockItems(): DockItem[] {
  return DOCK_ITEMS;
}

/** Every page search can jump to: the dock's pages, then each kind of record. */
export function navLinks(recordTypes: RecordType[]): NavLink[] {
  return [
    ...DOCK_ITEMS.flatMap((item) => item.stack ?? [item]),
    ...recordTypes.map((t) => ({
      href: `/admin/records/${t.id}`,
      label: t.name,
      icon: Rows3,
    })),
    { href: "/admin/customize", label: "Customize", icon: Settings2 },
    { href: "/admin/settings", label: "Program settings", icon: SlidersHorizontal },
  ];
}
