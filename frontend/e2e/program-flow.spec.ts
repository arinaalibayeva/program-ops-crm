import { expect, test } from "@playwright/test";
import { open } from "./helpers";

// The demo's story (lib/mock-data.ts): on Oct 19 most teams are fine, a few
// at risk, Ember and Horizon in trouble; Willow sorted itself out yesterday.
test("Today ranks who needs you", async ({ page }) => {
  await open(page, "/signup");
  await page.getByRole("button", { name: "Explore the demo" }).click();
  await expect(page).toHaveURL(/\/admin$/);

  const needs = page.getByRole("heading", { name: "Needs you" }).locator("..").locator("..");
  // Ember: late, nudged, still not sorted, so it's near the top with its next step.
  await expect(needs.getByText("Team Ember")).toBeVisible();
  await expect(needs.getByText(/still not sorted/).first()).toBeVisible();
  // Each team says in a sentence who's struggling and why.
  await expect(needs.getByText(/Behind on|is behind on|are behind on/).first()).toBeVisible();
  // The detail opens under the sentence, with each next step; a nudge can be marked sorted there.
  const ember = needs.getByRole("listitem").filter({ hasText: "Team Ember" }).first();
  await expect(ember.getByRole("button", { name: "Sorted", exact: true })).toHaveCount(0);
  await ember.getByRole("button", { expanded: false }).click();
  await expect(ember.getByRole("button", { name: "Sorted", exact: true }).first()).toBeVisible();
  // Not repeated in Your day.
  await expect(page.getByText("Nudges to check")).toHaveCount(0);
});

test("a team hands in from its own page, with no account", async ({ page, browser }) => {
  await open(page, "/signup");
  await page.getByRole("button", { name: "Explore the demo" }).click();
  await expect(page).toHaveURL(/\/admin$/);
  const data = await (await page.request.get("/api/cohort")).json();
  // Tide: research plan due Friday, not in yet.
  const tide = data.teams.find((t: { name: string }) => t.name === "Tide");

  const guest = await browser.newContext();
  const own = await guest.newPage();
  await own.goto(`/p/${tide.accessToken}`);
  await expect(own.getByRole("heading", { name: "Team Tide" })).toBeVisible();
  const plan = own.getByRole("listitem").filter({ hasText: "User research plan" });
  await plan.getByRole("button", { name: "Hand it in" }).click();
  await plan.getByLabel("Link").fill("https://docs.example.org/tide-plan");
  // Only someone on the team can hand in: the first member on the list.
  await plan.getByLabel("Your name").selectOption({ index: 1 });
  await plan.getByRole("button", { name: "Hand in" }).click();
  await expect(own.getByRole("link", { name: "What you handed in" })).toBeVisible();
  await guest.close();

  await open(page, `/admin/teams/${tide.id}`);
  await expect(page.getByRole("link", { name: /Handed in/ }).first()).toBeVisible();
  await expect(page.getByText("Handed in User research plan").first()).toBeVisible();
});

test("a partner opens beside the list, like a participant", async ({ page }) => {
  await open(page, "/signup");
  await page.getByRole("button", { name: "Explore the demo" }).click();
  await expect(page).toHaveURL(/\/admin$/);
  await page.goto("/admin/partners");
  const first = page.locator("tbody tr").first();
  const name = (await first.locator("td").first().innerText()).trim();
  await first.click();
  const panel = page.getByRole("complementary", { name });
  await expect(panel.getByText("Relationship")).toBeVisible();
  await expect(panel.getByText("Last contact")).toBeVisible();
  await panel.getByRole("button", { name: "Close" }).click();
  await expect(panel).toHaveCount(0);
});

test("problems across the program show on Requirements", async ({ page }) => {
  await open(page, "/signup");
  await page.getByRole("button", { name: "Explore the demo" }).click();
  await expect(page).toHaveURL(/\/admin$/);
  await page.goto("/admin/requirements");
  const across = page.getByRole("heading", { name: "Across the program" }).locator("..");
  // Nobody took attendance at the grader introductions yet.
  const row = across.getByRole("listitem").filter({ hasText: "Faculty grader introductions" });
  await expect(row).toBeVisible();
  await row.getByRole("button", { name: "Mark taken" }).click();
  await expect(row).toHaveCount(0);
  // The demo is shared by every test: put the sample back.
  expect((await page.request.post("/api/reset")).ok()).toBe(true);
});

test("a field rule can be changed after it's made", async ({ page }) => {
  await open(page, "/signup");
  await page.getByRole("button", { name: "Explore the demo" }).click();
  await expect(page).toHaveURL(/\/admin$/);
  await page.goto("/admin/requirements?rule=req-deposit");
  await page.getByRole("button", { name: "Edit", exact: true }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Field").selectOption({ label: "Location" });
  await dialog.getByLabel("If not, flag as").selectOption("late");
  await dialog.getByLabel("Reason shown").fill("No location yet");
  await dialog.getByRole("button", { name: "Save" }).click();
  await expect(dialog).toHaveCount(0);
  // Saved in the background: wait for the backend to have it.
  await expect.poll(async () => {
    const data = await (await page.request.get("/api/cohort")).json();
    return data.requirements.find((r: { id: string }) => r.id === "req-deposit").params;
  }).toEqual({ fieldId: "field-location", check: "filled", status: "late", message: "No location yet" });
  expect((await page.request.post("/api/reset")).ok()).toBe(true);
});

test("a shared link can be replaced, and the old one stops working", async ({ page, browser }) => {
  await open(page, "/signup");
  await page.getByRole("button", { name: "Explore the demo" }).click();
  await expect(page).toHaveURL(/\/admin$/);
  const before = await (await page.request.get("/api/cohort")).json();
  const team = before.teams.find((t: { name: string }) => t.name === "Willow");

  await open(page, `/admin/teams/${team.id}`);
  await page.getByRole("button", { name: "New link" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Replace it" }).click();
  await expect.poll(async () => {
    const after = await (await page.request.get("/api/cohort")).json();
    return after.teams.find((t: { id: string }) => t.id === team.id).accessToken;
  }).not.toBe(team.accessToken);

  const guest = await browser.newContext();
  const old = await guest.newPage();
  await old.goto(`/p/${team.accessToken}`);
  await expect(old.getByRole("heading", { name: "Team Willow" })).toHaveCount(0);
  await guest.close();
  expect((await page.request.post("/api/reset")).ok()).toBe(true);
});
