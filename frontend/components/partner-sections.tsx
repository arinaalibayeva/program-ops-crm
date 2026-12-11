"use client";

// The pieces of a partner's page, shared by the full page and the side panel
// on the partners list.

import { useState } from "react";
import Link from "next/link";
import { ExternalLink, Mail, Plus, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/native-select";
import { StatusBadge } from "@/components/status-badge";
import { formatEventTime } from "@/lib/events";
import { formatDate } from "@/lib/format";
import {
  lastContact,
  nextMeeting,
  partnerEvents,
  partnerIssues,
  STAGE_CHECKLIST,
  STAGES,
  stageOf,
  type PartnerSummary,
} from "@/lib/partners";
import { cn } from "@/lib/utils";
import { activeMembers } from "@/lib/requirements";
import { useCohort, usePeopleIndex } from "@/lib/store";
import type { Team } from "@/lib/types";
import { useWorkspace } from "@/lib/workspace";

/** What they do and their website, when either is set. */
export function AboutCard({ partner }: { partner: PartnerSummary }) {
  if (!partner.website && !partner.description) return null;
  return (
    <Card>
      <CardContent className="space-y-2 text-sm">
        {partner.description && (
          <p className="whitespace-pre-wrap">{partner.description}</p>
        )}
        {/* Only link http(s) so a pasted "javascript:" value can't run. */}
        {partner.website && /^https?:\/\//i.test(partner.website) && (
          <a
            href={partner.website}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 underline underline-offset-2"
          >
            {partner.website}
            <ExternalLink className="size-3 shrink-0" />
          </a>
        )}
      </CardContent>
    </Card>
  );
}

/** This partner's events, and partner sessions for everyone. */
export function PartnerEventsCard({ partnerId }: { partnerId: string }) {
  const { data } = useCohort();
  const { terms } = useWorkspace();
  const events = partnerEvents(data, partnerId);
  if (events.length === 0) return null;
  return (
    <Card>
      <CardHeader>
        <CardTitle>{terms.partner.one} events</CardTitle>
      </CardHeader>
      <CardContent>
        <ul className="space-y-3">
          {events.map((e) => (
            <li key={e.id}>
              <Link
                href={`/admin/events/${e.id}`}
                className="group block text-sm"
              >
                <div className="font-medium group-hover:underline">
                  {e.title}
                </div>
                <div className="text-muted-foreground">
                  {[
                    formatDate(e.date, { weekday: true }),
                    formatEventTime(e),
                    !e.partnerId && "All partners",
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </div>
              </Link>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}

export function ContactsCard({ partner }: { partner: PartnerSummary }) {
  const { addContact, deleteContact } = useCohort();
  const [adding, setAdding] = useState(false);
  const [name, setName] = useState("");
  const [title, setTitle] = useState("");
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string>();

  function close() {
    setAdding(false);
    setName("");
    setTitle("");
    setEmail("");
    setError(undefined);
  }

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) return setError("Enter their name.");
    if (email.trim() && !/^\S+@\S+\.\S+$/.test(email.trim()))
      return setError("Enter a valid email.");
    addContact(partner.id, {
      name: name.trim(),
      title: title.trim() || undefined,
      email: email.trim() || undefined,
    });
    close();
  }

  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between">
        <CardTitle>Contacts</CardTitle>
        {!adding && (
          <Button variant="ghost" size="sm" onClick={() => setAdding(true)}>
            <Plus /> Add
          </Button>
        )}
      </CardHeader>
      <CardContent className="space-y-3">
        {partner.contacts.length === 0 && !adding && (
          <p className="text-sm text-muted-foreground">No contacts yet.</p>
        )}
        <ul className="space-y-3">
          {partner.contacts.map((c) => (
            <li
              key={c.id}
              className="group flex items-start justify-between gap-2 text-sm"
            >
              <div className="min-w-0">
                <div className="font-medium">{c.name}</div>
                {c.title && (
                  <div className="text-xs text-muted-foreground">{c.title}</div>
                )}
                {c.email && (
                  <a
                    href={`mailto:${c.email}`}
                    className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
                  >
                    <Mail className="size-3" /> {c.email}
                  </a>
                )}
              </div>
              <button
                type="button"
                aria-label={`Remove ${c.name}`}
                onClick={() => deleteContact(partner.id, c.id)}
                className="text-muted-foreground opacity-0 group-hover:opacity-100 hover:text-foreground focus-visible:opacity-100"
              >
                <X className="size-4" />
              </button>
            </li>
          ))}
        </ul>
        {adding && (
          <form onSubmit={submit} className="space-y-2 border-t pt-3">
            <Input
              aria-label="Name"
              placeholder="Name"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
            <Input
              aria-label="Role"
              placeholder="Role"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
            <Input
              aria-label="Email"
              placeholder="Email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
            {error && <p className="text-sm text-destructive">{error}</p>}
            <div className="flex justify-end gap-2">
              <Button type="button" size="sm" variant="ghost" onClick={close}>
                Cancel
              </Button>
              <Button type="submit" size="sm">
                Add contact
              </Button>
            </div>
          </form>
        )}
      </CardContent>
    </Card>
  );
}

export function ProjectsCard({ partner }: { partner: PartnerSummary }) {
  const { data, setProjectPartner } = useCohort();
  const free = data.projects.filter((p) => !p.partnerId);

  return (
    <Card>
      <CardHeader>
        <CardTitle>Projects</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {partner.projects.length === 0 && (
          <p className="text-sm text-muted-foreground">
            No projects this cohort.
          </p>
        )}
        <ul className="space-y-1.5">
          {partner.projects.map((p) => (
            <li
              key={p.id}
              className="group flex items-center justify-between gap-2 text-sm"
            >
              <span className="min-w-0">{p.title}</span>
              <button
                type="button"
                aria-label={`Unlink ${p.title}`}
                onClick={() => setProjectPartner(p.id, undefined)}
                className="text-muted-foreground opacity-0 group-hover:opacity-100 hover:text-foreground focus-visible:opacity-100"
              >
                <X className="size-4" />
              </button>
            </li>
          ))}
        </ul>
        {free.length > 0 && (
          <NativeSelect
            aria-label="Link a project"
            value=""
            onChange={(e) =>
              e.target.value && setProjectPartner(e.target.value, partner.id)
            }
            className="w-full"
          >
            <option value="">Link a project…</option>
            {free.map((p) => (
              <option key={p.id} value={p.id}>
                {p.title}
              </option>
            ))}
          </NativeSelect>
        )}
      </CardContent>
    </Card>
  );
}

export function TeamCard({ team }: { team: Team }) {
  const { data, teamStatuses } = useCohort();
  const { terms } = useWorkspace();
  const { personFor } = usePeopleIndex();
  const status = teamStatuses.get(team.id);

  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between gap-2">
        <CardTitle>
          <Link href={`/admin/teams/${team.id}`} className="hover:underline">
            {terms.team.one} {team.name}
          </Link>
        </CardTitle>
        {status && <StatusBadge status={status.status} overall />}
      </CardHeader>
      <CardContent className="px-0">
        <ul>
          {activeMembers(data, team.id).map((m) => (
            <li key={m.id}>
              <Link
                href={`/admin/participants/${m.id}`}
                className="block px-4 py-1.5 text-sm hover:bg-muted/50"
              >
                {personFor(m.id)?.name}
              </Link>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}

/**
 * The relationship itself: its stage and what's left for it, when you were
 * last in touch, the next meeting, and anything open with the partner. Team
 * problems stay on the teams' own pages; here each team is one line.
 */
export function RelationshipCard({ partner }: { partner: PartnerSummary }) {
  const { data, teamStatuses, updatePartner } = useCohort();
  const { terms } = useWorkspace();
  const stage = stageOf(partner);
  const items = STAGE_CHECKLIST[stage];
  const last = lastContact(data, partner);
  const next = nextMeeting(data, partner.id);
  const issues = partnerIssues(data, partner);
  const quiet = last ? Math.round((Date.parse(data.today) - Date.parse(last)) / 86400000) : undefined;

  return (
    <Card>
      <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
        <CardTitle>Relationship</CardTitle>
        <div role="radiogroup" aria-label="Stage" className="flex rounded-lg border p-0.5 text-sm">
          {STAGES.map((s) => (
            <button
              key={s.value}
              type="button"
              role="radio"
              aria-checked={stage === s.value}
              onClick={() => updatePartner(partner.id, { stage: s.value })}
              className={cn(
                "rounded-md px-2.5 py-0.5 text-muted-foreground",
                stage === s.value && "bg-muted font-medium text-foreground",
              )}
            >
              {s.label}
            </button>
          ))}
        </div>
      </CardHeader>
      <CardContent className="space-y-4 text-sm">
        <dl className="grid gap-3 sm:grid-cols-2">
          <div>
            <dt className="text-xs text-muted-foreground">Last contact</dt>
            <dd className={cn(quiet !== undefined && quiet > 14 && "font-medium text-warn-ink")}>
              {last ? `${formatDate(last)}${quiet ? ` · ${quiet} days ago` : " · today"}` : "None recorded"}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-muted-foreground">Next meeting</dt>
            <dd>
              {next ? (
                <Link href={`/admin/events/${next.id}`} className="hover:underline">
                  {next.title} · {formatDate(next.date)}
                </Link>
              ) : (
                "None booked"
              )}
            </dd>
          </div>
        </dl>
        <div>
          <div className="mb-1 text-xs text-muted-foreground">
            {STAGES.find((s) => s.value === stage)?.label} checklist
          </div>
          <ul className="space-y-1">
            {items.map((i) => (
              <li key={i.key}>
                <label className="flex items-center gap-2">
                  <Checkbox
                    checked={!!partner.checklist?.[i.key]}
                    onCheckedChange={(on) =>
                      updatePartner(partner.id, { checklist: { ...partner.checklist, [i.key]: on === true } })
                    }
                  />
                  {i.label}
                </label>
              </li>
            ))}
          </ul>
        </div>
        {issues.length > 0 && (
          <div>
            <div className="mb-1 text-xs text-muted-foreground">Open with the {terms.partner.one.toLowerCase()}</div>
            <ul className="list-disc space-y-0.5 pl-5">
              {issues.map((i) => (
                <li key={i}>{i}</li>
              ))}
            </ul>
          </div>
        )}
        {partner.teams.length > 0 && (
          <div>
            <div className="mb-1 text-xs text-muted-foreground">{terms.team.many} (their flags are on their pages)</div>
            <ul className="flex flex-wrap gap-x-4 gap-y-1">
              {partner.teams.map((t) => (
                <li key={t.id} className="inline-flex items-center gap-1.5">
                  <Link href={`/admin/teams/${t.id}`} className="hover:underline">
                    {terms.team.one} {t.name}
                  </Link>
                  <StatusBadge status={teamStatuses.get(t.id)?.status ?? "on_track"} overall />
                </li>
              ))}
            </ul>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
