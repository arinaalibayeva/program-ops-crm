"use client";

// Showing the program's events in people's own calendars. Connected to Google,
// the app keeps a Google calendar up to date as soon as anything changes. For
// everyone else there's a private link to subscribe to from Google Calendar,
// Outlook or Apple Calendar, which those apps check every few hours.

import { useEffect, useState } from "react";
import { CalendarCheck, Check, Copy, RefreshCw } from "lucide-react";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api";
import { useProfile } from "@/lib/profile";

export function CalendarSubscribe() {
  const { profile } = useProfile();
  const canReplace = !profile?.role || profile.role === "manager";
  const [open, setOpen] = useState(false);
  const [path, setPath] = useState<string>();
  const [error, setError] = useState<string>();
  const [copied, setCopied] = useState(false);
  const [confirmReplace, setConfirmReplace] = useState(false);
  const [replacing, setReplacing] = useState(false);

  async function load() {
    setError(undefined);
    try {
      setPath((await api<{ path: string }>("/calendar-link")).path);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  // Back from Google: open on how connecting went.
  const [returned, setReturned] = useState<{ ok: boolean; reason?: string }>();
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const google = params.get("google");
    if (!google) return;
    setReturned({ ok: google === "connected", reason: params.get("reason") ?? undefined });
    setOpen(true);
    load();
    window.history.replaceState(null, "", window.location.pathname);
  }, []);

  async function replace() {
    setReplacing(true);
    setError(undefined);
    try {
      setPath((await api<{ path: string }>("/calendar-link/replace", { method: "POST" })).path);
      setConfirmReplace(false);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setReplacing(false);
    }
  }

  const url = path ? window.location.origin + path : "";
  const webcal = url.replace(/^https?:/, "webcal:");
  // Calendar apps fetch the link from their own servers, which can't reach this computer.
  const local = /^https?:\/\/(localhost|127\.0\.0\.1|\[::1\]|[^/]*\.local)(:|\/|$)/.test(url);

  async function copy() {
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // Clipboard can be blocked; the link can still be selected and copied by hand.
    }
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        setConfirmReplace(false);
        if (next) load();
      }}
    >
      <DialogTrigger render={<Button variant="outline" size="sm" />}>
        <CalendarCheck />
        Add to calendar
      </DialogTrigger>
      <DialogContent className="max-h-[calc(100vh-2rem)] overflow-y-auto sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Add to your calendar</DialogTitle>
          <DialogDescription>See the program&apos;s events next to your own, kept up to date.</DialogDescription>
        </DialogHeader>

        <GoogleSection open={open} canManage={canReplace} returned={returned} />

        <div className="border-t pt-4">
          <div className="text-sm font-medium">Or subscribe with a link</div>
          <p className="mt-0.5 text-sm text-muted-foreground">
            For Outlook, Apple Calendar or anyone else. Paste it into their calendar app; it updates every few hours.
          </p>
        </div>

        {error && (
          <p role="alert" className="rounded-xl bg-bad/10 px-4 py-3 text-sm text-bad-ink">
            {error}
          </p>
        )}

        {!path && !error && <p className="text-sm text-muted-foreground">Getting your link…</p>}

        {path && (
          <div className="space-y-5">
            <div className="flex gap-2">
              <Input
                readOnly
                aria-label="Calendar link"
                value={url}
                onFocus={(e) => e.target.select()}
                className="font-mono text-xs"
              />
              <Button variant="outline" onClick={copy} className="shrink-0">
                {copied ? <Check /> : <Copy />}
                {copied ? "Copied" : "Copy"}
              </Button>
            </div>

            <div className="flex flex-wrap gap-2">
              <a
                href={`https://calendar.google.com/calendar/render?cid=${encodeURIComponent(webcal)}`}
                target="_blank"
                rel="noreferrer"
                className={buttonVariants({ variant: "outline", size: "sm" })}
              >
                Open in Google Calendar
              </a>
              <a href={webcal} className={buttonVariants({ variant: "outline", size: "sm" })}>
                Open in Apple Calendar
              </a>
            </div>

            <ul className="space-y-1.5 text-sm text-muted-foreground">
              <li>
                <span className="font-medium text-foreground">Google Calendar:</span> Other calendars → + → From URL,
                then paste the link.
              </li>
              <li>
                <span className="font-medium text-foreground">Outlook:</span> Add calendar → Subscribe from web, then
                paste the link.
              </li>
              <li>
                <span className="font-medium text-foreground">Apple Calendar:</span> File → New Calendar Subscription,
                then paste the link.
              </li>
            </ul>

            <div className="space-y-1.5 rounded-xl bg-muted/60 px-4 py-3 text-xs text-muted-foreground">
              <p>
                It works one way: changes made in those apps don&apos;t come back here. Google checks for changes
                every few hours, so updates can take a while to show there.
              </p>
              <p>Anyone with the link can see the program&apos;s events, so share it only with people in the program.</p>
              {local && (
                <p className="font-medium text-foreground">
                  This site is running on this computer, so calendar apps can&apos;t reach the link yet. It works once
                  the site is online.
                </p>
              )}
            </div>

            {canReplace && (
              <div className="border-t pt-4 text-sm">
                {confirmReplace ? (
                  <div className="space-y-2">
                    <p>Calendars that use the current link will stop updating. Make a new one?</p>
                    <div className="flex gap-2">
                      <Button variant="destructive" size="sm" disabled={replacing} onClick={replace}>
                        Make a new link
                      </Button>
                      <Button variant="ghost" size="sm" onClick={() => setConfirmReplace(false)}>
                        Cancel
                      </Button>
                    </div>
                  </div>
                ) : (
                  <Button variant="ghost" size="sm" onClick={() => setConfirmReplace(true)}>
                    Link shared by mistake? Make a new one
                  </Button>
                )}
              </div>
            )}
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}

interface GoogleStatus {
  configured: boolean;
  connected: boolean;
  email?: string;
  calendarName?: string;
  connectedBy?: string;
  syncedAt?: string;
  problem?: string;
  needsReconnect: boolean;
}

function ago(iso: string): string {
  const minutes = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  return hours < 24 ? `${hours} h ago` : new Date(iso).toLocaleDateString();
}

/** Connecting a Google account, after which the app keeps a Google calendar up to date itself. */
function GoogleSection({
  open,
  canManage,
  returned,
}: {
  open: boolean;
  canManage: boolean;
  returned?: { ok: boolean; reason?: string };
}) {
  const [status, setStatus] = useState<GoogleStatus>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const [confirmDisconnect, setConfirmDisconnect] = useState(false);

  useEffect(() => {
    if (!open) return;
    let current = true;
    api<GoogleStatus>("/google")
      .then((s) => current && setStatus(s))
      .catch(() => current && setStatus(undefined));
    return () => {
      current = false;
    };
  }, [open]);

  async function run(action: () => Promise<GoogleStatus | void>) {
    setBusy(true);
    setError(undefined);
    try {
      const next = await action();
      if (next) setStatus(next);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const connect = () =>
    run(async () => {
      window.location.href = (await api<{ url: string }>("/google/connect", { method: "POST" })).url;
    });

  // The site has no Google keys yet, so only the link below is offered.
  if (!status?.configured) return null;

  return (
    <div className="space-y-3 rounded-2xl border p-4">
      <div>
        <div className="text-sm font-medium">Google Calendar</div>
        <p className="mt-0.5 text-sm text-muted-foreground">
          Changes here show up in Google within seconds. Changes made in Google don&apos;t come back here.
        </p>
      </div>

      {returned && !returned.ok && (
        <p role="alert" className="rounded-xl bg-bad/10 px-3 py-2 text-sm text-bad-ink">
          Couldn&apos;t connect: {returned.reason ?? "something went wrong."}
        </p>
      )}
      {error && (
        <p role="alert" className="rounded-xl bg-bad/10 px-3 py-2 text-sm text-bad-ink">
          {error}
        </p>
      )}

      {!status.connected ? (
        canManage ? (
          <Button onClick={connect} disabled={busy}>
            Connect Google Calendar
          </Button>
        ) : (
          <p className="text-sm text-muted-foreground">A manager can connect it.</p>
        )
      ) : (
        <div className="space-y-3 text-sm">
          {returned?.ok && !status.problem && (
            <p className="rounded-xl bg-good/10 px-3 py-2 text-good-ink">
              Connected. Look for “{status.calendarName}” in Google Calendar.
            </p>
          )}
          <p>
            Calendar <span className="font-medium">“{status.calendarName}”</span> in{" "}
            <span className="font-medium">{status.email}</span>
            {status.connectedBy && <span className="text-muted-foreground">, connected by {status.connectedBy}</span>}.
            {status.syncedAt && !status.problem && (
              <span className="text-muted-foreground"> Updated {ago(status.syncedAt)}.</span>
            )}
          </p>
          {status.problem && (
            <p role="alert" className="rounded-xl bg-bad/10 px-3 py-2 text-bad-ink">
              {status.problem}
            </p>
          )}
          <p className="text-muted-foreground">
            To give others the calendar, share it from Google Calendar: open its settings (⋮ next to its name) →
            Share with specific people.
          </p>
          <div className="flex flex-wrap gap-2">
            {status.needsReconnect ? (
              canManage && (
                <Button size="sm" onClick={connect} disabled={busy}>
                  Connect again
                </Button>
              )
            ) : (
              <Button
                size="sm"
                variant="outline"
                disabled={busy}
                onClick={() => run(() => api<GoogleStatus>("/google/sync", { method: "POST" }))}
              >
                <RefreshCw className={busy ? "animate-spin" : undefined} />
                Sync now
              </Button>
            )}
            {canManage &&
              (confirmDisconnect ? (
                <>
                  <Button
                    size="sm"
                    variant="destructive"
                    disabled={busy}
                    onClick={() =>
                      run(async () => {
                        setConfirmDisconnect(false);
                        return api<GoogleStatus>("/google/disconnect", { method: "POST" });
                      })
                    }
                  >
                    Stop updating it
                  </Button>
                  <Button size="sm" variant="ghost" onClick={() => setConfirmDisconnect(false)}>
                    Cancel
                  </Button>
                </>
              ) : (
                <Button size="sm" variant="ghost" onClick={() => setConfirmDisconnect(true)}>
                  Disconnect
                </Button>
              ))}
          </div>
          {confirmDisconnect && (
            <p className="text-muted-foreground">
              The calendar stays in Google with the events it has, but stops being updated. You can delete it there.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
