import { expect, test } from "@playwright/test";
import { open } from "./helpers";

type Result = { requirementId: string; status: string };
type Status = { status: string; results: Result[]; ruleResults?: unknown[] };

test("edit mode previews the status from the server without saving", async ({ page }) => {
  await open(page, "/signup");
  await page.getByRole("button", { name: "Explore the demo" }).click();
  await expect(page).toHaveURL(/\/admin$/);

  // Someone who can't meet exactly one requirement, so excusing it puts them back on track.
  const data = await (await page.request.get("/api/cohort")).json();
  const [id, status] = (Object.entries(data.statuses.participants) as [string, Status][]).find(
    ([, s]) =>
      !s.ruleResults?.length &&
      s.results.filter((r) => r.status === "cant_meet").length === 1 &&
      s.results.every((r) => r.status !== "at_risk"),
  )!;
  const requirement = data.requirements.find(
    (r: { id: string }) => r.id === status.results.find((r) => r.status === "cant_meet")!.requirementId,
  );

  await open(page, `/admin/participants/${id}`);
  const heading = page.getByRole("heading", { level: 1 });
  await expect(heading.getByText("Can't meet")).toBeVisible();

  await page.getByRole("button", { name: "Edit participant" }).click();
  await page.getByRole("listitem").filter({ hasText: requirement.name }).getByText("Excused").click();
  // The server works out the new status before anything is saved.
  await expect(heading.getByText("On track")).toBeVisible();

  await page.getByRole("button", { name: "Cancel" }).click();
  await expect(heading.getByText("Can't meet")).toBeVisible();
  await page.reload();
  await expect(heading.getByText("Can't meet")).toBeVisible();
});
