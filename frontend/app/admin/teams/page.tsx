"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useState } from "react";
import { Plus, Upload, UsersRound } from "lucide-react";
import { Button, buttonVariants } from "@/components/ui/button";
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
import { EmptyState } from "@/components/empty-state";
import { Card, CardContent } from "@/components/ui/card";
import { NativeSelect } from "@/components/native-select";
import { PageHeader } from "@/components/page-header";
import { StatusBadge } from "@/components/status-badge";
import { useWorkspace } from "@/lib/workspace";
import { useCohort, usePeopleIndex } from "@/lib/store";
import { activeMembers } from "@/lib/requirements";
import { initials } from "@/lib/format";
import { staffName, UNASSIGNED } from "@/lib/staff";
import { useUrlParam } from "@/lib/url-param";
import { cn } from "@/lib/utils";
import type { Status } from "@/lib/types";

const FILTERS: { value: "all" | Status; label: string }[] = [
  { value: "all", label: "All" },
  { value: "late", label: "Late" },
  { value: "at_risk", label: "At risk" },
  { value: "on_track", label: "On track" },
];

export default function TeamsPage() {
  const { data, teamStatuses, participantStatuses } = useCohort();
  const { terms } = useWorkspace();
  const [creating, setCreating] = useState(false);
  const { personFor, projectById, partnerById } = usePeopleIndex();
  const [filter, setFilter] =
    useState<(typeof FILTERS)[number]["value"]>("all");
  const [owner, setOwner] = useState("all");

  useUrlParam(
    "status",
    useCallback((value) => {
      const found = FILTERS.find((f) => f.value === value);
      if (found) setFilter(found.value);
    }, []),
  );
  useUrlParam("owner", setOwner);

  const shown = data.teams.filter((team) => {
    if (
      owner === "none"
        ? team.ownerId
        : owner !== "all" && team.ownerId !== owner
    )
      return false;
    const s = teamStatuses.get(team.id)?.status;
    if (filter === "all") return true;
    return filter === "on_track"
      ? s === "on_track" || s === "met"
      : s === filter;
  });

  return (
    <>
      <PageHeader
        title={terms.team.many}
        actions={
          <>
            <Link href="/admin/import?kind=teams" className={buttonVariants({ variant: "outline" })}>
              <Upload /> Import
            </Link>
            <Button onClick={() => setCreating(true)}>
              <Plus /> New team
            </Button>
          </>
        }
      />
      <NewTeamDialog open={creating} onOpenChange={setCreating} />
      {data.teams.length === 0 ? (
        <EmptyState
          icon={UsersRound}
          title="No teams yet"
          actions={
            <>
              <Link href="/admin/import?kind=teams" className={buttonVariants({ variant: "outline" })}>
                <Upload />
                Import {terms.team.many.toLowerCase()}
              </Link>
              <Button onClick={() => setCreating(true)}>
                <Plus /> New team
              </Button>
            </>
          }
        >
          Make a team here, then add people to it from the team&apos;s page. Or import a
          spreadsheet with a Team column to make teams and fill them in one go.
        </EmptyState>
      ) : (
      <>
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="flex gap-1 rounded-lg bg-muted p-0.5">
          {FILTERS.map((f) => (
            <button
              key={f.value}
              onClick={() => setFilter(f.value)}
              className={cn(
                "rounded-md px-2.5 py-1 text-xs font-medium",
                filter === f.value
                  ? "bg-background shadow-sm"
                  : "text-muted-foreground hover:text-foreground",
              )}
            >
              {f.label}
            </button>
          ))}
        </div>
        <NativeSelect
          aria-label="Assigned to"
          value={owner}
          onChange={(e) => setOwner(e.target.value)}
        >
          <option value="all">Anyone</option>
          <option value="none">{UNASSIGNED}</option>
          {data.staff.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </NativeSelect>
      </div>
      {shown.length === 0 && (
        <p className="py-8 text-center text-sm text-muted-foreground">
          No teams match these filters.
        </p>
      )}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {shown.map((team) => {
          const status = teamStatuses.get(team.id)!;
          const members = activeMembers(data, team.id);
          const project = team.projectId
            ? projectById.get(team.projectId)
            : undefined;
          return (
            <Link key={team.id} href={`/admin/teams/${team.id}`}>
              <Card className="h-full transition-shadow hover:shadow-md">
                <CardContent className="flex h-full flex-col gap-3">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="font-semibold">Team {team.name}</div>
                      <div className="text-xs text-muted-foreground">
                        {project ? project.title : "No project assigned"}
                      </div>
                    </div>
                    <StatusBadge status={status.status} overall />
                  </div>
                  <div className="text-xs text-muted-foreground">
                    {project?.partnerId &&
                      `${partnerById.get(project.partnerId)?.name} · `}
                    {staffName(data, team.ownerId)}
                  </div>
                  <div className="flex flex-wrap gap-1">
                    {members.map((m) => {
                      const s = participantStatuses.get(m.id)?.status;
                      const ring =
                        s === "late" || s === "cant_meet"
                          ? "ring-bad"
                          : s === "at_risk"
                            ? "ring-warn"
                            : "ring-background";
                      return (
                        <div
                          key={m.id}
                          title={personFor(m.id)?.name}
                          className={`flex size-8 items-center justify-center rounded-full bg-ocean-100 text-[10px] font-medium text-ocean-800 ring-2 ${ring}`}
                        >
                          {initials(personFor(m.id)?.name ?? "?")}
                        </div>
                      );
                    })}
                  </div>
                  {status.flags.length > 0 && (
                    <ul className="mt-auto space-y-0.5 border-t pt-2">
                      {status.flags.map((flag) => (
                        <li key={flag} className="text-xs text-foreground">
                          {flag}
                        </li>
                      ))}
                    </ul>
                  )}
                </CardContent>
              </Card>
            </Link>
          );
        })}
      </div>
      </>
      )}
    </>
  );
}

/** Makes an empty team and opens it, so people can be added straight away. */
function NewTeamDialog({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const { data, addTeam } = useCohort();
  const router = useRouter();
  const [name, setName] = useState("");
  const [error, setError] = useState<string>();

  function close(next: boolean) {
    if (!next) {
      setName("");
      setError(undefined);
    }
    onOpenChange(next);
  }

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = name.trim();
    if (!trimmed) return setError("Enter a team name.");
    if (data.teams.some((t) => t.name.toLowerCase() === trimmed.toLowerCase())) {
      return setError("There's already a team with this name.");
    }
    const id = addTeam(trimmed);
    close(false);
    router.push(`/admin/teams/${id}`);
  }

  return (
    <Dialog open={open} onOpenChange={close}>
      <DialogContent className="sm:max-w-md">
        <form onSubmit={submit} className="space-y-4">
          <DialogHeader>
            <DialogTitle>New team</DialogTitle>
            <DialogDescription>
              After creating it, choose Change members on the team&apos;s page to add people.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-1.5">
            <Label htmlFor="new-team-name">Team name</Label>
            <Input
              id="new-team-name"
              value={name}
              maxLength={200}
              onChange={(e) => setName(e.target.value)}
              placeholder="Otters"
              aria-describedby="new-team-hint"
              autoFocus
            />
            <p id="new-team-hint" className="text-xs text-muted-foreground">
              Just the name: it&apos;s shown as &ldquo;Team {name.trim() || "Otters"}&rdquo;.
            </p>
          </div>
          {error && (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          )}
          <DialogFooter>
            <Button type="submit">Create team</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
