"use client";

import { use, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Pencil } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Notes } from "@/components/notes";
import { OwnerSelect } from "@/components/owner-select";
import { PageHeader } from "@/components/page-header";
import {
  AboutCard,
  ContactsCard,
  PartnerEventsCard,
  ProjectsCard,
  RelationshipCard,
  TeamCard,
} from "@/components/partner-sections";
import { LinkedRecords, TrackedNumbers } from "@/components/records/related";
import { StatusBadge } from "@/components/status-badge";
import { Timeline } from "@/components/timeline";
import { partnerById, partnerMembers, partnerStatus, type PartnerSummary } from "@/lib/partners";
import { useWorkspace } from "@/lib/workspace";
import { useCohort } from "@/lib/store";
import { partnerTimeline } from "@/lib/timeline";

export default function PartnerPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const { data, teamStatuses, updatePartner } = useCohort();
  const { terms } = useWorkspace();
  const one = terms.partner.one.toLowerCase();
  const [editing, setEditing] = useState(false);
  const partner = partnerById(data, id);

  if (!partner)
    return <p className="text-muted-foreground">{terms.partner.one} not found.</p>;

  const members = partnerMembers(data, partner).length;

  return (
    <>
      <Link
        href="/admin/partners"
        className="mb-4 inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4" /> Partners
      </Link>
      <PageHeader
        title={
          <span className="flex items-center gap-3">
            {partner.name}
            <StatusBadge
              status={partnerStatus(partner, teamStatuses)}
              overall
            />
          </span>
        }
        detail={[
          ...partner.projects.map((p) => p.title),
          `${partner.teams.length} team${partner.teams.length === 1 ? "" : "s"}`,
          `${members} members`,
        ].join(" · ")}
        actions={
          <>
            <label className="flex items-center gap-2 text-sm text-muted-foreground">
              Assigned to
              <OwnerSelect
                value={partner.ownerId}
                onChange={(ownerId) => updatePartner(id, { ownerId })}
              />
            </label>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setEditing(true)}
            >
              <Pencil /> Edit {one}
            </Button>
          </>
        }
      />

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <RelationshipCard partner={partner} />
          <AboutCard partner={partner} />
          {partner.teams.map((team) => (
            <LinkedRecords key={team.id} target="team" id={team.id} />
          ))}
          {partner.teams.length === 0 && (
            <p className="text-sm text-muted-foreground">
              No {terms.team.one.toLowerCase()} is on this project yet.
            </p>
          )}
          <Notes subjectType="partner" subjectId={partner.id} />
        </div>

        <div className="space-y-6">
          <ContactsCard partner={partner} />
          <ProjectsCard partner={partner} />
          {partner.teams.map((team) => (
            <TeamCard key={team.id} team={team} />
          ))}
          {partner.teams.map((team) => (
            <TrackedNumbers key={team.id} on="team" id={team.id} />
          ))}
          <PartnerEventsCard partnerId={partner.id} />
          <Timeline entries={partnerTimeline(data, partner, terms.team.one)} />
        </div>
      </div>

      <EditPartnerDialog
        key={String(editing)}
        partner={partner}
        open={editing}
        onOpenChange={setEditing}
      />
    </>
  );
}

function EditPartnerDialog({
  partner,
  open,
  onOpenChange,
}: {
  partner: PartnerSummary;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const { updatePartner } = useCohort();
  const one = useWorkspace().terms.partner.one.toLowerCase();
  const [name, setName] = useState(partner.name);
  const [website, setWebsite] = useState(partner.website ?? "");
  const [description, setDescription] = useState(partner.description ?? "");
  const [error, setError] = useState<string>();

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const url = website.trim();
    if (!name.trim()) return setError("Enter a name.");
    if (url && !/^https?:\/\/\S+$/i.test(url))
      return setError("Websites must start with http:// or https://.");
    updatePartner(partner.id, {
      name: name.trim(),
      website: url || undefined,
      description: description.trim() || undefined,
    });
    onOpenChange(false);
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <form onSubmit={submit} className="space-y-4">
          <DialogHeader>
            <DialogTitle>Edit {one}</DialogTitle>
          </DialogHeader>
          <div className="space-y-1.5">
            <Label htmlFor="partner-name">Name</Label>
            <Input
              id="partner-name"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="partner-website">Website</Label>
            <Input
              id="partner-website"
              value={website}
              onChange={(e) => setWebsite(e.target.value)}
              placeholder="https://example.org"
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="partner-description">About</Label>
            <textarea
              id="partner-description"
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="What they do and how they work with the program"
              className="w-full rounded-lg border border-input bg-transparent px-2.5 py-2 text-sm outline-none placeholder:text-placeholder focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
            />
          </div>
          {error && <p className="text-sm text-destructive">{error}</p>}
          <DialogFooter>
            <Button type="submit">Save {one}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
