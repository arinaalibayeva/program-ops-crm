"use client";

// Sign-up for a new organization, as a short series of questions. Each answer
// shapes the workspace they get: what people and groups are called, which
// parts of the app show, and how times are written. A live preview beside the
// questions shows the result as they go. Creates the organization, its first
// program and cohort, and the person as its manager, then opens the dashboard
// with the guided tour.

import { useEffect, useId, useMemo, useState } from "react";
import Link from "next/link";
import { ArrowLeft, ArrowRight, Check, Eye, EyeOff, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { WorkspacePreview } from "@/components/signup/workspace-preview";
import { api } from "@/lib/api";
import { IOS } from "@/lib/ios-colors";
import { browserTimeZone } from "@/lib/time";
import { cn } from "@/lib/utils";
import {
  DEFAULT_SETUP,
  PRESETS,
  SUGGESTIONS,
  browserTimeFormat,
  lower,
  presetFor,
  type Setup,
  type Template,
  type Terms,
} from "@/lib/workspace";

/** Matches the backend's MIN_PASSWORD. */
const MIN_PASSWORD = 10;

/** What each template adds; matches backend/app/services/templates.py. */
const STARTERS: Record<Template, string[]> = {
  fellowship: ["Attend 3 workshops", "Meet a mentor twice", "Team of at least 3", "Project proposal", "Final presentation"],
  hackathon: ["Come to the kickoff", "Team of at least 2", "Register your project", "Submit your project"],
  course: ["Visit office hours twice", "Midterm project", "Team of at least 3", "Final project"],
  blank: [],
};

const STEPS = [
  { id: "kind", label: "Program" },
  { id: "shape", label: "How it works" },
  { id: "words", label: "Words" },
  { id: "names", label: "Names" },
  { id: "account", label: "Account" },
] as const;

interface Answers {
  setup: Setup;
  /** Whether they chose a kind yet; nothing is picked to start. */
  picked: boolean;
  starters: boolean;
  organizationName: string;
  programName: string;
  name: string;
  email: string;
  password: string;
}

const START: Answers = {
  setup: DEFAULT_SETUP,
  picked: false,
  starters: true,
  organizationName: "",
  programName: "",
  name: "",
  email: "",
  password: "",
};

/** The suggested requirements they'd get, leaving out team rules when there are no teams. */
function startersFor(a: Answers): string[] {
  const list = STARTERS[presetFor(a.setup.kind).template];
  return a.setup.features.teams ? list : list.filter((name) => !name.startsWith("Team of"));
}

/** What's missing on a step, checked before moving on. */
function problem(step: number, a: Answers): string | undefined {
  if (step === 0 && !a.picked) return "Choose what you're running.";
  if (step === 2) {
    for (const term of Object.values(a.setup.terms)) {
      if (!term.one.trim() || !term.many.trim()) return "Fill in every word, or pick a suggestion.";
    }
  }
  if (step === 3) {
    if (!a.organizationName.trim()) return "Enter your organization's name.";
    if (!a.programName.trim()) return "Enter your program's name.";
  }
  if (step === 4) {
    if (!a.name.trim()) return "Enter your name.";
    if (!/^\S+@\S+\.\S+$/.test(a.email.trim())) return "Enter a valid email.";
    if (a.password.length < MIN_PASSWORD) return `Use at least ${MIN_PASSWORD} characters for your password.`;
  }
}

export default function SignupPage() {
  const [step, setStep] = useState(0);
  const [answers, setAnswers] = useState<Answers>(START);
  const [error, setError] = useState<string>();
  const [creating, setCreating] = useState(false);
  const [demoOpen, setDemoOpen] = useState(false);
  const { setup } = answers;

  // The browser's clock decides the starting time format, like 14:30 in Europe.
  useEffect(() => {
    setAnswers((a) => ({ ...a, setup: { ...a.setup, timeFormat: browserTimeFormat() } }));
    api<{ publicDemo: boolean }>("/auth/options")
      .then((o) => setDemoOpen(o.publicDemo))
      .catch(() => {});
  }, []);

  const update = (patch: Partial<Answers>) => setAnswers((a) => ({ ...a, ...patch }));
  const updateSetup = (patch: Partial<Setup>) => setAnswers((a) => ({ ...a, setup: { ...a.setup, ...patch } }));

  function choose(kind: Setup["kind"]) {
    const preset = presetFor(kind);
    // A new kind brings its usual words and features; the clock stays as it was.
    setAnswers((a) => ({
      ...a,
      picked: true,
      setup: { kind, terms: preset.terms, features: preset.features, timeFormat: a.setup.timeFormat },
    }));
    setError(undefined);
  }

  async function next(e?: React.FormEvent) {
    e?.preventDefault();
    const found = problem(step, answers);
    if (found) return setError(found);
    setError(undefined);
    if (step < STEPS.length - 1) return setStep(step + 1);
    await create();
  }

  async function create() {
    setCreating(true);
    const template = answers.starters ? presetFor(setup.kind).template : "blank";
    const started = Date.now();
    try {
      await api("/auth/signup", {
        body: {
          organizationName: answers.organizationName,
          programName: answers.programName,
          name: answers.name,
          email: answers.email,
          password: answers.password,
          // The organization runs on this computer's time zone; it can be changed in settings.
          timezone: browserTimeZone(),
          template,
          setup,
        },
      });
      // Let the setup checklist finish, so it reads as a moment rather than a flash.
      await new Promise((r) => setTimeout(r, Math.max(0, 1800 - (Date.now() - started))));
      // A full load, so the dashboard starts fresh with the new organization's
      // data, and the guided tour opens.
      window.location.href = "/admin?tour=1";
    } catch (err) {
      setCreating(false);
      setError((err as Error).message);
    }
  }

  async function exploreDemo() {
    try {
      await api("/auth/demo", { method: "POST" });
      window.location.href = "/admin";
    } catch (err) {
      setError((err as Error).message);
    }
  }

  const preset = presetFor(setup.kind);
  const accent = answers.picked ? IOS[preset.color] : IOS.blue;
  const current = STEPS[step];

  return (
    <main className="grid min-h-screen bg-background lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)]">
      {/* Questions */}
      <section className="flex min-h-screen flex-col px-6 py-6 sm:px-10 lg:px-14">
        <header className="flex items-center justify-between gap-4">
          <div className="flex items-center gap-2 font-semibold tracking-tight">
            <span
              className="flex size-8 items-center justify-center rounded-xl text-sm text-white shadow-sm transition-colors duration-500"
              style={{ background: `linear-gradient(135deg, ${accent}, ${IOS.indigo})` }}
            >
              P
            </span>
            Program Ops
          </div>
          <p className="text-sm text-muted-foreground">
            Have an account?{" "}
            <Link href="/login" className="font-medium text-foreground underline-offset-4 hover:underline">
              Sign in
            </Link>
          </p>
        </header>

        <div className="mx-auto flex w-full max-w-xl flex-1 flex-col justify-center py-10">
          {creating ? (
            <Building answers={answers} accent={accent} />
          ) : (
            <form onSubmit={next} noValidate className="space-y-8">
              <Progress step={step} accent={accent} onJump={(i) => i < step && setStep(i)} />

              <div key={current.id} className="animate-in fade-in slide-in-from-right-4 space-y-6 duration-300">
                {step === 0 && <KindStep answers={answers} onChoose={choose} />}
                {step === 1 && <ShapeStep answers={answers} update={update} updateSetup={updateSetup} />}
                {step === 2 && <WordsStep setup={setup} updateSetup={updateSetup} />}
                {step === 3 && <NamesStep answers={answers} update={update} />}
                {step === 4 && <AccountStep answers={answers} update={update} />}
              </div>

              {error && (
                <p role="alert" className="text-sm text-destructive">
                  {error}
                </p>
              )}

              <div className="flex items-center justify-between gap-3 border-t pt-6">
                {step > 0 ? (
                  <Button type="button" variant="ghost" onClick={() => (setError(undefined), setStep(step - 1))}>
                    <ArrowLeft /> Back
                  </Button>
                ) : demoOpen ? (
                  <button
                    type="button"
                    onClick={exploreDemo}
                    className="text-sm text-muted-foreground underline-offset-4 hover:text-foreground hover:underline"
                  >
                    Explore the demo
                  </button>
                ) : (
                  <span />
                )}
                <Button
                  type="submit"
                  size="lg"
                  className="min-w-36 text-white transition-colors duration-500 hover:brightness-110"
                  style={{ background: accent }}
                >
                  {step === STEPS.length - 1 ? "Create workspace" : "Continue"}
                  <ArrowRight />
                </Button>
              </div>
            </form>
          )}
        </div>
      </section>

      {/* Live preview */}
      <aside
        className="relative hidden overflow-hidden lg:flex lg:flex-col lg:items-center lg:justify-center lg:p-12"
        style={{
          background: `radial-gradient(120% 80% at 100% 0%, ${accent}33, transparent 60%), radial-gradient(90% 70% at 0% 100%, ${IOS.indigo}26, transparent 60%), var(--page)`,
        }}
      >
        <div className="w-full max-w-2xl space-y-4">
          <p className="text-center text-sm font-medium text-muted-foreground">
            {answers.picked ? "Your workspace, as you set it up" : "Your workspace will take shape here"}
          </p>
          <WorkspacePreview
            setup={setup}
            accent={accent}
            programName={answers.programName || (answers.picked ? `Your ${lower(preset.label)}` : "Your program")}
            personName={answers.name}
            starters={answers.starters ? startersFor(answers) : []}
          />
        </div>
      </aside>
    </main>
  );
}

function Progress({ step, accent, onJump }: { step: number; accent: string; onJump: (i: number) => void }) {
  return (
    <ol className="flex gap-2" aria-label={`Step ${step + 1} of ${STEPS.length}`}>
      {STEPS.map((s, i) => (
        <li key={s.id} className="flex-1">
          <button
            type="button"
            onClick={() => onJump(i)}
            disabled={i >= step}
            aria-current={i === step ? "step" : undefined}
            className="group w-full text-left disabled:cursor-default"
          >
            <span className="block h-1.5 overflow-hidden rounded-full bg-muted-foreground/15">
              <span
                className="block h-full rounded-full transition-all duration-500"
                style={{ width: i < step ? "100%" : i === step ? "45%" : "0%", background: accent }}
              />
            </span>
            <span
              className={cn(
                "mt-2 hidden text-xs sm:block",
                i === step ? "font-medium text-foreground" : "text-muted-foreground",
                i < step && "group-hover:text-foreground",
              )}
            >
              {s.label}
            </span>
          </button>
        </li>
      ))}
    </ol>
  );
}

function Heading({ title, detail }: { title: string; detail: string }) {
  return (
    <div className="space-y-1.5">
      <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">{title}</h1>
      <p className="text-muted-foreground">{detail}</p>
    </div>
  );
}

function KindStep({ answers, onChoose }: { answers: Answers; onChoose: (kind: Setup["kind"]) => void }) {
  return (
    <>
      <Heading
        title="What are you running?"
        detail="We'll set up your workspace to match. You can change anything later."
      />
      <div role="radiogroup" aria-label="Kind of program" className="grid gap-2.5 sm:grid-cols-2">
        {PRESETS.map((p) => {
          const Icon = p.icon;
          const selected = answers.picked && answers.setup.kind === p.kind;
          return (
            <label
              key={p.kind}
              className={cn(
                "flex cursor-pointer items-start gap-3 rounded-2xl border bg-card p-3.5 transition-all hover:-translate-y-0.5 hover:shadow-md",
                selected && "shadow-md",
              )}
              style={selected ? { borderColor: IOS[p.color], boxShadow: `0 0 0 1px ${IOS[p.color]}` } : undefined}
            >
              <input
                type="radio"
                name="kind"
                value={p.kind}
                checked={selected}
                onChange={() => onChoose(p.kind)}
                className="sr-only"
              />
              <span
                className="flex size-10 shrink-0 items-center justify-center rounded-xl text-white shadow-sm"
                style={{ background: IOS[p.color] }}
              >
                <Icon className="size-5" />
              </span>
              <span className="min-w-0">
                <span className="block text-sm font-semibold">{p.label}</span>
                <span className="block text-xs text-muted-foreground">{p.hint}</span>
              </span>
              {selected && <Check className="ml-auto size-4 shrink-0" style={{ color: IOS[p.color] }} />}
            </label>
          );
        })}
      </div>
    </>
  );
}

/** A question with a few answers, shown as side-by-side choices. */
function Choice<T extends string | boolean>({
  question,
  detail,
  value,
  options,
  onChange,
}: {
  question: string;
  detail?: string;
  value: T;
  options: { value: T; label: string }[];
  onChange: (value: T) => void;
}) {
  // One name per question, so arrow keys move between its answers.
  const name = useId();
  return (
    <fieldset className="space-y-2.5">
      <legend className="text-sm font-semibold">{question}</legend>
      {detail && <p className="-mt-1 text-sm text-muted-foreground">{detail}</p>}
      <div className="grid grid-cols-2 gap-1 rounded-full bg-muted p-1">
        {options.map((o) => (
          <label
            key={String(o.value)}
            className="cursor-pointer rounded-full px-4 py-2 text-center text-sm font-medium text-muted-foreground transition-all has-checked:bg-background has-checked:text-foreground has-checked:shadow-sm"
          >
            <input
              type="radio"
              name={name}
              checked={value === o.value}
              onChange={() => onChange(o.value)}
              className="sr-only"
            />
            {o.label}
          </label>
        ))}
      </div>
    </fieldset>
  );
}

function ShapeStep({
  answers,
  update,
  updateSetup,
}: {
  answers: Answers;
  update: (patch: Partial<Answers>) => void;
  updateSetup: (patch: Partial<Setup>) => void;
}) {
  const { features, terms } = answers.setup;
  const preset = presetFor(answers.setup.kind);
  const starters = startersFor(answers);
  const feature = (key: keyof Setup["features"]) => (on: boolean) =>
    updateSetup({ features: { ...features, [key]: on } });

  return (
    <>
      <Heading
        title="How does it work?"
        detail="This decides which sections you'll see. Nothing you turn off is lost; it's just hidden."
      />
      <div className="space-y-6">
        <Choice
          question={`Do ${lower(terms.participant.many)} work in teams?`}
          detail="Group projects, squads, startups or pods."
          value={features.teams}
          options={[
            { value: true, label: "Yes, in teams" },
            { value: false, label: "No, on their own" },
          ]}
          onChange={feature("teams")}
        />
        <Choice
          question="Do you work with outside organizations?"
          detail="Like partners, clients, sponsors or host companies."
          value={features.partners}
          options={[
            { value: true, label: "Yes" },
            { value: false, label: "No" },
          ]}
          onChange={feature("partners")}
        />
        <Choice
          question="Will you send forms or surveys?"
          detail="Applications, weekly check-ins or feedback."
          value={features.forms}
          options={[
            { value: true, label: "Yes" },
            { value: false, label: "Not for now" },
          ]}
          onChange={feature("forms")}
        />
        {starters.length > 0 && (
          <Choice
            question={`Start with suggested requirements for a ${lower(preset.label)}?`}
            detail={`${starters.length} to begin with, like "${starters[0]}". You can edit or delete them.`}
            value={answers.starters}
            options={[
              { value: true, label: "Yes, add them" },
              { value: false, label: "No, start empty" },
            ]}
            onChange={(starters) => update({ starters })}
          />
        )}
      </div>
    </>
  );
}

const WORDS: { key: keyof Terms; question: string; feature?: keyof Setup["features"] }[] = [
  { key: "participant", question: "The people in your program" },
  { key: "team", question: "The groups they work in", feature: "teams" },
  { key: "staff", question: "Your staff" },
  { key: "partner", question: "Outside organizations", feature: "partners" },
];

function WordsStep({ setup, updateSetup }: { setup: Setup; updateSetup: (patch: Partial<Setup>) => void }) {
  const setTerm = (key: keyof Terms, patch: Partial<Terms[keyof Terms]>) =>
    updateSetup({ terms: { ...setup.terms, [key]: { ...setup.terms[key], ...patch } } });

  return (
    <>
      <Heading
        title="What do you call them?"
        detail="Buttons, pages and messages will use your words."
      />
      <div className="space-y-5">
        {WORDS.filter((w) => !w.feature || setup.features[w.feature]).map((w) => {
          const term = setup.terms[w.key];
          return (
            <fieldset key={w.key} className="space-y-2">
              <legend className="text-sm font-semibold">{w.question}</legend>
              <div className="grid grid-cols-2 gap-2">
                <div className="space-y-1">
                  <Label htmlFor={`${w.key}-one`} className="text-xs text-muted-foreground">
                    One
                  </Label>
                  <Input
                    id={`${w.key}-one`}
                    maxLength={40}
                    value={term.one}
                    onChange={(e) => setTerm(w.key, { one: e.target.value })}
                    className="h-10"
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor={`${w.key}-many`} className="text-xs text-muted-foreground">
                    Many
                  </Label>
                  <Input
                    id={`${w.key}-many`}
                    maxLength={40}
                    value={term.many}
                    onChange={(e) => setTerm(w.key, { many: e.target.value })}
                    className="h-10"
                  />
                </div>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {SUGGESTIONS[w.key]
                  .filter((s) => s.many !== term.many)
                  .slice(0, 4)
                  .map((s) => (
                    <button
                      key={s.many}
                      type="button"
                      onClick={() => setTerm(w.key, s)}
                      className="rounded-full border px-2.5 py-0.5 text-xs text-muted-foreground transition-colors hover:border-foreground/30 hover:text-foreground"
                    >
                      {s.many}
                    </button>
                  ))}
              </div>
            </fieldset>
          );
        })}
        <Choice
          question="How should times look?"
          value={setup.timeFormat}
          options={[
            { value: "12h", label: "2:30 PM" },
            { value: "24h", label: "14:30" },
          ]}
          onChange={(timeFormat) => updateSetup({ timeFormat })}
        />
      </div>
    </>
  );
}

function NamesStep({ answers, update }: { answers: Answers; update: (patch: Partial<Answers>) => void }) {
  const preset = presetFor(answers.setup.kind);
  const timezone = useMemo(() => browserTimeZone(), []);
  const examples: Record<string, [string, string]> = {
    course: ["Riverside University", "CS 101: Intro to Programming"],
    hackathon: ["Riverside Tech Club", "Spring Hack 2027"],
    accelerator: ["Riverside Ventures", "Founders Program"],
    internship: ["Riverside Foundation", "Summer Internships"],
    bootcamp: ["Riverside Academy", "Data Analytics Bootcamp"],
    volunteer: ["Riverside Food Bank", "Weekend Volunteers"],
  };
  const [orgExample, programExample] = examples[preset.kind] ?? ["Riverside University", "Civic Projects Fellowship"];

  return (
    <>
      <Heading title="Name your workspace" detail="Your team sees these names everywhere." />
      <div className="space-y-5">
        <div className="space-y-1.5">
          <Label htmlFor="organization">Organization name</Label>
          <Input
            id="organization"
            autoComplete="organization"
            autoFocus
            maxLength={200}
            value={answers.organizationName}
            onChange={(e) => update({ organizationName: e.target.value })}
            placeholder={orgExample}
            className="h-11"
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="program">Program name</Label>
          <Input
            id="program"
            maxLength={200}
            value={answers.programName}
            onChange={(e) => update({ programName: e.target.value })}
            placeholder={programExample}
            className="h-11"
          />
          <p className="text-xs text-muted-foreground">
            You can add more programs and cohorts later in Settings. Times follow {(timezone ?? "your time zone").replace(/_/g, " ")}, which you can
            change in settings.
          </p>
        </div>
      </div>
    </>
  );
}

function AccountStep({ answers, update }: { answers: Answers; update: (patch: Partial<Answers>) => void }) {
  const [showPassword, setShowPassword] = useState(false);
  return (
    <>
      <Heading
        title="Create your account"
        detail={`You'll manage ${answers.programName.trim() || "your program"} and can invite others once you're in.`}
      />
      <div className="space-y-5">
        <div className="space-y-1.5">
          <Label htmlFor="name">Your name</Label>
          <Input
            id="name"
            autoComplete="name"
            autoFocus
            maxLength={200}
            value={answers.name}
            onChange={(e) => update({ name: e.target.value })}
            className="h-11"
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="email">Email</Label>
          <Input
            id="email"
            type="email"
            autoComplete="email"
            value={answers.email}
            onChange={(e) => update({ email: e.target.value })}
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
              value={answers.password}
              onChange={(e) => update({ password: e.target.value })}
              className="h-11 pr-10"
            />
            <button
              type="button"
              onClick={() => setShowPassword(!showPassword)}
              aria-label={showPassword ? "Hide password" : "Show password"}
              className="absolute top-1/2 right-1.5 -translate-y-1/2 rounded-full p-1.5 text-muted-foreground hover:text-foreground"
            >
              {showPassword ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
            </button>
          </div>
          <p id="password-hint" className="text-xs text-muted-foreground">
            At least {MIN_PASSWORD} characters.
          </p>
        </div>
      </div>
    </>
  );
}

/** A short checklist while the workspace is made, ticking off what their answers set up. */
function Building({ answers, accent }: { answers: Answers; accent: string }) {
  const { terms, features } = answers.setup;
  const items = [
    `Creating ${answers.programName.trim() || "your program"}`,
    features.teams
      ? `Setting up ${lower(terms.participant.many)} and ${lower(terms.team.many)}`
      : `Setting up ${lower(terms.participant.many)}`,
    answers.starters && startersFor(answers).length > 0 ? "Adding your starter requirements" : "Preparing your requirements",
    "Arranging your dock",
  ];
  const [done, setDone] = useState(0);
  useEffect(() => {
    const timer = setInterval(() => setDone((d) => Math.min(d + 1, items.length)), 420);
    return () => clearInterval(timer);
  }, [items.length]);

  return (
    <div role="status" aria-live="polite" className="animate-in fade-in space-y-6 duration-300">
      <Heading title="Setting up your workspace" detail="Just a moment." />
      <ul className="space-y-3">
        {items.map((item, i) => (
          <li key={item} className="flex items-center gap-3 text-sm">
            <span
              className={cn(
                "flex size-6 items-center justify-center rounded-full transition-all duration-300",
                i < done ? "text-white" : "bg-muted text-muted-foreground",
              )}
              style={i < done ? { background: accent } : undefined}
            >
              {i < done ? (
                <Check className="size-3.5" />
              ) : i === done ? (
                <Loader2 className="size-3.5 animate-spin" />
              ) : null}
            </span>
            <span className={i <= done ? "text-foreground" : "text-muted-foreground"}>{item}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
