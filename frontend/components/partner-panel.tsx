"use client";

import { useEffect, useRef } from "react";
import Link from "next/link";
import { Maximize2, X } from "lucide-react";
import { Notes } from "@/components/notes";
import { OwnerSelect } from "@/components/owner-select";
import {
  AboutCard,
  ContactsCard,
  PartnerEventsCard,
  ProjectsCard,
  RelationshipCard,
  TeamCard,
} from "@/components/partner-sections";
import { StatusBadge } from "@/components/status-badge";
import { Timeline } from "@/components/timeline";
import { partnerById, partnerMembers, partnerStatus } from "@/lib/partners";
import { useWorkspace } from "@/lib/workspace";
import { useCohort } from "@/lib/store";
import { partnerTimeline } from "@/lib/timeline";

const iconButton =
  "flex size-8 items-center justify-center rounded-md text-muted-foreground hover:bg-accent hover:text-accent-foreground";

/**
 * A partner beside the list, like a participant's profile on theirs: where the
 * relationship stands, who to talk to, their teams, notes and history.
 */
export function PartnerPanel({ partnerId, onClose }: { partnerId: string; onClose: () => void }) {
  const { data, teamStatuses, updatePartner } = useCohort();
  const { terms } = useWorkspace();
  const panel = useRef<HTMLElement>(null);
  const partner = partnerById(data, partnerId);

  useEffect(() => {
    panel.current?.focus({ preventScroll: true });
  }, [partnerId]);

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if (e.key !== "Escape") return;
      const target = e.target as HTMLElement;
      if (target.closest("input, textarea, select") || document.querySelector('[role="dialog"]')) return;
      onClose();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  if (!partner) return null;
  const members = partnerMembers(data, partner).length;

  return (
    <aside
      ref={panel}
      tabIndex={-1}
      aria-label={partner.name}
      className="fixed inset-y-0 right-0 z-50 flex w-full flex-col border-l bg-background shadow-xl outline-none duration-200 animate-in slide-in-from-right motion-reduce:animate-none sm:w-[min(40rem,calc(100vw-4rem))]"
    >
      <header className="flex items-start justify-between gap-3 border-b px-4 py-3">
        <div className="min-w-0">
          <h2 className="flex flex-wrap items-center gap-x-3 text-lg font-semibold">
            {partner.name}
            <StatusBadge status={partnerStatus(partner, teamStatuses)} overall />
          </h2>
          <p className="text-sm text-muted-foreground">
            {[
              ...partner.projects.map((p) => p.title),
              `${partner.teams.length} team${partner.teams.length === 1 ? "" : "s"}`,
              `${members} member${members === 1 ? "" : "s"}`,
            ].join(" · ")}
          </p>
        </div>
        <div className="flex shrink-0 gap-1">
          <Link
            href={`/admin/partners/${partnerId}`}
            aria-label="Expand to full page"
            title="Expand to full page"
            className={iconButton}
          >
            <Maximize2 className="size-4" />
          </Link>
          <button type="button" onClick={onClose} aria-label="Close" title="Close" className={iconButton}>
            <X className="size-4" />
          </button>
        </div>
      </header>
      <div key={partnerId} className="flex-1 space-y-4 overflow-y-auto p-4">
        <label className="flex items-center gap-2 text-sm text-muted-foreground">
          Assigned to
          <OwnerSelect value={partner.ownerId} onChange={(ownerId) => updatePartner(partnerId, { ownerId })} />
        </label>
        <RelationshipCard partner={partner} />
        <AboutCard partner={partner} />
        <ContactsCard partner={partner} />
        <ProjectsCard partner={partner} />
        {partner.teams.map((team) => (
          <TeamCard key={team.id} team={team} />
        ))}
        <PartnerEventsCard partnerId={partnerId} />
        <Notes subjectType="partner" subjectId={partnerId} />
        <Timeline entries={partnerTimeline(data, partner, terms.team.one)} />
      </div>
    </aside>
  );
}
