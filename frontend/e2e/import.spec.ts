import { expect, test } from "@playwright/test";
import { open, signUp, uniqueEmail } from "./helpers";

test("import reads participant fields from the spreadsheet", async ({ page }) => {
  await signUp(page, { organization: "Import Org", email: uniqueEmail("import"), template: "Hackathon" });
  await open(page, "/admin/import");
  const csv = [
    "Name,Email,Team,Skills,T-shirt size",
    `Ada Lovelace,${uniqueEmail("ada")},Otters,Design; data,m`,
    `Grace Hopper,${uniqueEmail("grace")},,Juggling,Huge`,
  ].join("\n");
  await page.locator('input[type="file"]').setInputFiles({ name: "people.csv", mimeType: "text/csv", buffer: Buffer.from(csv) });

  // Columns named like the fields are matched by themselves, and values are tidied up.
  await expect(page.getByRole("cell", { name: "Design, Data" })).toBeVisible();
  await expect(page.getByRole("cell", { name: "M", exact: true })).toBeVisible();
  // Values that don't fit are left empty, with a note, instead of stopping the import.
  await expect(page.getByText(`"Juggling" isn't a Skills option; left empty`)).toBeVisible();
  await expect(page.getByText(`"Huge" isn't a T-shirt size option; left empty`)).toBeVisible();

  await page.getByRole("button", { name: "Import 2 participants" }).click();
  await expect(page.getByText("Imported 2 participants.")).toBeVisible();
  await open(page, "/admin/participants");
  await expect(page.getByRole("cell", { name: "Design, Data" })).toBeVisible();
});
