"use client";

// Asking for a password reset link by email. The answer is the same whether or
// not there's an account, so the page can't be used to find out who has one.

import { useState } from "react";
import Link from "next/link";
import { AuthShell } from "@/components/auth-shell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api } from "@/lib/api";

export default function ForgotPage() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState<string>();
  const [error, setError] = useState<string>();
  const [sending, setSending] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!/^\S+@\S+\.\S+$/.test(email.trim())) return setError("Enter a valid email.");
    setSending(true);
    setError(undefined);
    try {
      await api("/auth/forgot", { body: { email: email.trim() } });
      setSent(email.trim());
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSending(false);
    }
  }

  return (
    <AuthShell
      title={sent ? "Check your email" : "Reset your password"}
      description={sent ? undefined : "We'll email you a link to choose a new one."}
      footer={
        <Link href="/login" className="font-medium text-foreground underline underline-offset-4">
          Back to sign in
        </Link>
      }
    >
      {sent ? (
        <div className="space-y-3 text-sm text-muted-foreground">
          <p>
            If there&apos;s an account for <span className="font-medium text-foreground">{sent}</span>, we&apos;ve sent
            it a link to reset the password. The link works for 1 hour.
          </p>
          <p>Nothing arrived? Check your spam folder, or ask a manager on your team for a new sign-in link.</p>
        </div>
      ) : (
        <form onSubmit={submit} noValidate className="space-y-5">
          <div className="space-y-1.5">
            <Label htmlFor="email">Email</Label>
            <Input
              id="email"
              type="email"
              autoComplete="email"
              autoFocus
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              className="h-11"
            />
          </div>
          {error && (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          )}
          <Button type="submit" size="lg" disabled={sending} className="h-11 w-full">
            {sending ? "Sending…" : "Email me a link"}
          </Button>
        </form>
      )}
    </AuthShell>
  );
}
