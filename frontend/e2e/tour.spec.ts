import { expect, test } from "@playwright/test";
import { signUp, uniqueEmail } from "./helpers";

test("a new organization is shown around, clicking through the dock", async ({ page }) => {
  await signUp(page, { organization: "Tour Fellowship", email: uniqueEmail("tour"), tour: true });
  const tour = page.getByRole("dialog", { name: /./ }).filter({ has: page.locator("#tour-title") });
  await page.getByRole("button", { name: "Show me around" }).click();
  await expect(tour).toHaveAccessibleName("Your setup checklist");
  await page.keyboard.press("ArrowRight");
  await expect(tour).toHaveAccessibleName("This is your dock");
  await page.getByRole("button", { name: "Next", exact: true }).click();

  // Click steps wait for the real button, which still does its job.
  await expect(tour).toHaveAccessibleName("Start with your people");
  await page.locator('[data-tour="dock-people"]').click();
  await expect(tour).toHaveAccessibleName("Participants, teams and imports");
  await page.locator('[data-tour="dock-participants"]').click();
  await expect(page).toHaveURL(/\/admin\/participants$/);
  await expect(tour).toHaveAccessibleName("Add your participants");

  // Back goes to the start of the dock folder, so it opens again.
  await page.getByRole("button", { name: "Back", exact: true }).click();
  await expect(tour).toHaveAccessibleName("Start with your people");
  await page.getByRole("button", { name: "Show me" }).click();
  await page.getByRole("button", { name: "Show me" }).click();
  await expect(tour).toHaveAccessibleName("Add your participants");

  // Everything else is covered: clicking outside does nothing.
  await page.locator('[data-tour="dock-calendar"]').click({ force: true });
  await expect(page).toHaveURL(/\/admin\/participants$/);

  await page.getByRole("button", { name: "Next", exact: true }).click();
  await page.getByRole("button", { name: "Show me" }).click();
  await expect(page).toHaveURL(/\/admin\/events$/);
  await expect(tour).toHaveAccessibleName("Schedule events");

  // Escape ends it, and search starts it again.
  await page.keyboard.press("Escape");
  await expect(tour).toHaveCount(0);
  await page.keyboard.press("ControlOrMeta+k");
  await page.getByPlaceholder(/search/i).fill("tour");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("dialog", { name: "Welcome to Tour Fellowship" })).toBeVisible();
});
