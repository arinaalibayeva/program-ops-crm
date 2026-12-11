"use client";

// The program's private calendar link. Pasted into Google Calendar, Outlook or
// Apple Calendar, it shows the program's events next to someone's own and keeps
// them up to date. It only goes one way, and Google checks it every few hours.

import { useState } from "react";
import { Check, Copy, Rss } from "lucide-react";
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
        <Rss />
        Subscribe
      </DialogTrigger>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Add to your calendar</DialogTitle>
          <DialogDescription>
            Paste this link into Google Calendar, Outlook or Apple Calendar to see the program&apos;s events next to
            your own. They stay up to date there by themselves.
          </DialogDescription>
        </DialogHeader>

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
