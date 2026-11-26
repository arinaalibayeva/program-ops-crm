// Writes the demo cohort to the backend, which seeds its database from it.
// The statuses the tests expect for it are written by the backend:
//   npx tsx scripts/export-sample-data.ts
//   cd ../backend && .venv/bin/python -m app.export_statuses
import { writeFileSync } from "node:fs";
import { join } from "node:path";
import { buildMockCohort } from "../lib/mock-data";

const out = join(__dirname, "../../backend/app/sample");
const data = buildMockCohort();

writeFileSync(join(out, "cohort.json"), JSON.stringify(data, null, 2) + "\n");
console.log(`Wrote ${data.enrollments.length} enrollments and ${data.events.length} events to ${out}`);
