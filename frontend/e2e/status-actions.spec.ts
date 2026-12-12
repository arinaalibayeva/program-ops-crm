import { expect, test } from "@playwright/test";
import { addParticipant, open, signUp, uniqueEmail } from "./helpers";

test("a new team isn't failing, and problems can be excused", async ({ page }) => {
  await signUp(page, { organization: "Status Org", email: uniqueEmail("status"), template: "Fellowship" });
  await addParticipant(page, "Ada Lovelace", uniqueEmail("ada"));
  await open(page, "/admin/teams");
  await page.getByRole("button", { name: "New team" }).first().click();
  await page.getByLabel("Team name").fill("Otters");
  await page.getByRole("button", { name: "Create team" }).click();

  // Empty: on track, not "can't meet".
  await expect(page.getByText("No members yet (needs 3)")).toBeVisible();

  await page.getByRole("button", { name: "Change members" }).click();
  await page.getByRole("dialog").getByText("Ada Lovelace").click();
  await page.getByRole("dialog").getByRole("button", { name: "Save members" }).click();
  // The requirement's row; the timeline also notes the change.
  const row = page
    .getByRole("listitem")
    .filter({ hasText: "1 of 3 members so far" })
    .filter({ has: page.getByRole("button", { name: "Excuse" }) });
  await expect(row).toBeVisible();
  await expect(row.getByRole("link", { name: "Remind" })).toHaveAttribute("href", /^mailto:/);

  await row.getByRole("button", { name: "Excuse" }).click();
  await page.getByLabel("Reason (optional)").fill("Small team agreed");
  await page.getByRole("dialog").getByRole("button", { name: "Excuse" }).click();
  await expect(page.getByText("Excused: Small team agreed")).toBeVisible();
  await page.reload();
  await page.getByRole("button", { name: "Undo excuse" }).click();
  await expect(row).toBeVisible();
});
