"use client";

// Sign-up for a new organization. Same look as the sign-in page. Creates the
// organization, its first program and cohort, and the person as its manager,
// then opens their new, empty dashboard.

import { useEffect, useState } from "react";
import Link from "next/link";
import { Eye, EyeOff } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api } from "@/lib/api";
import { browserTimeZone } from "@/lib/time";

/** Matches the backend's MIN_PASSWORD. */
const MIN_PASSWORD = 10;

type Template = "blank" | "fellowship" | "hackathon" | "course";

/** Starting requirements and participant fields; they match backend/app/services/templates.py. */
const TEMPLATES: { value: Template; label: string; hint: string }[] = [
  { value: "fellowship", label: "Fellowship", hint: "Workshops, mentoring, team projects with partners" },
  { value: "hackathon", label: "Hackathon", hint: "Kickoff, teams of 2+, project submission" },
  { value: "course", label: "University course", hint: "Office hours, midterm and final projects" },
  { value: "blank", label: "Start blank", hint: "Add your own requirements and fields" },
];

interface Fields {
  organizationName: string;
  programName: string;
  name: string;
  email: string;
  password: string;
  template: Template;
}

const EMPTY: Fields = {
  organizationName: "",
  programName: "",
  name: "",
  email: "",
  password: "",
  template: "fellowship",
};

/** Checks what the browser can, so most mistakes show before anything is sent. */
function problem(f: Fields): string | undefined {
  if (!f.organizationName.trim()) return "Enter your organization's name.";
  if (!f.programName.trim()) return "Enter your program's name.";
  if (!f.name.trim()) return "Enter your name.";
  if (!/^\S+@\S+\.\S+$/.test(f.email.trim())) return "Enter a valid email.";
  if (f.password.length < MIN_PASSWORD) return `Use at least ${MIN_PASSWORD} characters for your password.`;
}

export default function SignupPage() {
  const [fields, setFields] = useState<Fields>(EMPTY);
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string>();
  const [sending, setSending] = useState(false);
  const [demoOpen, setDemoOpen] = useState(false);

  useEffect(() => {
    api<{ publicDemo: boolean }>("/auth/options")
      .then((o) => setDemoOpen(o.publicDemo))
      .catch(() => {});
  }, []);

  async function exploreDemo() {
    setError(undefined);
    try {
      await api("/auth/demo", { method: "POST" });
      window.location.href = "/admin";
    } catch (err) {
      setError((err as Error).message);
    }
  }

  function set<K extends keyof Fields>(key: K) {
    return (e: React.ChangeEvent<HTMLInputElement>) => setFields((f) => ({ ...f, [key]: e.target.value }));
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const found = problem(fields);
    if (found) return setError(found);
    setSending(true);
    setError(undefined);
    try {
      // The organization runs on this computer's time zone; it can be changed in settings.
      await api("/auth/signup", { body: { ...fields, timezone: browserTimeZone() } });
      // A full load, so the dashboard starts fresh with the new organization's
      // data, and the guided tour opens.
      window.location.href = "/admin?tour=1";
    } catch (err) {
      setError((err as Error).message);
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
            <h1 className="text-2xl font-semibold tracking-tight">Create your organization</h1>
            <p className="text-sm text-muted-foreground">Set up a space for your program and team.</p>
          </div>

          <form onSubmit={submit} noValidate className="space-y-5">
            <div className="space-y-1.5">
              <Label htmlFor="organization">Organization name</Label>
              <Input
                id="organization"
                autoComplete="organization"
                autoFocus
                maxLength={200}
                value={fields.organizationName}
                onChange={set("organizationName")}
                placeholder="Riverside University"
                className="h-11"
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="program">Program name</Label>
              <Input
                id="program"
                maxLength={200}
                value={fields.programName}
                onChange={set("programName")}
                placeholder="Civic Projects Fellowship"
                className="h-11"
              />
            </div>
            <fieldset className="space-y-1.5">
              <legend className="mb-1.5 text-sm font-medium">Start from</legend>
              <div className="grid gap-2 sm:grid-cols-2">
                {TEMPLATES.map((t) => (
                  <label
                    key={t.value}
                    className="flex cursor-pointer gap-2 rounded-xl border p-3 text-sm has-checked:border-primary has-checked:bg-muted/50"
                  >
                    <input
                      type="radio"
                      name="template"
                      value={t.value}
                      checked={fields.template === t.value}
                      onChange={() => setFields((f) => ({ ...f, template: t.value }))}
                      className="mt-0.5"
                    />
                    <span>
                      <span className="font-medium">{t.label}</span>
                      <span className="block text-xs text-muted-foreground">{t.hint}</span>
                    </span>
                  </label>
                ))}
              </div>
              <p className="text-xs text-muted-foreground">
                Gives you starting requirements and participant fields. You can change or delete them later.
              </p>
            </fieldset>
            <div className="space-y-1.5">
              <Label htmlFor="name">Your name</Label>
              <Input
                id="name"
                autoComplete="name"
                maxLength={200}
                value={fields.name}
                onChange={set("name")}
                className="h-11"
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="email">Email</Label>
              <Input
                id="email"
                type="email"
                autoComplete="email"
                value={fields.email}
                onChange={set("email")}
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
                  autoComplete="new-password"
                  aria-describedby="password-hint"
                  value={fields.password}
                  onChange={set("password")}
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
              <p id="password-hint" className="text-xs text-muted-foreground">
                At least {MIN_PASSWORD} characters.
              </p>
            </div>
            {error && (
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
            )}
            <Button type="submit" size="lg" disabled={sending} className="h-11 w-full">
              {sending ? "Creating your organization…" : "Create organization"}
            </Button>
          </form>
        </div>
        <p className="mt-6 text-center text-sm text-muted-foreground">
          Already have an account?{" "}
          <Link href="/login" className="font-medium text-foreground underline underline-offset-4">
            Sign in
          </Link>
        </p>
        {demoOpen && (
          <p className="mt-2 text-center text-sm text-muted-foreground">
            Just looking?{" "}
            <button
              type="button"
              onClick={exploreDemo}
              className="font-medium text-foreground underline underline-offset-4"
            >
              Explore the demo
            </button>{" "}
            with sample data first.
          </p>
        )}
      </section>
    </main>
  );
}
