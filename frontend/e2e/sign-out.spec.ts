import { expect, test } from "@playwright/test";
import { PASSWORD, open, signUp, uniqueEmail } from "./helpers";

test("signing out from any page, then in as someone else", async ({ page }) => {
  const first = uniqueEmail("first");
  await signUp(page, { organization: "First Account Org", email: first });
  await signUp(page, { organization: "Second Account Org", email: uniqueEmail("second") });

  // The bottom bar has it on every page.
  await open(page, "/admin/events");
  await page.getByRole("navigation", { name: "Main" }).getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/login/);
  // Signed out for real: the app sends you back to sign in.
  await page.goto("/admin");
  await expect(page).toHaveURL(/\/login/);

  await page.getByLabel("Email").fill(first);
  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/admin/);
  await open(page, "/admin/settings");
  await expect(page.getByLabel("Organization name")).toHaveValue("First Account Org");
});
