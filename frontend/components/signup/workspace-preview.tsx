"use client";

// A small picture of the workspace someone is setting up at sign-up. It uses
// the real dock (lib/nav.ts) and their words, so what it shows is what they get.

import { Search } from "lucide-react";
import { IOS } from "@/lib/ios-colors";
import { dockItems } from "@/lib/nav";
import { cn } from "@/lib/utils";
import { lower, type Setup } from "@/lib/workspace";

const PEOPLE = [
  { name: "Maya Lindgren", group: "Harbor", status: "On track", dot: undefined },
  { name: "Theo Okonkwo", group: "Lantern", status: "At risk", dot: IOS.orange },
  { name: "Lucia Ferrante", group: "Harbor", status: "On track", dot: undefined },
  { name: "Jonah Reyes", group: "Compass", status: "Can't meet", dot: IOS.red },
];

export function WorkspacePreview({
  setup,
  accent,
  programName,
  personName,
  starters,
}: {
  setup: Setup;
  accent: string;
  programName: string;
  personName: string;
  starters: string[];
}) {
  const { terms, features, timeFormat } = setup;
  const dock = dockItems(setup);
  const first = personName.trim().split(/\s+/)[0];
  const time = (h: number) =>
    timeFormat === "24h" ? `${String(h).padStart(2, "0")}:00` : `${h % 12 || 12}:00 ${h < 12 ? "AM" : "PM"}`;

  return (
    <div
      aria-hidden
      className="overflow-hidden rounded-3xl border bg-[var(--page)] shadow-[0_30px_80px_-30px_rgb(15_23_42/0.45)] select-none"
    >
      {/* Window bar */}
      <div className="flex items-center gap-1.5 border-b bg-background/80 px-4 py-2.5">
        <span className="size-2.5 rounded-full bg-[#ff5f57]" />
        <span className="size-2.5 rounded-full bg-[#febc2e]" />
        <span className="size-2.5 rounded-full bg-[#28c840]" />
        <span className="ml-3 truncate text-[11px] text-muted-foreground">{programName}</span>
      </div>

      <div className="relative space-y-3 p-5 pb-20">
        <div className="text-lg font-semibold tracking-tight">Hi{first ? `, ${first}` : ""}</div>

        <div className="grid grid-cols-5 gap-3">
          {/* People list */}
          <div className="col-span-3 space-y-2 rounded-2xl bg-card p-3.5 shadow-sm">
            <div className="flex items-baseline justify-between">
              <span className="text-xs font-semibold">{terms.participant.many}</span>
              <span className="text-[10px] text-muted-foreground">
                {PEOPLE.length} {lower(terms.participant.many)}
              </span>
            </div>
            <ul className="divide-y">
              {PEOPLE.map((p) => (
                <li key={p.name} className="flex items-center gap-2 py-1.5 text-[11px]">
                  <span
                    className="flex size-5 shrink-0 items-center justify-center rounded-full text-[8px] font-semibold text-white"
                    style={{ background: accent }}
                  >
                    {p.name
                      .split(" ")
                      .map((w) => w[0])
                      .join("")}
                  </span>
                  <span className="min-w-0 flex-1 truncate font-medium">{p.name}</span>
                  {features.teams && (
                    <span className="hidden truncate text-muted-foreground transition-opacity xl:inline">
                      {terms.team.one} {p.group}
                    </span>
                  )}
                  <span className="flex w-16 shrink-0 items-center justify-end gap-1 text-muted-foreground">
                    {p.dot && <span className="size-1.5 rounded-full" style={{ background: p.dot }} />}
                    {p.status}
                  </span>
                </li>
              ))}
            </ul>
          </div>

          <div className="col-span-2 space-y-3">
            {/* Coming up */}
            <div className="space-y-1.5 rounded-2xl bg-card p-3.5 shadow-sm">
              <span className="text-xs font-semibold">Coming up</span>
              {[
                { name: "Kickoff", h: 17 },
                { name: "Workshop 1", h: 14 },
              ].map((e) => (
                <div key={e.name} className="flex justify-between gap-2 text-[11px]">
                  <span className="truncate">{e.name}</span>
                  <span className="shrink-0 text-muted-foreground tabular-nums">{time(e.h)}</span>
                </div>
              ))}
            </div>
            {/* Requirements */}
            <div className="space-y-1.5 rounded-2xl bg-card p-3.5 shadow-sm">
              <span className="text-xs font-semibold">Requirements</span>
              {starters.length > 0 ? (
                starters.slice(0, 3).map((name) => (
                  <div key={name} className="flex items-center gap-1.5 text-[11px]">
                    <span className="size-1.5 shrink-0 rounded-full" style={{ background: IOS.green }} />
                    <span className="truncate">{name}</span>
                  </div>
                ))
              ) : (
                <p className="text-[11px] text-muted-foreground">You&apos;ll add your own.</p>
              )}
            </div>
          </div>
        </div>

        {features.teams && (
          <div className="rounded-2xl bg-card p-3.5 shadow-sm">
            <span className="text-xs font-semibold">Your {lower(terms.staff.many)}</span>
            <p className="mt-1 text-[11px] text-muted-foreground">
              Each looks after a few {lower(terms.team.many)}
              {features.partners ? ` and their ${lower(terms.partner.many)}` : ""}.
            </p>
          </div>
        )}

        {/* Dock */}
        <div className="absolute inset-x-0 bottom-4 flex justify-center">
          <div className="flex items-end gap-0.5 rounded-full border bg-background/90 p-1 shadow-lg backdrop-blur">
            {dock.map((item, i) => {
              const Icon = item.icon;
              const color = item.color ? IOS[item.color] : accent;
              return (
                <span
                  key={item.key}
                  className={cn(
                    "animate-in fade-in zoom-in-75 flex flex-col items-center gap-0.5 rounded-full px-2.5 py-1 text-[9px] font-medium duration-300",
                    i === 0 ? "text-white" : "text-muted-foreground",
                  )}
                  style={i === 0 ? { background: color } : undefined}
                >
                  <Icon className="size-3.5" style={i === 0 ? undefined : { color }} />
                  {item.label}
                </span>
              );
            })}
            <span className="mx-0.5 mb-1 h-5 w-px self-end bg-border" />
            <span className="flex flex-col items-center gap-0.5 rounded-full px-2.5 py-1 text-[9px] font-medium text-muted-foreground">
              <Search className="size-3.5" />
              Search
            </span>
          </div>
        </div>
      </div>

      {/* What sits inside the People folder, so renamed and hidden pages show. */}
      <div className="flex flex-wrap items-center justify-center gap-1.5 border-t bg-background/70 px-4 py-2.5 text-[10px] text-muted-foreground">
        <span>In People:</span>
        {dock
          .find((d) => d.key === "people")
          ?.stack?.map((l) => (
            <span key={l.key} className="rounded-full bg-muted px-2 py-0.5 font-medium text-foreground">
              {l.label}
            </span>
          ))}
      </div>
    </div>
  );
}
