import { expect, test } from "@playwright/test";
import { open, signUp, uniqueEmail } from "./helpers";

test("start the next cohort, keeping the requirements", async ({ page }) => {
  await signUp(page, { organization: "Cohort Org", email: uniqueEmail("cohorts"), template: "Hackathon" });
  await open(page, "/admin/settings");
  await page.getByRole("button", { name: "Start next cohort" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Name").fill("Next Round");
  await dialog.getByRole("button", { name: "Start Next Round" }).click();

  await page.reload();
  await expect(page.getByLabel("Cohort name")).toHaveValue("Next Round");
  await open(page, "/admin/requirements");
  await expect(page.getByText("Submit your project").first()).toBeVisible();

  // Look back at the first cohort; nothing can be changed there.
  await open(page, "/admin/settings");
  await page.getByRole("listitem").filter({ hasText: "Fall" }).getByRole("button", { name: "View" }).click();
  await expect(page.getByText("a past cohort. Nothing here can be changed.")).toBeVisible();
  await expect(page.getByLabel("Cohort name")).toHaveValue(/Fall/);
  await expect(page.getByLabel("Cohort name")).toBeDisabled();

  await page.getByRole("button", { name: "Back to the current cohort" }).click();
  await expect(page.getByText("Nothing here can be changed")).toHaveCount(0);
  await expect(page.getByLabel("Cohort name")).toHaveValue("Next Round");
});
