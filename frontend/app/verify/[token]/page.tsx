"use client";

// Opened from the confirmation email. Confirms the address as soon as it loads;
// works whether or not this browser is signed in.

import { use, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { AuthShell } from "@/components/auth-shell";
import { buttonVariants } from "@/components/ui/button";
import { api } from "@/lib/api";
import type { Profile } from "@/lib/profile";

export default function VerifyPage({ params }: { params: Promise<{ token: string }> }) {
  const { token } = use(params);
  const [confirmed, setConfirmed] = useState<Profile>();
  const [problem, setProblem] = useState<string>();
  // The link works once, so don't send it twice (React runs effects twice in development).
  const sent = useRef(false);

  useEffect(() => {
    if (sent.current) return;
    sent.current = true;
    api<Profile>(`/auth/confirm/${token}`, { method: "POST" })
      .then(setConfirmed)
      .catch((e: Error) => setProblem(e.message));
  }, [token]);

  if (problem) {
    return (
      <AuthShell title="This link doesn't work" description={problem}>
        <Link href="/admin/profile" className={buttonVariants({ className: "h-11 w-full" })}>
          Go to your profile
        </Link>
      </AuthShell>
    );
  }
  if (!confirmed) {
    return (
      <AuthShell title="Confirming your email…">
        <p className="text-center text-sm text-muted-foreground">One moment.</p>
      </AuthShell>
    );
  }
  return (
    <AuthShell title="Email confirmed" description={`Thanks, ${confirmed.name.split(" ")[0]}. ${confirmed.email} is confirmed.`}>
      <Link href="/admin" className={buttonVariants({ className: "h-11 w-full" })}>
        Open Program Ops
      </Link>
    </AuthShell>
  );
}
