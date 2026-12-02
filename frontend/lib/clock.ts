// How this organization writes times: "2:30 PM" or "14:30". Set from its setup
// when the cohort loads (lib/store.tsx), and read by every time formatter, so
// pages don't each need to pass it along.

import type { TimeFormat } from "./workspace";

let format: TimeFormat = "12h";

export function setTimeFormat(next: TimeFormat | undefined) {
  format = next ?? "12h";
}

export function timeFormat(): TimeFormat {
  return format;
}
