import { expect, test } from "@playwright/test";
import { open, signUp, uniqueEmail } from "./helpers";

test("a file in its own layout is matched to the program's fields", async ({ page }) => {
  await signUp(page, { organization: "Import Org", email: uniqueEmail("import"), template: "Hackathon" });
  await open(page, "/admin/import");
  const csv = [
    "Name,Email,Team,Skills,T-shirt size",
    `Ada Lovelace,${uniqueEmail("ada")},Otters,Design; data,m`,
    `Grace Hopper,${uniqueEmail("grace")},,Juggling,Huge`,
  ].join("\n");
  await page.getByLabel("Choose a file").setInputFiles({ name: "people.csv", mimeType: "text/csv", buffer: Buffer.from(csv) });

  // Columns named like the fields are matched by themselves, and values are tidied up.
  await expect(page.getByLabel("Where “Skills” goes")).toHaveValue(/^field:/);
  await expect(page.getByRole("cell", { name: "Design, Data" })).toBeVisible();
  // Values that aren't choices yet become choices, listed before importing.
  await expect(page.getByText("New choices for Skills: Juggling")).toBeVisible();
  await expect(page.getByText("New choices for T-shirt size: Huge")).toBeVisible();

  await page.getByRole("button", { name: "Import 2 hackers" }).click();
  await expect(page.getByText("2 added, 0 updated.")).toBeVisible();
  await open(page, "/admin/participants");
  await expect(page.getByRole("cell", { name: "Design, Data" })).toBeVisible();
});

test("a messy list is read as it is, and importing it again changes nothing", async ({ page }) => {
  await signUp(page, { organization: "Messy List Org", email: uniqueEmail("messy"), template: "Fellowship" });
  await open(page, "/admin/import");
  await page.getByRole("button", { name: "Try a sample list" }).click();

  // First and last name make the name; other columns become typed fields.
  await expect(page.getByLabel("Where “First Name” goes")).toHaveValue("first_name");
  await expect(page.getByLabel("Where “Group” goes")).toHaveValue("team");
  await expect(page.getByLabel("Where “Start Date” goes")).toHaveValue("new:date");
  await expect(page.getByLabel("Where “Paid deposit” goes")).toHaveValue("new:checkbox");
  await expect(page.getByText("New field “Major”")).toBeVisible();
  await expect(page.getByRole("tab", { name: "5 new" })).toBeVisible();
  // Someone without an email is still added, with a note.
  await expect(page.getByText("No email, so they can't check in by email yet")).toBeVisible();
  await expect(page.getByText("Same email as row 6")).toBeVisible();

  // A column can be left out.
  await page.getByLabel("Where “Notes” goes").selectOption("skip");
  await expect(page.getByText("New field “Notes”")).toHaveCount(0);

  await page.getByRole("button", { name: "Import 5 fellows" }).click();
  await expect(page.getByText("5 added, 0 updated, 1 skipped.")).toBeVisible();

  await page.getByRole("button", { name: "Try a sample list" }).click();
  await page.getByLabel("Where “Notes” goes").selectOption("skip");
  await expect(page.getByRole("tab", { name: "5 unchanged" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Import 0 fellows" })).toBeDisabled();
});

test("a table pasted from a spreadsheet", async ({ page }) => {
  await signUp(page, { organization: "Paste Org", email: uniqueEmail("paste"), template: "Fellowship" });
  await open(page, "/admin/import");
  await page.getByRole("tab", { name: /Paste a table/ }).click();
  await page.getByLabel("Pasted table").fill(`Student\tE-mail\tCity\nMaya Lindgren\t${uniqueEmail("maya")}\tOslo`);
  await page.getByRole("button", { name: "Read table" }).click();
  await expect(page.getByLabel("Where “Student” goes")).toHaveValue("name");
  await page.getByRole("button", { name: "Import 1 fellow" }).click();
  await expect(page.getByText("1 added, 0 updated.")).toBeVisible();
});

test("teams from a row-per-person list, opened from the Teams page", async ({ page }) => {
  await signUp(page, { organization: "Teams Import Org", email: uniqueEmail("teams"), template: "Fellowship" });
  await open(page, "/admin/teams");
  await page.getByRole("link", { name: "Import" }).first().click();
  await page.getByRole("tab", { name: /Paste a table/ }).click();
  await page
    .getByLabel("Pasted table")
    .fill("Project_Name\tStudent_Name\nRiver Cleanup\tAda Lovelace\nRiver Cleanup\tGrace Hopper\nFood Bank App\tAlan Turing");
  await page.getByRole("button", { name: "Read table" }).click();

  // Opened from Teams, so it's read as teams: a project column names them.
  await expect(page.getByRole("radio", { name: "Teams" })).toHaveAttribute("aria-checked", "true");
  await expect(page.getByLabel("Where “Project_Name” goes")).toHaveValue("team_name");
  await expect(page.getByText("New fellows: Ada Lovelace, Grace Hopper")).toBeVisible();
  await page.getByRole("button", { name: "Import 2 teams" }).click();
  await expect(page.getByText("2 added, 0 updated.")).toBeVisible();
  await page.getByRole("link", { name: "See your teams" }).click();
  await expect(page.getByRole("link", { name: /River Cleanup/ }).first()).toBeVisible();
});

test("a schedule becomes events, with the date order switchable", async ({ page }) => {
  await signUp(page, { organization: "Events Import Org", email: uniqueEmail("events"), template: "Fellowship" });
  await open(page, "/admin/import");
  await page.getByRole("tab", { name: /Paste a table/ }).click();
  await page
    .getByLabel("Pasted table")
    .fill("Session\tDate\tTime\tRoom\nKickoff\t03/04/2027\t5-7pm\tHall A\nWorkshop\t05/06/2027\t2pm\tLab 2");
  await page.getByRole("button", { name: "Read table" }).click();
  await expect(page.getByRole("radio", { name: "Events" })).toHaveAttribute("aria-checked", "true");
  await expect(page.getByRole("cell", { name: "Mar 4, 2027 · 17:00–19:00" })).toBeVisible();

  await page.getByRole("button", { name: "Read as day/month/year instead" }).click();
  await expect(page.getByRole("cell", { name: "Apr 3, 2027 · 17:00–19:00" })).toBeVisible();
  await page.getByRole("button", { name: "Import 2 events" }).click();
  await expect(page.getByText("2 added, 0 updated.")).toBeVisible();
  await page.getByRole("link", { name: "See the calendar" }).click();
  await expect(page.getByText("Kickoff").first()).toBeVisible();
});

test("partners from a row-per-contact list, opened from the Partners page", async ({ page }) => {
  await signUp(page, { organization: "Partner Import Org", email: uniqueEmail("partners"), template: "Fellowship" });
  await open(page, "/admin/partners");
  await page.getByRole("link", { name: "Import" }).first().click();
  const csv = [
    "Organization,Website,Stage,Contact name,Title,Email",
    "River Trust,rivertrust.org,Signed,Ana Ruiz,Director,ana@rivertrust.org",
    "River Trust,,,Ben Ode,Volunteer lead,ben@rivertrust.org",
    "Hill Garden,hillgarden.org,lead,Cy Park,,cy@hillgarden.org",
  ].join("\n");
  await page.getByLabel("Choose a file").setInputFiles({ name: "partners.csv", mimeType: "text/csv", buffer: Buffer.from(csv) });

  // Read as partners: a row per contact, put together by organization.
  await expect(page.getByRole("radio", { name: "Partners" })).toHaveAttribute("aria-checked", "true");
  await expect(page.getByLabel("Where “Contact name” goes")).toHaveValue("contact_name");
  await expect(page.getByText("New contacts: Ana Ruiz, Ben Ode")).toBeVisible();
  await page.getByRole("button", { name: "Import 2 partners" }).click();
  await expect(page.getByText("2 added, 0 updated.")).toBeVisible();
  await page.getByRole("link", { name: "See your partners" }).click();

  await page.locator("tbody tr").filter({ hasText: "River Trust" }).click();
  const panel = page.getByRole("complementary", { name: "River Trust" });
  await expect(panel.getByText("Ana Ruiz")).toBeVisible();
  await expect(panel.getByText("Ben Ode")).toBeVisible();
});
