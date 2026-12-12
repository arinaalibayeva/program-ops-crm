"use client";

import { use, useCallback, useEffect, useState } from "react";
import { Check, Clock, MapPin } from "lucide-react";
import { NativeSelect } from "@/components/native-select";
import { StatusBadge } from "@/components/status-badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api } from "@/lib/api";
import { formatEventTime } from "@/lib/events";
import { formatDate } from "@/lib/format";
import { needsAttention } from "@/lib/requirements";
import { relativeDay } from "@/lib/requirement-insights";
import { cn } from "@/lib/utils";
import type { Flag, Status, Submission } from "@/lib/types";
import type { Terms } from "@/lib/workspace";

interface Deadline {
  requirementId: string;
  name: string;
  description?: string;
  due?: string;
  status: Status;
  reason: string;
  nextStep?: string;
  canSubmit: boolean;
  submitted?: Submission;
}

interface PersonalEvent {
  id: string;
  title: string;
  category: string;
  date: string;
  endDate?: string;
  startTime?: string;
  endTime?: string;
  location?: string;
  isRequired: boolean;
  canCheckIn: boolean;
  checkedIn: boolean;
}

interface Page {
  kind: "participant" | "team";
  name: string;
  program: string;
  organization: string;
  terms: Terms;
  today: string;
  team?: string;
  members: string[];
  status: Status;
  issues: Flag[];
  deadlines: Deadline[];
  events: PersonalEvent[];
  /** A newer cohort has replaced this one: only for looking back. */
  ended?: boolean;
}

export default function PersonalPage({ params }: { params: Promise<{ token: string }> }) {
  const { token } = use(params);
  const [page, setPage] = useState<Page | null>();

  const load = useCallback(() => {
    api<Page>(`/p/${token}`)
      .then(setPage)
      .catch(() => setPage(null));
  }, [token]);
  useEffect(load, [load]);

  if (page === undefined) return <Shell>{null}</Shell>;
  if (page === null) {
    return (
      <Shell>
        <h1 className="text-2xl font-bold tracking-tight">This link doesn&apos;t work</h1>
        <p className="mt-2 text-muted-foreground">
          It may have been copied wrong, or it&apos;s been replaced. Ask the program team for your link.
        </p>
      </Shell>
    );
  }

  const open = page.deadlines.filter((d) => d.status !== "met" && d.status !== "excused");
  const done = page.deadlines.filter((d) => d.status === "met" || d.status === "excused");

  return (
    <Shell subtitle={[page.organization, page.program].filter(Boolean).join(" · ")}>
      <header className="space-y-1">
        <h1 className="text-3xl font-bold tracking-tight">
          {page.kind === "team" ? `${page.terms.team.one} ${page.name}` : `Hi, ${page.name.split(" ")[0]}`}
        </h1>
        <p className="text-sm text-muted-foreground">
          {page.kind === "team"
            ? page.members.join(", ")
            : page.team && `${page.terms.team.one} ${page.team}`}
        </p>
      </header>

      {page.ended && (
        <p className="rounded-xl bg-muted px-4 py-3 text-sm">
          {page.program || "This program"} has ended. You can still look back here, but there&apos;s nothing more to
          hand in or check in to.
        </p>
      )}

      <Card className="gap-2 rounded-2xl px-5">
        <div className="flex items-center justify-between gap-2">
          <h2 className="font-semibold">How it&apos;s going</h2>
          <StatusBadge status={page.status} overall />
        </div>
        {page.issues.length === 0 ? (
          <p className="text-sm text-good-ink">✓ Nothing needs your attention right now.</p>
        ) : (
          <ul className="space-y-2">
            {page.issues.map((f) => (
              <li key={f.reason} className="rounded-xl bg-muted px-3 py-2 text-sm">
                <div className="flex items-baseline justify-between gap-2">
                  <span className="font-medium">{f.reason}</span>
                  <StatusBadge status={f.status} />
                </div>
                <div className="text-[13px] text-muted-foreground">What to do: {f.nextStep}</div>
              </li>
            ))}
          </ul>
        )}
      </Card>

      {page.events.length > 0 && (
        <Card className="gap-2 rounded-2xl px-5">
          <h2 className="font-semibold">Coming up</h2>
          <ul className="divide-y border-t">
            {page.events.map((e) => (
              <EventRow key={e.id} event={e} today={page.today} token={token} onChange={load} />
            ))}
          </ul>
        </Card>
      )}

      <Card className="gap-2 rounded-2xl px-5">
        <h2 className="font-semibold">To hand in</h2>
        {open.length === 0 ? (
          <p className="text-sm text-muted-foreground">Nothing due.</p>
        ) : (
          <ul className="space-y-3">
            {open.map((d) => (
              <DeadlineRow key={d.requirementId} deadline={d} page={page} token={token} onDone={setPage} />
            ))}
          </ul>
        )}
        {done.length > 0 && (
          <>
            <h3 className="pt-2 text-[11px] font-semibold tracking-wide text-muted-foreground uppercase">Done</h3>
            <ul className="divide-y border-t text-sm">
              {done.map((d) => (
                <li key={d.requirementId} className="flex items-baseline justify-between gap-3 py-2">
                  <span>
                    <span className="font-medium">{d.name}</span>
                    <span className="block text-xs text-muted-foreground">{d.reason}</span>
                  </span>
                  {d.submitted?.url ? (
                    <a href={d.submitted.url} target="_blank" rel="noreferrer" className="text-xs underline">
                      What you handed in
                    </a>
                  ) : (
                    <StatusBadge status={d.status} />
                  )}
                </li>
              ))}
            </ul>
          </>
        )}
      </Card>

      <p className="text-center text-xs text-muted-foreground">
        This page is yours: anyone with the link can see it, so keep it to yourself.
      </p>
    </Shell>
  );
}

function Shell({ subtitle, children }: { subtitle?: string; children: React.ReactNode }) {
  return (
    <main className="mx-auto flex w-full max-w-xl flex-col gap-5 px-4 py-10 sm:py-14">
      <div className="flex items-center gap-2">
        <div className="flex size-7 items-center justify-center rounded-md bg-primary text-xs font-semibold text-primary-foreground">
          PO
        </div>
        {subtitle && <span className="text-sm text-muted-foreground">{subtitle}</span>}
      </div>
      {children}
    </main>
  );
}

function EventRow({
  event: e,
  today,
  token,
  onChange,
}: {
  event: PersonalEvent;
  today: string;
  token: string;
  onChange: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  async function checkIn() {
    setBusy(true);
    setError(undefined);
    try {
      await api(`/p/${token}/checkin`, { body: { eventId: e.id } });
      onChange();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <li className="flex items-center justify-between gap-3 py-2.5">
      <div className="min-w-0 text-sm">
        <div className="font-medium">
          {e.title}
          {!e.isRequired && <span className="font-normal text-muted-foreground"> · optional</span>}
        </div>
        <div className="flex flex-wrap gap-x-3 text-xs text-muted-foreground">
          <span>{e.date === today ? "Today" : formatDate(e.date, { weekday: true })}</span>
          {(e.startTime || e.endTime) && (
            <span className="inline-flex items-center gap-1">
              <Clock className="size-3" />
              {formatEventTime(e)}
            </span>
          )}
          {e.location && (
            <span className="inline-flex items-center gap-1">
              <MapPin className="size-3" />
              {e.location}
            </span>
          )}
        </div>
        {error && <p className="text-xs text-bad-ink">{error}</p>}
      </div>
      {e.checkedIn ? (
        <span className="inline-flex shrink-0 items-center gap-1 text-xs font-medium text-good-ink">
          <Check className="size-3.5" /> Checked in
        </span>
      ) : e.canCheckIn ? (
        <Button size="sm" onClick={checkIn} disabled={busy}>
          Check in
        </Button>
      ) : null}
    </li>
  );
}

function DeadlineRow({
  deadline: d,
  page,
  token,
  onDone,
}: {
  deadline: Deadline;
  page: Page;
  token: string;
  onDone: (page: Page) => void;
}) {
  const [open, setOpen] = useState(false);
  const [url, setUrl] = useState("");
  const [text, setText] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);
  const flagged = needsAttention(d.status);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(undefined);
    try {
      onDone(await api<Page>(`/p/${token}/submit`, { body: { requirementId: d.requirementId, url, text, name } }));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <li className={cn("rounded-xl px-3 py-2.5", flagged ? "bg-muted" : "border")}>
      <div className="flex items-baseline justify-between gap-2">
        <span className="text-sm font-medium">{d.name}</span>
        <span className="text-xs whitespace-nowrap text-muted-foreground">
          {d.due && (d.due < page.today ? `Was due ${formatDate(d.due)}` : `Due ${relativeDay(page.today, d.due)}`)}
        </span>
      </div>
      {d.description && <p className="text-[13px] text-muted-foreground">{d.description}</p>}
      {flagged && (
        <p className="mt-1 text-[13px]">
          <StatusBadge status={d.status} className="mr-1.5" />
          {d.nextStep ?? d.reason}
        </p>
      )}
      {d.canSubmit &&
        (open ? (
          <form onSubmit={submit} className="mt-2 space-y-2">
            <div className="space-y-1">
              <Label htmlFor={`url-${d.requirementId}`}>Link</Label>
              <Input
                id={`url-${d.requirementId}`}
                type="url"
                inputMode="url"
                placeholder="https://"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor={`text-${d.requirementId}`}>Or a short note</Label>
              <textarea
                className="w-full rounded-md border bg-background px-3 py-2 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring/50"
                id={`text-${d.requirementId}`}
                rows={3}
                maxLength={2000}
                value={text}
                onChange={(e) => setText(e.target.value)}
              />
            </div>
            {page.kind === "team" && (
              <div className="space-y-1">
                <Label htmlFor={`name-${d.requirementId}`}>Your name</Label>
                {/* Only someone on the team can hand in for it; staff see who. */}
                <NativeSelect
                  id={`name-${d.requirementId}`}
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="w-full"
                >
                  <option value="">Choose…</option>
                  {page.members.map((m, i) => (
                    <option key={`${m}-${i}`} value={m}>
                      {m}
                    </option>
                  ))}
                </NativeSelect>
              </div>
            )}
            {error && <p className="text-sm text-bad-ink">{error}</p>}
            <div className="flex gap-2">
              <Button type="submit" size="sm" disabled={busy}>
                Hand in
              </Button>
              <Button type="button" size="sm" variant="ghost" onClick={() => setOpen(false)}>
                Cancel
              </Button>
            </div>
          </form>
        ) : (
          <Button size="sm" variant="outline" className="mt-2" onClick={() => setOpen(true)}>
            Hand it in
          </Button>
        ))}
    </li>
  );
}
