"use client";

import { useCallback, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Handshake, Plus, Search, Upload } from "lucide-react";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { EmptyState } from "@/components/empty-state";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/native-select";
import { PageHeader } from "@/components/page-header";
import { PartnerPanel } from "@/components/partner-panel";
import { StatusBadge } from "@/components/status-badge";
import { formatDate } from "@/lib/format";
import { lastContact, partnerMembers, partnerStatus, partnersOf, STAGES, stageOf } from "@/lib/partners";
import { cn } from "@/lib/utils";
import { needsAttention } from "@/lib/requirements";
import { staffName, UNASSIGNED } from "@/lib/staff";
import { useWorkspace } from "@/lib/workspace";
import { useCohort } from "@/lib/store";
import { useUrlParam } from "@/lib/url-param";

export default function PartnersPage() {
  const { data, teamStatuses } = useCohort();
  const { terms } = useWorkspace();
  const one = terms.partner.one.toLowerCase();
  const [query, setQuery] = useState("");
  const [attentionOnly, setAttentionOnly] = useState(false);
  const [owner, setOwner] = useState("all");
  const [creating, setCreating] = useState(false);
  const [openId, setOpenId] = useState<string>();
  const closePanel = useCallback(() => setOpenId(undefined), []);

  useUrlParam("owner", setOwner);

  const partners = partnersOf(data);
  const flagged = partners.filter((p) =>
    needsAttention(partnerStatus(p, teamStatuses)),
  ).length;
  const q = query.trim().toLowerCase();
  const shown = partners.filter((p) => {
    if (attentionOnly && !needsAttention(partnerStatus(p, teamStatuses)))
      return false;
    if (owner === "none" ? p.ownerId : owner !== "all" && p.ownerId !== owner)
      return false;
    if (!q) return true;
    return [
      p.name,
      ...p.projects.map((x) => x.title),
      ...p.teams.map((t) => t.name),
    ].some((text) => text.toLowerCase().includes(q));
  });

  // With a partner open there's only room for the columns that identify it.
  const narrow = openId ? "xl:max-[110rem]:hidden" : undefined;

  return (
    // Narrows on wide screens when a partner opens, into the space beside the panel.
    <div
      className={cn(
        "transition-[max-width] duration-200 ease-out motion-reduce:transition-none",
        openId && "xl:max-w-[calc(100%-41.5rem)]",
      )}
    >
      <PageHeader
        title={terms.partner.many}
        actions={
          <>
            <Link href="/admin/import?kind=partners" className={buttonVariants({ variant: "outline" })}>
              <Upload /> Import
            </Link>
            <Button onClick={() => setCreating(true)}>
              <Plus /> New {one}
            </Button>
          </>
        }
      />

      {data.partners.length === 0 ? (
        <EmptyState
          icon={Handshake}
          title={`Add your first ${one}`}
          actions={
            <>
              <Link href="/admin/import?kind=partners" className={buttonVariants({ variant: "outline" })}>
                <Upload /> Import
              </Link>
              <Button onClick={() => setCreating(true)}>
                <Plus /> New {one}
              </Button>
            </>
          }
        >
          {terms.partner.many} are the organizations your {terms.team.many.toLowerCase()} work with. Add
          one, then link it to a project and choose who on your staff looks after it.
        </EmptyState>
      ) : (
      <>
      <div className="mb-5 flex flex-wrap items-center gap-x-4 gap-y-2">
        <div className="relative w-full sm:w-72">
          <Search className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search partners, projects or teams"
            className="pl-8"
          />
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
        <label className="flex items-center gap-2 text-sm text-muted-foreground">
          <input
            type="checkbox"
            checked={attentionOnly}
            onChange={(e) => setAttentionOnly(e.target.checked)}
          />
          Needs attention ({flagged})
        </label>
      </div>

      {shown.length === 0 ? (
        <p className="py-8 text-center text-sm text-muted-foreground">
          No partners match.
        </p>
      ) : (
        // A plain list for now; the layout will be redesigned later.
        <Card className="p-0">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[44rem] text-sm">
              <thead className="border-b">
                <tr className="text-left text-xs font-semibold">
                  <th className="px-4 py-2.5">{terms.partner.one}</th>
                  <th className="px-4 py-2.5">Stage</th>
                  <th className={cn("px-4 py-2.5", narrow)}>Project</th>
                  <th className="px-4 py-2.5">Team</th>
                  <th className={cn("px-4 py-2.5 text-right", narrow)}>Members</th>
                  <th className={cn("px-4 py-2.5", narrow)}>Last contact</th>
                  <th className={cn("px-4 py-2.5", narrow)}>Looked after by</th>
                  <th className="px-4 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {shown.map((partner) => {
                  const last = lastContact(data, partner);
                  return (
                  <tr
                    key={partner.id}
                    onClick={() => setOpenId(partner.id)}
                    className={cn(
                      "cursor-pointer hover:bg-muted/50",
                      openId === partner.id && "bg-muted",
                    )}
                  >
                    <td className="px-4 py-2.5">
                      <button
                        type="button"
                        className="text-left font-medium hover:underline"
                      >
                        {partner.name}
                      </button>
                    </td>
                    <td className="px-4 py-2.5 whitespace-nowrap">
                      {STAGES.find((x) => x.value === stageOf(partner))?.label}
                    </td>
                    <td className={cn("px-4 py-2.5", narrow)}>
                      {partner.projects.map((p) => p.title).join(", ") || "—"}
                    </td>
                    <td className="px-4 py-2.5">
                      {partner.teams.map((t) => t.name).join(", ") || "—"}
                    </td>
                    <td className={cn("px-4 py-2.5 text-right tabular-nums", narrow)}>
                      {partnerMembers(data, partner).length}
                    </td>
                    <td className={cn("px-4 py-2.5 whitespace-nowrap", narrow)}>
                      {last ? formatDate(last) : "—"}
                    </td>
                    <td className={cn("px-4 py-2.5", narrow)}>
                      {staffName(data, partner.ownerId)}
                    </td>
                    <td className="px-4 py-2.5">
                      <StatusBadge
                        status={partnerStatus(partner, teamStatuses)}
                        overall
                      />
                    </td>
                  </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      </>
      )}
      {openId && <PartnerPanel partnerId={openId} onClose={closePanel} />}
      <NewPartnerDialog open={creating} onOpenChange={setCreating} />
    </div>
  );
}

function NewPartnerDialog({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const router = useRouter();
  const { data, addPartner } = useCohort();
  const { terms } = useWorkspace();
  const one = terms.partner.one.toLowerCase();
  const [name, setName] = useState("");
  const [error, setError] = useState<string>();

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = name.trim();
    if (!trimmed) return setError("Enter a name.");
    if (
      data.partners.some((p) => p.name.toLowerCase() === trimmed.toLowerCase())
    ) {
      return setError(`There's already a ${one} with this name.`);
    }
    router.push(`/admin/partners/${addPartner({ name: trimmed })}`);
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <form onSubmit={submit} className="space-y-4">
          <DialogHeader>
            <DialogTitle>New {one}</DialogTitle>
          </DialogHeader>
          <div className="space-y-1.5">
            <Label htmlFor="new-partner-name">Organization name</Label>
            <Input
              id="new-partner-name"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </div>
          {error && <p className="text-sm text-destructive">{error}</p>}
          <DialogFooter>
            <Button type="submit">Create {one}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
