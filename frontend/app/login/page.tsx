"use client";

import { useState } from "react";
import Link from "next/link";
import { Eye, EyeOff } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { USE_BACKEND, api } from "@/lib/api";

interface SignedIn {
  name: string;
  role: "manager" | "admin" | "participant";
}

/** Only follow ?next= to a page on this site, never to another website. */
function safeNext(): string {
  const next = new URLSearchParams(window.location.search).get("next");
  if (!next?.startsWith("/")) return "/admin";
  try {
    const destination = new URL(next, window.location.origin);
    return destination.origin === window.location.origin
      ? destination.pathname + destination.search + destination.hash
      : "/admin";
  } catch {
    return "/admin";
  }
}

export default function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string>();
  const [sending, setSending] = useState(false);
  const [participant, setParticipant] = useState<string>();

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setSending(true);
    setError(undefined);
    try {
      const user = await api<SignedIn>("/auth/login", { body: { email, password } });
      if (user.role !== "participant") {
        window.location.href = safeNext();
        return;
      }
      setParticipant(user.name.split(" ")[0]);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSending(false);
    }
  }

  return (
    // No background of its own: the page shows the same wash as the dashboard.
    <main className="flex min-h-screen flex-col items-center justify-center gap-6 px-4 py-10">
      <div className="text-3xl font-semibold tracking-tight text-foreground">Program Ops</div>
      <section className="w-full max-w-md">
        <div className="w-full space-y-7 rounded-2xl border bg-card p-7 shadow-[0_12px_40px_-20px_rgb(18_40_72/0.25)] sm:p-9">
          <div className="space-y-1.5 text-center">
            <h1 className="text-2xl font-semibold tracking-tight">Welcome back</h1>
            <p className="text-sm text-muted-foreground">Sign in to your program.</p>
          </div>

          {!USE_BACKEND ? (
            <p className="text-sm text-muted-foreground">
              This copy runs on sample data in your browser, so there&apos;s nothing to sign in to.{" "}
              <Link href="/admin" className="font-medium text-foreground underline">
                Open the app
              </Link>
            </p>
          ) : participant ? (
            <div className="space-y-1 rounded-xl border p-5">
              <h2 className="font-semibold">Hi {participant}, you&apos;re signed in</h2>
              <p className="text-sm text-muted-foreground">
                The participant site isn&apos;t ready yet. For now, check in to events with the link
                your program team shares.
              </p>
            </div>
          ) : (
            <form onSubmit={submit} className="space-y-5">
              <div className="space-y-1.5">
                <Label htmlFor="email">Email</Label>
                <Input
                  id="email"
                  type="email"
                  autoComplete="email"
                  autoFocus
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="h-11"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="password">Password</Label>
                <div className="relative">
                  <Input
                    id="password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="current-password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="h-11 pr-10"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    className="absolute top-1/2 right-1.5 -translate-y-1/2 rounded-md p-1.5 text-muted-foreground hover:text-foreground"
                  >
                    {showPassword ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                  </button>
                </div>
              </div>
              {error && (
                <p role="alert" className="text-sm text-destructive">
                  {error}
                </p>
              )}
              <Button type="submit" size="lg" disabled={sending} className="h-11 w-full">
                {sending ? "Signing in…" : "Sign in"}
              </Button>
              <p className="text-center text-xs text-muted-foreground">
                Forgot your password? Ask a manager on your team to send you a new sign-in link.
              </p>
            </form>
          )}
        </div>
        {USE_BACKEND && (
          <p className="mt-6 text-center text-sm text-muted-foreground">
            New to Program Ops?{" "}
            <Link href="/signup" className="font-medium text-foreground underline underline-offset-4">
              Create an organization
            </Link>
          </p>
        )}
      </section>
    </main>
  );
}
