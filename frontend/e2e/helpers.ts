import { readFileSync } from "node:fs";
import { expect, type Page } from "@playwright/test";
import { MAIL_FILE } from "../playwright.config";

export const PASSWORD = "a long test password";

/** Opens a page and waits until it's ready to use, so clicks reach React rather than the bare HTML. */
export async function open(page: Page, path: string) {
  await page.goto(path);
  await page.waitForLoadState("networkidle");
}

/** A different email each run, so tests never clash over one. */
export function uniqueEmail(name: string): string {
  return `${name}-${Date.now()}-${Math.floor(Math.random() * 1e6)}@e2e.example`;
}

/** The newest link of this kind emailed to this address, like /invite/<token>. */
export function emailedLink(to: string, path: "/invite" | "/verify"): string {
  const mails = readFileSync(MAIL_FILE, "utf8").split("\n---\n").filter((m) => m.includes(`To: ${to}\n`));
  const found = mails.at(-1)?.match(new RegExp(`https?://[^\\s]+(${path}/\\S+)`));
  if (!found) throw new Error(`No ${path} link emailed to ${to}`);
  return found[1];
}

/** The sign-up questions' kinds of program; "Start blank" is the general one. */
const KINDS: Record<string, string> = {
  "Start blank": "Something else",
  Fellowship: "Fellowship",
  Hackathon: "Hackathon",
  Course: "University course",
};

/**
 * Signs up through the sign-up questions, keeping each kind's usual answers.
 * Words and features can be changed on the way with `answer`.
 */
export async function signUp(
  page: Page,
  {
    organization,
    email,
    template = "Start blank",
    tour = false,
    answer,
  }: {
    organization: string;
    email: string;
    template?: string;
    tour?: boolean;
    answer?: (step: "shape" | "words") => Promise<void>;
  },
) {
  const next = () => page.getByRole("button", { name: "Continue" }).click();
  await open(page, "/signup");
  await page.getByText(KINDS[template] ?? template, { exact: true }).click();
  await next();
  await expect(page.getByRole("heading", { name: "How does it work?" })).toBeVisible();
  await answer?.("shape");
  await next();
  await expect(page.getByRole("heading", { name: "What do you call them?" })).toBeVisible();
  await answer?.("words");
  await next();
  await page.getByLabel("Organization name").fill(organization);
  await page.getByLabel("Program name").fill(`${organization} Program`);
  await next();
  await page.getByLabel("Your name").fill("Test Founder");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: "Create workspace" }).click();
  await expect(page).toHaveURL(/\/admin$/);
  // The guided tour opens after signing up; most tests skip it.
  await expect(page.getByRole("dialog", { name: `Welcome to ${organization}` })).toBeVisible();
  if (!tour) await page.getByRole("button", { name: "Skip tour" }).click();
}

export async function addParticipant(page: Page, name: string, email: string) {
  await open(page, "/admin/participants");
  await page.getByRole("button", { name: "Add participant" }).first().click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Name").fill(name);
  await dialog.getByLabel("Email").fill(email);
  await dialog.getByRole("button", { name: "Add", exact: true }).click();
  await expect(page.getByText(name).first()).toBeVisible();
}
