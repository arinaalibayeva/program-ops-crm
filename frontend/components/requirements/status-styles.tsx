import type { Bucket } from "@/lib/requirement-insights";

// iOS status colours: red = late or can no longer meet it, orange = at risk, green = fine.
// Words always sit beside the colour, so nobody has to rely on colour alone.

export const SQUARE: Record<Bucket, string> = {
  missing: "bg-bad",
  at_risk: "bg-warn",
  ok: "bg-good/45",
};

// Statuses are words, not badges: weight carries how serious it is.
export const PILL: Record<Bucket, string> = {
  missing: "font-semibold",
  at_risk: "font-medium",
  ok: "",
};

export const CHIP: Record<Bucket, string> = {
  missing: "font-semibold",
  at_risk: "",
  ok: "",
};

export const TEXT: Record<Bucket, string> = {
  missing: "text-bad-ink",
  at_risk: "text-warn-ink",
  ok: "text-good-ink",
};

export const LABEL: Record<Bucket, string> = {
  missing: "Late",
  at_risk: "At risk",
  ok: "On track",
};

export function Pill({
  bucket,
  children,
}: {
  bucket: Bucket;
  children: React.ReactNode;
}) {
  return (
    <span
      className={`text-xs whitespace-nowrap text-foreground tabular-nums ${PILL[bucket]}`}
    >
      {children}
    </span>
  );
}
