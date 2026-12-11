import { expect, test } from "@playwright/test";
import { open, signUp, uniqueEmail } from "./helpers";

test("the program's calendar link serves its events, and can be replaced", async ({ page }) => {
  await signUp(page, { organization: "Calendar Feed Org", email: uniqueEmail("feed"), template: "Fellowship" });
  await open(page, "/admin/events");
  await page.getByRole("button", { name: "Add to calendar" }).click();

  const link = page.getByLabel("Calendar link");
  await expect(link).toHaveValue(/\/api\/calendar\/.+\.ics$/);
  const url = await link.inputValue();
  await expect(page.getByRole("link", { name: "Open in Google Calendar" })).toHaveAttribute(
    "href",
    `https://calendar.google.com/calendar/render?cid=${encodeURIComponent(url.replace(/^https?:/, "webcal:"))}`,
  );
  // Running locally, so it says calendar apps can't reach it yet.
  await expect(page.getByText("calendar apps can't reach the link yet")).toBeVisible();

  // The feed needs no sign-in, only the link.
  const feed = await page.request.get(url, { headers: { cookie: "" } });
  expect(feed.status()).toBe(200);
  expect(feed.headers()["content-type"]).toContain("text/calendar");
  expect(await feed.text()).toContain("BEGIN:VCALENDAR");

  await page.getByRole("button", { name: "Link shared by mistake? Make a new one" }).click();
  await page.getByRole("button", { name: "Make a new link" }).click();
  await expect(link).not.toHaveValue(url);
  expect((await page.request.get(url)).status()).toBe(404);
});
