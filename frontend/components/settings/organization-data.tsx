"use client";

// A manager's tools for the whole organization: download everything, or
// delete the organization for good.

import { useState } from "react";
import { Download, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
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
import { api } from "@/lib/api";
import { useCohort } from "@/lib/store";

function save(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export function ExportCard() {
  const { data } = useCohort();
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);

  async function download() {
    setError(undefined);
    setBusy(true);
    try {
      const res = await fetch("/api/organization/export");
      if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail ?? "Couldn't make the export.");
      save(await res.blob(), `program-ops-export-${data.today}.json`);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="gap-3 rounded-2xl px-6 py-6">
      <h2 className="font-semibold">Your data</h2>
      <p className="text-sm text-muted-foreground">
        Download everything in your organization as a JSON file: every cohort, participant, team, event, partner,
        note and record, and your staff list. Passwords aren&apos;t included.
      </p>
      <Button variant="outline" className="self-start" onClick={download} disabled={busy}>
        <Download /> {busy ? "Preparing…" : "Download all data"}
      </Button>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
    </Card>
  );
}

export function DeleteOrganizationCard() {
  const { data } = useCohort();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);
  const organization = data.organization;
  if (!organization || data.demo) return null;

  function close(next: boolean) {
    setName("");
    setPassword("");
    setError(undefined);
    setOpen(next);
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(undefined);
    try {
      await api("/organization/delete", { body: { organizationName: name, password } });
      window.location.href = "/signup";
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }

  const matches = name.trim().toLowerCase() === organization.name.trim().toLowerCase();

  return (
    <Card className="gap-3 rounded-2xl border-destructive/30 px-6 py-6">
      <h2 className="font-semibold">Delete organization</h2>
      <p className="text-sm text-muted-foreground">
        Deletes {organization.name}, every cohort and everything in it, and every account on your team. Download your
        data first if you might need it.
      </p>
      <Button variant="destructive" className="self-start" onClick={() => close(true)}>
        <Trash2 /> Delete organization
      </Button>
      <Dialog open={open} onOpenChange={close}>
        <DialogContent className="sm:max-w-md">
          <form onSubmit={submit} className="space-y-4">
            <DialogHeader>
              <DialogTitle>Delete {organization.name}?</DialogTitle>
              <DialogDescription>
                This can&apos;t be undone. Everyone on your team loses access, including you.
              </DialogDescription>
            </DialogHeader>
            <div className="space-y-1.5">
              <Label htmlFor="confirm-name">Type &ldquo;{organization.name}&rdquo; to confirm</Label>
              <Input id="confirm-name" value={name} onChange={(e) => setName(e.target.value)} autoComplete="off" />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="confirm-password">Your password</Label>
              <Input
                id="confirm-password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
            {error && (
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
            )}
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => close(false)}>
                Cancel
              </Button>
              <Button type="submit" variant="destructive" disabled={!matches || !password || busy}>
                {busy ? "Deleting…" : "Delete for good"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </Card>
  );
}
