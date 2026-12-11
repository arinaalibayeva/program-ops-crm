import { defineConfig, devices } from "@playwright/test";

// Browser tests for the main paths: signing up, teams, separation between
// organizations, password resets and the demo. They start their own backend,
// on a fresh database, and their own copy of the site, on ports of their own,
// so they don't touch your usual servers or data.
//
//   npm run test:e2e

const BACKEND_PORT = 8020;
const SITE_PORT = 3020;
export const MAIL_FILE = "../backend/e2e-mail.log";

export default defineConfig({
  testDir: "./e2e",
  // The tests share one database, so they run one at a time.
  workers: 1,
  fullyParallel: false,
  retries: 0,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: "list",
  use: {
    baseURL: `http://localhost:${SITE_PORT}`,
    trace: "retain-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      cwd: "../backend",
      command: [
        "rm -f e2e.db e2e-mail.log",
        ".venv/bin/alembic upgrade head",
        ".venv/bin/python -m app.seed",
        `.venv/bin/uvicorn app.main:app --port ${BACKEND_PORT}`,
      ].join(" && "),
      env: {
        DATABASE_URL: "sqlite:///./e2e.db",
        REQUIRE_SIGN_IN: "true",
        PUBLIC_DEMO: "true",
        // The tests sign up more organizations than one person would.
        ATTEMPT_LIMIT: "100",
        MAIL_FILE: "e2e-mail.log",
        SITE_URL: `http://localhost:${SITE_PORT}`,
        // Pretend keys: the Google Calendar section shows, and Connect goes to Google, which the tests stop at.
        GOOGLE_CLIENT_ID: "e2e-client-id",
        GOOGLE_CLIENT_SECRET: "e2e-client-secret",
      },
      url: `http://localhost:${BACKEND_PORT}/api/health`,
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: `npx next dev --turbopack --port ${SITE_PORT}`,
      env: {
        NEXT_DIST_DIR: ".next-e2e",
        BACKEND_URL: `http://localhost:${BACKEND_PORT}`,
        NEXT_PUBLIC_REQUIRE_SIGN_IN: "true",
      },
      url: `http://localhost:${SITE_PORT}/login`,
      reuseExistingServer: false,
      timeout: 180_000,
    },
  ],
});
