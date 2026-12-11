import { expect, test } from "@playwright/test";
import { emailedLink, open, signUp, uniqueEmail } from "./helpers";

test("sign up with a template, then confirm the email", async ({ page }) => {
  const email = uniqueEmail("founder");
  await signUp(page, { organization: "Riverside Fellowship", email, template: "Fellowship" });

  // A new, empty organization with the template's requirements.
  await expect(page.getByText("Get started with Riverside Fellowship Program")).toBeVisible();
  // The template's requirements still need a look, so that step isn't ticked yet.
  const review = page.getByRole("link", { name: /Review your requirements/ });
  await expect(review).toBeVisible();
  await expect(review.getByLabel("Done")).toHaveCount(0);
  await open(page, "/admin/requirements");
  await expect(page.getByText("Attend 3 workshops").first()).toBeVisible();

  // No emails go out yet, so there's no reminder to confirm one.
  await expect(page.getByText("Confirm your email")).toHaveCount(0);
  // The link itself still works, for when they do.
  await open(page, emailedLink(email, "/verify"));
  await expect(page.getByRole("heading", { name: "Email confirmed" })).toBeVisible();
  await open(page, "/admin");
  await expect(page.getByText("Get started with")).toBeVisible();
  // Opening the Requirements page ticked it off.
  await expect(page.getByRole("link", { name: /Review your requirements/ }).getByLabel("Done")).toBeVisible();

  // The organization's name shows in the search menu and on Profile.
  await open(page, "/admin/profile");
  await expect(page.getByText("Riverside Fellowship", { exact: true })).toBeVisible();
});

test("sign-up mistakes are explained", async ({ page }) => {
  await open(page, "/signup");
  // Nothing chosen yet.
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Choose what you're running." })).toBeVisible();
  await page.getByText("Something else", { exact: true }).click();
  for (let i = 0; i < 3; i++) await page.getByRole("button", { name: "Continue" }).click();
  // The names step needs both names.
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Enter your organization's name." })).toBeVisible();
});

test("explore the demo without an account", async ({ page }) => {
  await open(page, "/signup");
  await page.getByRole("button", { name: "Explore the demo" }).click();
  await expect(page).toHaveURL(/\/admin$/);
  await open(page, "/admin/participants");
  await expect(page.getByText("Andrei Farouk").first()).toBeVisible();
});
