"use client";

// A reminder at the top of every admin page until the signed-in person opens
// the confirmation link emailed to them, with a way to send it again.
// Not shown yet: no emails are sent until a mail server is set up. Add it back
// to app/admin/layout.tsx then.

import { useState } from "react";
import { MailCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { useProfile } from "@/lib/profile";

export function ConfirmEmailBanner() {
  const { profile } = useProfile();
  const [sent, setSent] = useState(false);
  const [error, setError] = useState<string>();
  if (profile?.emailVerified !== false) return null;

  async function resend() {
    setError(undefined);
    try {
      await api("/me/confirm-email", { method: "POST" });
      setSent(true);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <div className="mb-6 flex flex-wrap items-center gap-x-3 gap-y-2 rounded-2xl border bg-card px-4 py-3 text-sm">
      <MailCheck className="size-4 shrink-0 text-muted-foreground" />
      <span className="min-w-0 flex-1">
        Confirm your email: we sent a link to <span className="font-medium">{profile.email}</span>. It lets you reset
        your password if you forget it.
      </span>
      {error ? (
        <span role="alert" className="text-destructive">
          {error}
        </span>
      ) : sent ? (
        <span className="text-muted-foreground">Sent. Check your inbox.</span>
      ) : (
        <Button variant="outline" size="sm" onClick={resend}>
          Send it again
        </Button>
      )}
    </div>
  );
}
