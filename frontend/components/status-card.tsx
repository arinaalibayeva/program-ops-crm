"use client";

import { useState } from "react";
import Link from "next/link";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button, buttonVariants } from "@/components/ui/button";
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
import { StatusBadge } from "@/components/status-badge";
import { formatDate } from "@/lib/format";
import { lastReminder, openNudge, reminderEmails, reminderHref } from "@/lib/reminders";
import { needsAttention } from "@/lib/requirements";
import { useCohort } from "@/lib/store";
import { cn } from "@/lib/utils";
import type { Requirement, RequirementResult, Status, SubjectStatus } from "@/lib/types";

function Row({
  href,
  name,
  reason,
  nextStep,
  status,
  children,
}: {
  href: string;
  name: string;
  reason: string;
  nextStep?: string;
  status: Status;
  children?: React.ReactNode;
}) {
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-2.5">
      <div className="min-w-0">
        <Link href={href} className="text-sm font-medium hover:underline">
          {name}
        </Link>
        <div className="text-xs text-muted-foreground">{reason}</div>
        {nextStep && <div className="text-xs text-foreground">Next: {nextStep}</div>}
      </div>
      <div className="flex shrink-0 flex-wrap items-center justify-end gap-2">
        {children}
        <StatusBadge status={status} />
      </div>
    </li>
  );
}

/**
 * What to do about a requirement that isn't going well: remind the people
 * concerned, or excuse them. An excused one can be taken back.
 */
function NextSteps({
  req,
  result,
  subjectId,
}: {
  req: Requirement;
  result: RequirementResult;
  subjectId: string;
}) {
  const { data, addNudge, closeNudge, setExemption } = useCohort();
  const [excusing, setExcusing] = useState(false);
  const [reason, setReason] = useState("");
  const [until, setUntil] = useState("");

  if (result.excused) {
    return (
      <button
        type="button"
        onClick={() => setExemption(req.id, subjectId, undefined)}
        className="text-xs underline-offset-2 hover:underline"
      >
        Undo excuse
      </button>
    );
  }
  if (!needsAttention(result.status)) return null;

  const emails = reminderEmails(data, req.scope, subjectId);
  const reminded = lastReminder(data, subjectId, req.id);
  const waiting = openNudge(data, subjectId, req.id);

  return (
    <>
      {waiting && (
        <span
          className={cn(
            "text-xs",
            waiting.outcome === "escalated" ? "font-medium text-bad-ink" : "text-muted-foreground",
          )}
        >
          {waiting.outcome === "escalated"
            ? `Not sorted after the nudge on ${formatDate(waiting.sentOn)}`
            : waiting.followUpOn && `Follow up ${formatDate(waiting.followUpOn)}`}
          <button
            type="button"
            onClick={() => closeNudge(waiting.id)}
            className="ml-1.5 underline-offset-2 hover:underline"
          >
            Sorted
          </button>
        </span>
      )}
      {emails.length > 0 && (
        <a
          href={reminderHref(emails, `Reminder: ${req.name}`, result.reason)}
          onClick={() => addNudge(subjectId, req.id)}
          title={reminded ? `Reminder opened ${formatDate(reminded)}` : undefined}
          className={buttonVariants({ size: "xs", variant: "outline" })}
        >
          {reminded ? "Remind again" : "Remind"}
        </a>
      )}
      <Button size="xs" variant="ghost" onClick={() => setExcusing(true)}>
        Excuse
      </Button>
      <Dialog
        open={excusing}
        onOpenChange={(open) => {
          setExcusing(open);
          if (!open) {
            setReason("");
            setUntil("");
          }
        }}
      >
        <DialogContent className="sm:max-w-md">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              setExemption(req.id, subjectId, reason, until || undefined);
              setExcusing(false);
              setReason("");
              setUntil("");
            }}
            className="space-y-4"
          >
            <DialogHeader>
              <DialogTitle>Excuse from {req.name}?</DialogTitle>
              <DialogDescription>
                It counts as met and stops showing as a problem. You can undo it any time.
              </DialogDescription>
            </DialogHeader>
            <div className="space-y-1.5">
              <Label htmlFor={`excuse-${req.id}`}>Reason (optional)</Label>
              <Input
                id={`excuse-${req.id}`}
                value={reason}
                maxLength={500}
                onChange={(e) => setReason(e.target.value)}
                placeholder="e.g. Medical leave, agreed with partner"
                autoFocus
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor={`excuse-until-${req.id}`}>Until (optional)</Label>
              <Input
                id={`excuse-until-${req.id}`}
                type="date"
                value={until}
                min={data.today}
                onChange={(e) => setUntil(e.target.value)}
              />
              <p className="text-xs text-muted-foreground">
                Leave empty to excuse them for good. After this day it counts again.
              </p>
            </div>
            <DialogFooter>
              <Button type="submit">Excuse</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </>
  );
}

/** The latest work they handed in from their own page, as a link. */
function Handed({ req, subjectId }: { req: string; subjectId: string }) {
  const { data } = useCohort();
  const last = (data.submissions ?? [])
    .filter((x) => x.requirementId === req && x.subjectId === subjectId)
    .at(-1);
  if (!last) return null;
  const label = `Handed in ${formatDate(last.submittedOn)}`;
  return last.url ? (
    <a href={last.url} target="_blank" rel="noreferrer" className="text-xs underline underline-offset-2">
      {label}
    </a>
  ) : (
    <span className="text-xs text-muted-foreground" title={last.text}>
      {label}
    </span>
  );
}

/** Why a participant or team has the status it has, with what to do next. */
export function StatusCard({
  subjectId,
  status,
}: {
  subjectId: string;
  status: SubjectStatus;
}) {
  const { data, toggleCompletion } = useCohort();
  const rules = status.ruleResults ?? [];
  const explained = new Set([
    ...status.results.map((r) => r.reason),
    ...rules.map((r) => r.reason),
  ]);
  // Worked out from the team's members rather than one requirement of its own.
  const others = status.flags.filter((flag) => !explained.has(flag));
  const empty =
    status.results.length === 0 && rules.length === 0 && others.length === 0;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Requirements</CardTitle>
      </CardHeader>
      <CardContent className="px-0">
        {empty ? (
          <p className="px-4 text-sm text-muted-foreground">
            Nothing to meet yet.{" "}
            <Link href="/admin/requirements" className="underline">
              Add a requirement
            </Link>
          </p>
        ) : (
          <ul className="divide-y">
            {status.results.map((result) => {
              const req = data.requirements.find(
                (r) => r.id === result.requirementId,
              );
              if (!req) return null;
              const done = data.completions.some(
                (c) => c.requirementId === req.id && c.subjectId === subjectId,
              );
              return (
                <Row
                  key={req.id}
                  href={`/admin/requirements/${req.id}`}
                  name={req.name}
                  reason={result.reason}
                  nextStep={result.nextStep}
                  status={result.status}
                >
                  <Handed req={req.id} subjectId={subjectId} />
                  <NextSteps req={req} result={result} subjectId={subjectId} />
                  {/* One control: mark it done, or take it back if it was ticked by mistake. */}
                  {req.type === "complete_by" &&
                    !result.excused &&
                    (done ? (
                      <button
                        type="button"
                        onClick={() => toggleCompletion(req.id, subjectId)}
                        className="text-xs underline-offset-2 hover:underline"
                      >
                        Undo
                      </button>
                    ) : (
                      <Button
                        size="xs"
                        variant="outline"
                        onClick={() => toggleCompletion(req.id, subjectId)}
                        title={result.status === "late" ? "Count it as handed in, late" : undefined}
                      >
                        {result.status === "late" ? "Accept late" : "Mark done"}
                      </Button>
                    ))}
                </Row>
              );
            })}
            {rules.map((rule) => {
              const calculationId = data.rules.find(
                (r) => r.id === rule.ruleId,
              )?.calculationId;
              return (
                <Row
                  key={rule.ruleId}
                  href={`/admin/requirements/${rule.ruleId}`}
                  name={
                    data.calculations.find((c) => c.id === calculationId)
                      ?.label ?? "Flag"
                  }
                  reason={rule.reason}
                  nextStep={rule.nextStep}
                  status={rule.status}
                />
              );
            })}
            {others.map((flag) => (
              <li key={flag} className="px-4 py-2.5 text-sm">
                {flag}
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
