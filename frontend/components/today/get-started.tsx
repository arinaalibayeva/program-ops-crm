"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Check } from "lucide-react";
import { Card } from "@/components/ui/card";
import { hasReviewedRequirements } from "@/lib/onboarding";
import { useCohort } from "@/lib/store";
import { lower, useWorkspace } from "@/lib/workspace";
import { cn } from "@/lib/utils";

/**
 * First steps for a new organization, ticked off as they're done. Hidden once
 * there are participants, events and requirements, so an organization that's
 * up and running never sees it. Inviting the team is shown but optional.
 */
export function GetStarted() {
  const { data } = useCohort();
  const { terms, features } = useWorkspace();
  // Read after loading, since the server can't see this browser's storage.
  const [reviewed, setReviewed] = useState(false);
  useEffect(() => setReviewed(hasReviewedRequirements(data.cohort.id)), [data.cohort.id]);
  // A sign-up template adds requirements nobody has looked at yet, so that step
  // asks for a review instead of counting as done.
  const count = data.requirements.length;
  const example = data.requirements[0]?.name;
  const requirementsStep =
    count === 0
      ? {
          title: "Set requirements",
          detail: "Like attending 3 workshops, so you can see who's on track.",
          done: false,
        }
      : {
          title: "Review your requirements",
          detail: `You have ${count}${example ? `, like "${example}"` : ""}. Change or remove any that don't fit your program.`,
          done: reviewed,
        };
  const steps = [
    {
      title: `Add your first ${lower(terms.participant.many)}`,
      detail: `Add people one at a time, or import a spreadsheet${features.teams ? ` with their ${lower(terms.team.many)}` : ""}.`,
      href: "/admin/participants",
      done: data.enrollments.length > 0,
    },
    {
      title: "Schedule events",
      detail: `Workshops, meetings and deadlines. ${terms.participant.many} check in with a link.`,
      href: "/admin/events",
      done: data.events.length > 0,
    },
    { ...requirementsStep, href: "/admin/requirements" },
    {
      title: `Invite your ${lower(terms.staff.many)}`,
      detail: `Send them a link to sign in${features.teams ? ` and help look after ${lower(terms.team.many)}` : " and help run the program"}.`,
      href: "/admin/access",
      done: data.staff.length > 1,
    },
  ];
  if (steps.slice(0, 3).every((s) => s.done)) return null;

  return (
    <Card className="mb-5 gap-4 rounded-2xl px-5" data-tour="get-started">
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
