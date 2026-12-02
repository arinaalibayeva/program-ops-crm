import { expect, test } from "@playwright/test";
import { signUp, uniqueEmail } from "./helpers";

test("an organization runs two programs and switches between them", async ({ page }) => {
  await signUp(page, { organization: "Two Programs Org", email: uniqueEmail("programs"), template: "Fellowship" });

  await page.goto("/admin/settings");
  const first = await page.getByLabel("Program name").inputValue();
  await page.getByRole("button", { name: "New program" }).click();
  await page.getByLabel("Name", { exact: true }).fill("Summer Course");
  await page.getByRole("button", { name: "Add and open" }).click();

  // The whole app now works in the new program.
  await expect(page.getByLabel("Program name")).toHaveValue("Summer Course");
  await expect(page.getByText("Summer Course · open")).toBeVisible();

  // A change here saves (as a small patch reply) and stays after a reload.
  await page.getByLabel("Program name").fill("Summer Course 2027");
  await page.getByRole("button", { name: "Save changes" }).click();
  await page.reload();
  await expect(page.getByLabel("Program name")).toHaveValue("Summer Course 2027");

  // Back to the first program, untouched.
  await page.getByRole("button", { name: "Switch" }).click();
  await expect(page.getByLabel("Program name")).toHaveValue(first);
});

