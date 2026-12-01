import { expect, test } from "@playwright/test";
import { PASSWORD, emailedLink, open, signUp, uniqueEmail } from "./helpers";

test("reset a forgotten password by email", async ({ page, browser }) => {
  const email = uniqueEmail("forgetful");
  await signUp(page, { organization: "Forgetful Org", email });

  const other = await (await browser.newContext()).newPage();
  await open(other, "/login");
  await other.getByRole("link", { name: "Forgot your password?" }).click();
  await expect(other.getByRole("heading", { name: "Reset your password" })).toBeVisible();
  await other.getByLabel("Email").fill(email);
  await other.getByRole("button", { name: "Email me a link" }).click();
  await expect(other.getByRole("heading", { name: "Check your email" })).toBeVisible();

  const newPassword = "an even longer password";
  await open(other, emailedLink(email, "/invite"));
  await other.getByLabel("Password", { exact: true }).fill(newPassword);
  await other.getByLabel("Same password again").fill(newPassword);
  await other.getByRole("button", { name: "Save password" }).click();
  await expect(other).toHaveURL(/\/admin$/);

  // The old password no longer works; the new one does.
  const fresh = await (await browser.newContext()).newPage();
  await open(fresh, "/login");
  await fresh.getByLabel("Email").fill(email);
  await fresh.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await fresh.getByRole("button", { name: "Sign in" }).click();
  await expect(fresh.getByRole("alert").filter({ hasText: "Email or password is incorrect." })).toBeVisible();
  await fresh.getByLabel("Password", { exact: true }).fill(newPassword);
  await fresh.getByRole("button", { name: "Sign in" }).click();
  await expect(fresh).toHaveURL(/\/admin$/);
});

test("asking for a reset says the same thing for unknown emails", async ({ page }) => {
  await open(page, "/forgot");
  await page.getByLabel("Email").fill("nobody@nowhere.example");
  await page.getByRole("button", { name: "Email me a link" }).click();
  await expect(page.getByRole("heading", { name: "Check your email" })).toBeVisible();
});
