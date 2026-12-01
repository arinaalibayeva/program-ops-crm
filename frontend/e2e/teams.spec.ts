import { expect, test } from "@playwright/test";
import { addParticipant, open, signUp, uniqueEmail } from "./helpers";

test("make a team, fill it, rename it and delete it", async ({ page }) => {
  await signUp(page, { organization: "Team Builders", email: uniqueEmail("teams") });
  await addParticipant(page, "Ada Lovelace", uniqueEmail("ada"));
  await addParticipant(page, "Grace Hopper", uniqueEmail("grace"));

  await open(page, "/admin/teams");
  await page.getByRole("button", { name: "New team" }).first().click();
  await page.getByLabel("Team name").fill("Otters");
  await page.getByRole("button", { name: "Create team" }).click();
  await expect(page.getByRole("heading", { name: /Team Otters/ })).toBeVisible();

  // Add both people from the team's own page.
  await page.getByRole("button", { name: "Change members" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByText("Ada Lovelace").click();
  await dialog.getByText("Grace Hopper").click();
  await dialog.getByRole("button", { name: "Save members" }).click();
  await expect(page.getByText("Members (2)")).toBeVisible();

  // Take one off again.
  await page.getByRole("button", { name: "Change members" }).click();
  await page.getByRole("dialog").getByText("Grace Hopper").click();
  await page.getByRole("dialog").getByRole("button", { name: "Save members" }).click();
  await expect(page.getByText("Members (1)")).toBeVisible();

  await page.getByRole("button", { name: "Rename" }).click();
  await page.getByLabel("Team name").fill("Herons");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByRole("heading", { name: /Team Herons/ })).toBeVisible();

  // Still there after a reload, so the backend saved it.
  await page.reload();
  await expect(page.getByRole("heading", { name: /Team Herons/ })).toBeVisible();
  await expect(page.getByText("Members (1)")).toBeVisible();

  await page.getByRole("button", { name: "Delete" }).click();
  await page.getByRole("button", { name: "Delete team" }).click();
  await expect(page).toHaveURL(/\/admin\/teams$/);
  await expect(page.getByText("No teams yet")).toBeVisible();
  // Its members stay in the program.
  await open(page, "/admin/participants");
  await expect(page.getByText("Ada Lovelace").first()).toBeVisible();
});
