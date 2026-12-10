"use client";

// Changing a team from its own page: its name, who's on it, or deleting it.

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Pencil, Search, Trash2, UserPlus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { activeMembers } from "@/lib/requirements";
import { useCohort, usePeopleIndex } from "@/lib/store";
import type { Team } from "@/lib/types";

export function RenameTeamButton({ team }: { team: Team }) {
  const { data, renameTeam } = useCohort();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState(team.name);
  const [error, setError] = useState<string>();

  function close(next: boolean) {
    if (next) setName(team.name);
    setError(undefined);
    setOpen(next);
  }

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = name.trim();
    if (!trimmed) return setError("Enter a team name.");
    const taken = data.teams.some((t) => t.id !== team.id && t.name.toLowerCase() === trimmed.toLowerCase());
    if (taken) return setError("There's already a team with this name.");
    if (trimmed !== team.name) renameTeam(team.id, trimmed);
    close(false);
  }

  return (
    <>
      <Button variant="outline" onClick={() => close(true)}>
        <Pencil /> Rename
      </Button>
      <Dialog open={open} onOpenChange={close}>
        <DialogContent className="sm:max-w-md">
          <form onSubmit={submit} className="space-y-4">
            <DialogHeader>
              <DialogTitle>Rename team</DialogTitle>
            </DialogHeader>
            <div className="space-y-1.5">
              <Label htmlFor="rename-team">Team name</Label>
              <Input
                id="rename-team"
                value={name}
                maxLength={200}
                onChange={(e) => setName(e.target.value)}
                aria-describedby="rename-team-hint"
                autoFocus
              />
              <p id="rename-team-hint" className="text-xs text-muted-foreground">
                Shown as &ldquo;Team {name.trim() || team.name}&rdquo;.
              </p>
            </div>
            {error && (
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
            )}
            <DialogFooter>
              <Button type="submit">Save</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </>
  );
}

/** A checklist of every active participant. Ticking someone on another team moves them here. */
export function ManageMembersButton({ team }: { team: Team }) {
  const { data, setTeamMembers } = useCohort();
  const { personFor, teamById } = usePeopleIndex();
  const [open, setOpen] = useState(false);
  const [chosen, setChosen] = useState<Set<string>>(new Set());
  const [query, setQuery] = useState("");

  const current = useMemo(() => activeMembers(data, team.id).map((e) => e.id), [data, team.id]);
  const teamOf = useMemo(() => {
    const map = new Map<string, string>();
    for (const m of data.memberships) if (!m.endDate) map.set(m.enrollmentId, m.teamId);
    return map;
  }, [data.memberships]);

  const people = data.enrollments
    .filter((e) => e.status === "active")
    .map((e) => ({ id: e.id, name: personFor(e.id)?.name ?? "Unknown", teamId: teamOf.get(e.id) }))
    // This team's members first, then people with no team, then everyone else.
    .sort((a, b) => rank(a.teamId) - rank(b.teamId) || a.name.localeCompare(b.name));
  function rank(teamId?: string) {
    return teamId === team.id ? 0 : teamId ? 2 : 1;
  }
  const q = query.trim().toLowerCase();
  const shown = q ? people.filter((p) => p.name.toLowerCase().includes(q)) : people;
  const moving = people.filter((p) => chosen.has(p.id) && p.teamId && p.teamId !== team.id).length;

  function close(next: boolean) {
    if (next) {
      setChosen(new Set(current));
      setQuery("");
    }
    setOpen(next);
  }

  function toggle(id: string) {
    setChosen((c) => {
      const next = new Set(c);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function save() {
    const same = chosen.size === current.length && current.every((id) => chosen.has(id));
    if (!same) setTeamMembers(team.id, [...chosen]);
    close(false);
  }

  return (
    <>
      <Button variant="outline" size="sm" onClick={() => close(true)}>
        <UserPlus /> Change members
      </Button>
      <Dialog open={open} onOpenChange={close}>
        <DialogContent className="sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>Members of Team {team.name}</DialogTitle>
            <DialogDescription>
              Tick who&apos;s on the team. Ticking someone from another team moves them here.
            </DialogDescription>
          </DialogHeader>
          <div className="relative">
            <Search className="absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search participants"
              aria-label="Search participants"
              className="pl-8"
            />
          </div>
          <ul className="max-h-[50vh] divide-y overflow-y-auto rounded-xl border">
            {shown.length === 0 && (
              <li className="px-3 py-6 text-center text-sm text-muted-foreground">
                {people.length === 0 ? "Add participants first." : "No one matches."}
              </li>
            )}
            {shown.map((p) => (
              <li key={p.id}>
                <label className="flex cursor-pointer items-center gap-3 px-3 py-2 hover:bg-muted/50">
                  <Checkbox checked={chosen.has(p.id)} onCheckedChange={() => toggle(p.id)} />
                  <span className="min-w-0 flex-1 truncate text-sm">{p.name}</span>
                  {p.teamId && p.teamId !== team.id && (
                    <span className="shrink-0 text-xs text-muted-foreground">
                      Team {teamById.get(p.teamId)?.name}
                    </span>
                  )}
                </label>
              </li>
            ))}
          </ul>
          <DialogFooter className="items-center sm:justify-between">
            <span className="text-xs text-muted-foreground">
              {chosen.size} {chosen.size === 1 ? "member" : "members"}
              {moving > 0 && `, ${moving} moving from another team`}
            </span>
            <Button onClick={save}>Save members</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

export function DeleteTeamButton({ team }: { team: Team }) {
  const { data, deleteTeam } = useCohort();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const members = activeMembers(data, team.id).length;
  const notes = data.notes.filter((n) => n.subjectType === "team" && n.subjectId === team.id).length;

  function confirm() {
    setOpen(false);
    router.push("/admin/teams");
    deleteTeam(team.id);
  }

  return (
    <>
      <Button variant="destructive" onClick={() => setOpen(true)}>
        <Trash2 /> Delete
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Delete Team {team.name}?</DialogTitle>
            <DialogDescription>
              {members > 0
                ? `Its ${members} ${members === 1 ? "member stays" : "members stay"} in the program without a team. `
                : ""}
              Its team history{notes > 0 ? `, ${notes} ${notes === 1 ? "note" : "notes"}` : ""} and ticked
              requirements are deleted too. This can&apos;t be undone.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button variant="destructive" onClick={confirm}>
              Delete team
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
