"use client";

import Link from "next/link";
import { ArrowRight, Check } from "lucide-react";
import { Card } from "@/components/ui/card";
import { useCohort } from "@/lib/store";
import { cn } from "@/lib/utils";

/**
 * First steps for a new organization, ticked off as they're done. Hidden once
 * there are participants, events and requirements, so an organization that's
 * up and running never sees it. Inviting the team is shown but optional.
 */
export function GetStarted() {
  const { data } = useCohort();
  const steps = [
    {
      title: "Add your first participants",
      detail: "Add people one at a time, or import a spreadsheet with their teams.",
      href: "/admin/participants",
      done: data.enrollments.length > 0,
    },
    {
      title: "Schedule events",
      detail: "Workshops, meetings and deadlines. Participants check in with a link.",
      href: "/admin/events",
      done: data.events.length > 0,
    },
    {
      title: "Set requirements",
      detail: "Like attending 3 workshops, so you can see who's on track.",
      href: "/admin/requirements",
      done: data.requirements.length > 0,
    },
    {
      title: "Invite your team",
      detail: "Send staff a link to sign in and help look after teams.",
      href: "/admin/access",
      done: data.staff.length > 1,
    },
  ];
  if (steps.slice(0, 3).every((s) => s.done)) return null;

  return (
    <Card className="mb-5 gap-4 rounded-2xl px-5">
      <div>
        <h2 className="text-lg font-semibold tracking-tight">Get started with {data.program.name}</h2>
        <p className="text-sm text-muted-foreground">
          Your space is ready. These steps fill in the rest of the app.
        </p>
      </div>
      <ol className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {steps.map((step, i) => (
          <li key={step.href}>
            <Link
              href={step.href}
              className={cn(
                "group flex h-full flex-col gap-1 rounded-xl border p-4 transition-colors hover:bg-muted",
                step.done && "bg-muted/50",
              )}
            >
              <span className="flex items-center gap-2 text-sm font-semibold">
                <span
                  className={cn(
                    "flex size-6 shrink-0 items-center justify-center rounded-full text-xs",
                    step.done ? "bg-primary text-primary-foreground" : "bg-muted text-muted-foreground",
                  )}
                >
                  {step.done ? <Check className="size-3.5" aria-label="Done" /> : i + 1}
                </span>
                <span className={cn(step.done && "text-muted-foreground line-through")}>{step.title}</span>
                <ArrowRight className="ml-auto size-4 text-muted-foreground opacity-0 transition-opacity group-hover:opacity-100" />
              </span>
              <span className="pl-8 text-xs text-muted-foreground">{step.detail}</span>
            </Link>
          </li>
        ))}
      </ol>
    </Card>
  );
}
