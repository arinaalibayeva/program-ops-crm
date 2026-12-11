import { expect, test, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import path from "node:path";
import { open, signUp, uniqueEmail } from "./helpers";

// The same made-up program saved every way it can be brought in (see
// backend/tests/fixtures/import): uploaded through the page as a person would.
const SAMPLES = path.join(__dirname, "..", "..", "backend", "tests", "fixtures", "import");

async function upload(page: Page, file: string) {
  await open(page, "/admin/import");
  await page.getByLabel("Choose a file").setInputFiles(path.join(SAMPLES, file));
}

async function importAs(page: Page, kind: "Fellows" | "Teams" | "Events", button: string, result: string) {
  await expect(page.getByRole("radio", { name: kind })).toHaveAttribute("aria-checked", "true");
  await page.getByRole("button", { name: button }).click();
  await expect(page.getByText(result)).toBeVisible();
}

const PEOPLE = [
  "people.csv", "people-european.csv", "people.tsv", "people-pipes.txt", "people-notion.csv",
  "people-airtable.csv", "people.json", "people-airtable.json",
];
const EVENTS = [
  "events.csv", "events-european.csv", "events.tsv", "events-notion.csv", "events.json",
  "events-google-calendar.csv", "events-outlook.csv",
];

for (const file of PEOPLE) {
  test(`people from ${file}`, async ({ page }) => {
    await signUp(page, { organization: `People ${file}`, email: uniqueEmail("people"), template: "Fellowship" });
    await upload(page, file);
    await importAs(page, "Fellows", "Import 6 fellows", "6 added, 0 updated.");
    await page.getByRole("link", { name: "See your fellows" }).click();
    await expect(page.getByRole("button", { name: "Lucía Ferrante" })).toBeVisible();
    await expect(page.getByRole("row", { name: /Priya Natarajan/ }).getByText("No email")).toBeVisible();
  });
}

for (const file of EVENTS) {
  test(`events from ${file}`, async ({ page }) => {
    await signUp(page, { organization: `Events ${file}`, email: uniqueEmail("events"), template: "Fellowship" });
    await upload(page, file);
    await expect(page.getByRole("cell", { name: "Sep 14, 2026 · 17:00–19:00" })).toBeVisible();
    await importAs(page, "Events", "Import 4 events", "4 added, 0 updated.");
  });
}

for (const file of ["teams.csv", "teams.tsv", "teams-airtable.json"]) {
  test(`teams from ${file}, after the people`, async ({ page }) => {
    await signUp(page, { organization: `Teams ${file}`, email: uniqueEmail("teams"), template: "Fellowship" });
    await upload(page, "people.csv");
    await importAs(page, "Fellows", "Import 6 fellows", "6 added, 0 updated.");
    await upload(page, file);
    await page.getByRole("radio", { name: "Teams" }).click();
    // The members are the people just imported, not new ones.
    await expect(page.getByText(/New fellows:/)).toHaveCount(0);
    await page.getByRole("button", { name: /^Import \d teams?$/ }).click();
    // teams.tsv names its teams by project, so they're new; the others are the
    // teams the people were already put in, given their projects.
    await expect(page.getByText(file === "teams.tsv" ? "3 added, 0 updated." : "0 added, 3 updated.")).toBeVisible();
  });
}

test("a workbook with a tab each for people, teams and the schedule", async ({ page }) => {
  await signUp(page, { organization: "Workbook Org", email: uniqueEmail("workbook"), template: "Fellowship" });
  await upload(page, "program.xlsx");
  await expect(page.getByRole("tab", { name: "Students (6)" })).toHaveAttribute("aria-selected", "true");
  await importAs(page, "Fellows", "Import 6 fellows", "6 added, 0 updated.");

  await upload(page, "program.xlsx");
  await page.getByRole("tab", { name: "Teams (3)" }).click();
  // Everyone is already in their team from the first tab; this gives the teams their projects.
  await expect(page.getByText("Project: River Cleanup Map")).toBeVisible();
  await importAs(page, "Teams", "Import 3 teams", "0 added, 3 updated.");

  await upload(page, "program.xlsx");
  await page.getByRole("tab", { name: "Schedule (4)" }).click();
  await expect(page.getByRole("cell", { name: "Dec 4, 2026 · 13:00–17:00" })).toBeVisible();
  await importAs(page, "Events", "Import 4 events", "4 added, 0 updated.");

  await open(page, "/admin/teams");
  await expect(page.getByRole("link", { name: /Otters/ }).first()).toBeVisible();
});

test("a table copied from a Google Doc or Notion page and pasted", async ({ page }) => {
  await signUp(page, { organization: "Doc Paste Org", email: uniqueEmail("docpaste"), template: "Fellowship" });
  await open(page, "/admin/import");
  await page.getByRole("tab", { name: /Paste a table/ }).click();
  const html = readFileSync(path.join(SAMPLES, "people-google-doc.html"), "utf8");
  await page.getByLabel("Pasted table").evaluate((box, html) => {
    const data = new DataTransfer();
    data.setData("text/html", html);
    data.setData("text/plain", "Name Email Team (as plain text, without the cells)");
    box.dispatchEvent(new ClipboardEvent("paste", { clipboardData: data, bubbles: true, cancelable: true }));
  }, html);
  await expect(page.getByLabel("Pasted table")).toHaveValue(/^Name\tEmail\tTeam\nMaya Lindgren\tmaya@example.edu\tOtters/);
  await page.getByRole("button", { name: "Read table" }).click();
  await importAs(page, "Fellows", "Import 6 fellows", "6 added, 0 updated.");
});
