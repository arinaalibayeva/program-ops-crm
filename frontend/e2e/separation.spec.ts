import { expect, test } from "@playwright/test";
import { addParticipant, open, signUp, uniqueEmail } from "./helpers";

test("two organizations never see each other's data", async ({ browser }) => {
  // Two separate browsers, each signed in to its own organization.
  const a = await (await browser.newContext()).newPage();
  const b = await (await browser.newContext()).newPage();
  await signUp(a, { organization: "Alpha Org", email: uniqueEmail("alpha") });
  await signUp(b, { organization: "Beta Org", email: uniqueEmail("beta") });

  await addParticipant(a, "Alpha Person", uniqueEmail("alpha-person"));
  await open(a, "/admin/teams");
  await a.getByRole("button", { name: "New team" }).first().click();
  await a.getByLabel("Team name").fill("Alphas");
  await a.getByRole("button", { name: "Create team" }).click();
  await expect(a.getByRole("heading", { name: /Team Alphas/ })).toBeVisible();
  const alphaTeamUrl = a.url();

  // B sees none of it, even with the link to A's team.
  await open(b, "/admin/participants");
  await expect(b.getByText("Add your first participants")).toBeVisible();
  await expect(b.getByText("Alpha Person")).toHaveCount(0);
  await open(b, "/admin/teams");
  await expect(b.getByText("No teams yet")).toBeVisible();
  await open(b, new URL(alphaTeamUrl).pathname);
  await expect(b.getByText("Team not found.")).toBeVisible();

  // And neither sees the demo's sample data.
  await open(b, "/admin/participants");
  await expect(b.getByText("Andrei Farouk")).toHaveCount(0);
});
