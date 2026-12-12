import { expect, test } from "@playwright/test";
import { open, signUp, uniqueEmail } from "./helpers";

// Made-up people, laid out like a sheet with a merged cell for each team.
test("a grouped table without headings is filled in, fixed by hand and imported", async ({ page }) => {
  await signUp(page, { organization: "Grouped Org", email: uniqueEmail("grouped"), template: "Hackathon" });
  await open(page, "/admin/import");
  await page.getByRole("tab", { name: /Paste a table/ }).click();
  const html = `<table>
    <tr><td rowspan="3">1</td><td rowspan="3">River Team</td><td>Ada Lovelace</td><td>${uniqueEmail("ada")}</td></tr>
    <tr><td>Grace Hoper</td><td>${uniqueEmail("grace")}</td></tr>
    <tr><td>Alan Turing</td><td>${uniqueEmail("alan")}</td></tr>
    <tr><td rowspan="2">2</td><td rowspan="2">Forest Team</td><td>Lin Wei</td><td>${uniqueEmail("lin")}</td></tr>
    <tr><td>Sam Roy</td><td>${uniqueEmail("sam")}</td></tr>
  </table>`;
  await page.getByLabel("Pasted table").evaluate((box, html) => {
    const data = new DataTransfer();
    data.setData("text/html", html);
    box.dispatchEvent(new ClipboardEvent("paste", { clipboardData: data, bubbles: true, cancelable: true }));
  }, html);
  await page.getByRole("button", { name: "Read table" }).click();

  // No heading row: the first person is kept, and every member has their team.
  await expect(page.getByText("The first row looked like data")).toBeVisible();
  await expect(page.getByLabel("Row 5, Group", { exact: true })).toHaveValue("Forest Team");
  await expect(page.getByLabel("Where “Group” goes")).toHaveValue("team");

  // Fixed by hand before importing: a typo, and a row taken out.
  await page.getByLabel("Row 2, Name").fill("Grace Hopper");
  await page.getByRole("button", { name: "Remove row 3" }).click();
  await expect(page.getByRole("cell", { name: "Grace Hopper" })).toBeVisible();

  await page.getByRole("button", { name: "Import 4 hackers" }).click();
  await expect(page.getByText("4 added, 0 updated.")).toBeVisible();
  await open(page, "/admin/teams");
  await expect(page.getByText("River Team").first()).toBeVisible();
  await expect(page.getByText("Forest Team").first()).toBeVisible();
});

test("the first row can be told to be headings, and filling in turned off", async ({ page }) => {
  await signUp(page, { organization: "Reread Org", email: uniqueEmail("reread"), template: "Fellowship" });
  await open(page, "/admin/import");
  await page.getByRole("tab", { name: /Paste a table/ }).click();
  await page
    .getByLabel("Pasted table")
    .fill(`Team\tStudent\tEmail\nRiver\tAda Lovelace\t${uniqueEmail("ada")}\n\tGrace Hopper\t${uniqueEmail("grace")}`);
  await page.getByRole("button", { name: "Read table" }).click();
  await expect(page.getByText(/so they.re filled in from their group/)).toBeVisible();
  await expect(page.getByLabel("Row 2, Team")).toHaveValue("River");

  await page.getByRole("switch", { name: "Fill in blank cells under a group" }).click();
  await expect(page.getByLabel("Row 2, Team")).toHaveValue("");
  await page.getByRole("switch", { name: "The first row is headings" }).click();
  await expect(page.getByLabel("Row 1, Column 1")).toHaveValue("Team");
});
