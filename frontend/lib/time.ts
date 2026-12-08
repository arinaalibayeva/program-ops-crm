// Dates and times where the program runs. Each organization has one time zone,
// and the backend sends "today" in it, so everyone sees the same date. These
// helpers do the same sums in the browser, for the clock line on the calendar
// and to notice when the date changes while a page is open.

/** The browser's own time zone, like "America/Los_Angeles", sent when signing up. */
export function browserTimeZone(): string | undefined {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || undefined;
  } catch {
    return undefined;
  }
}

/** Every time zone the browser knows, for choosing one in settings. */
export function allTimeZones(): string[] {
  try {
    return Intl.supportedValuesOf("timeZone");
  } catch {
    return ["UTC"];
  }
}

function parts(timeZone: string, date: Date) {
  const values = Object.fromEntries(
    new Intl.DateTimeFormat("en-US", {
      timeZone,
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      hourCycle: "h23",
    })
      .formatToParts(date)
      .map((p) => [p.type, p.value]),
  );
  return values as Record<"year" | "month" | "day" | "hour" | "minute", string>;
}

/** Today's date there, as YYYY-MM-DD. */
export function todayIn(timeZone: string, now = new Date()): string {
  const p = parts(timeZone, now);
  return `${p.year}-${p.month}-${p.day}`;
}

/** Minutes since midnight there, for the "now" line on the calendar. */
export function minutesNowIn(timeZone: string | undefined, now = new Date()): number {
  if (!timeZone) return now.getHours() * 60 + now.getMinutes();
  const p = parts(timeZone, now);
  return Number(p.hour) * 60 + Number(p.minute);
}

/** A readable name, like "Pacific Time (America/Los_Angeles)". */
export function timeZoneLabel(timeZone: string): string {
  try {
    const name = new Intl.DateTimeFormat("en-US", { timeZone, timeZoneName: "longGeneric" })
      .formatToParts(new Date())
      .find((p) => p.type === "timeZoneName")?.value;
    return name && name !== timeZone ? `${name} (${timeZone.replaceAll("_", " ")})` : timeZone;
  } catch {
    return timeZone;
  }
}

/** A short name, like "Pacific Time", or the zone itself when there's no common name. */
export function timeZoneName(timeZone: string): string {
  try {
    const name = new Intl.DateTimeFormat("en-US", { timeZone, timeZoneName: "longGeneric" })
      .formatToParts(new Date())
      .find((p) => p.type === "timeZoneName")?.value;
    if (timeZone === "UTC") return "UTC";
    return name && !name.startsWith("GMT") ? name : timeZone.replaceAll("_", " ");
  } catch {
    return timeZone;
  }
}

/** The program's offset from UTC right now, like "UTC+1" or "UTC-7:30", or nothing without a zone. */
export function timesAreIn(timeZone: string | undefined): string | undefined {
  if (!timeZone) return undefined;
  try {
    const offset = new Intl.DateTimeFormat("en-US", { timeZone, timeZoneName: "shortOffset" })
      .formatToParts(new Date())
      .find((p) => p.type === "timeZoneName")?.value;
    return offset ? offset.replace(/^GMT/, "UTC") : timeZone;
  } catch {
    return timeZone;
  }
}
