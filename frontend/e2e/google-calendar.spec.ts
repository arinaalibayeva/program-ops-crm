import { expect, test } from "@playwright/test";
import { open, signUp, uniqueEmail } from "./helpers";

test("connecting Google Calendar sends the manager to Google, and coming back says how it went", async ({ page }) => {
  await signUp(page, { organization: "Google Org", email: uniqueEmail("google") });
  await open(page, "/admin/events");
  await page.getByRole("button", { name: "Add to calendar" }).click();
  await expect(page.getByText("Changes here show up in Google within seconds.")).toBeVisible();

  // Stop at Google's door: the tests don't sign in to a real Google account.
  let asked: URL | undefined;
  await page.route("https://accounts.google.com/**", (route) => {
    asked = new URL(route.request().url());
    return route.fulfill({ body: "Google" });
  });
  await page.getByRole("button", { name: "Connect Google Calendar" }).click();
  await expect.poll(() => asked?.searchParams.get("client_id")).toBe("e2e-client-id");
  expect(asked?.searchParams.get("redirect_uri")).toBe("http://localhost:3020/api/google/callback");
  expect(asked?.searchParams.get("scope")).toContain("calendar.app.created");

  // Saying no in Google comes back to the calendar with the reason.
  await page.goto("/api/google/callback?error=access_denied&state=x");
  await expect(page).toHaveURL(/\/admin\/events$/);
  await expect(page.getByText("Couldn't connect: You didn't allow access in Google.")).toBeVisible();
  // The link is still there for Outlook and Apple.
  await expect(page.getByLabel("Calendar link")).toHaveValue(/\.ics$/);
});
