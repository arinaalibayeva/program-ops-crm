import { expect, test } from "@playwright/test";
import { signUp, uniqueEmail } from "./helpers";

test("the sign-up answers shape the workspace, and settings can change them", async ({ page }) => {
  await signUp(page, {
    organization: "Riverside CS",
    email: uniqueEmail("course"),
    template: "Course",
    answer: async (step) => {
      if (step === "shape") await page.getByText("No, on their own").click();
      if (step === "words") await page.getByText("14:30").click();
    },
  });

  // The course's words, no teams and no partners.
  await expect(page.getByText("Add your first students")).toBeVisible();
  await expect(page.getByText("Invite your TAs")).toBeVisible();
  const dock = page.locator('[data-tour="dock"]');
  await expect(dock.locator('[data-tour="dock-partners"]')).toHaveCount(0);
  await dock.locator('[data-tour="dock-people"]').click();
  await expect(page.locator('[data-tour="dock-participants"]')).toHaveText("Students");
  await expect(page.locator('[data-tour="dock-teams"]')).toHaveCount(0);

  // Without teams, the course's team rules became individual ones.
  const data = await (await page.request.get("/api/cohort")).json();
  expect(data.organization.setup.features).toEqual({ teams: false, partners: false, forms: true });
  expect(data.organization.setup.timeFormat).toBe("24h");
  expect(data.requirements.every((r: { scope: string }) => r.scope === "participant")).toBe(true);

  // Settings turn partners on, under the course's word for them.
  await page.goto("/admin/settings");
  await page.getByRole("switch", { name: "Partners" }).click();
  await page.getByRole("button", { name: "Save workspace" }).click();
  await expect(page.getByText("Saved", { exact: true })).toBeVisible();
  await expect(page.locator('[data-tour="dock-partners"]')).toHaveText("Clients");
});
