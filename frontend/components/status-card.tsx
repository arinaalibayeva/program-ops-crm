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
import { lastReminder, reminderEmails, reminderHref } from "@/lib/reminders";
import { useCohort } from "@/lib/store";
import type { Requirement, RequirementResult, Status, SubjectStatus } from "@/lib/types";

function Row({
  href,
  name,
  reason,
  status,
  children,
}: {
  href: string;
  name: string;
  reason: string;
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
  const { data, addNudge, setExemption } = useCohort();
  const [excusing, setExcusing] = useState(false);
  const [reason, setReason] = useState("");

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
  if (result.status !== "at_risk" && result.status !== "missing") return null;

  const emails = reminderEmails(data, req.scope, subjectId);
  const reminded = lastReminder(data, subjectId, req.id);

  return (
    <>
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
          if (!open) setReason("");
        }}
      >
        <DialogContent className="sm:max-w-md">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              setExemption(req.id, subjectId, reason);
              setExcusing(false);
              setReason("");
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
            <DialogFooter>
              <Button type="submit">Excuse</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </>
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
                  status={result.status}
                >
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
                      >
                        Mark done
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
