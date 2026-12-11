# Frontend

The Next.js app for Program Ops CRM. See the [main README](../README.md) for what the platform does and how to run it with the backend.

## Run

```bash
cp .env.example .env.local
npm install
npm run dev
```

Open http://localhost:3000. It loads and saves through the backend at http://localhost:8000 (set `BACKEND_URL` in `.env.local` to use another).

## Checks

```bash
npx tsc --noEmit
npx eslint
```

## Where things are

- `app/admin/` holds the staff pages: Today, Participants, Teams, Calendar, Requirements, Partners, Customize, and Profile. `app/p/`, `app/checkin/`, and `app/f/` are the public pages for personal links, check-in, and forms.
- `lib/statuses.ts` reads the statuses the backend sends. Whether anyone is on track is worked out only in the backend, in `app/services/requirements.py`.
- `lib/mock-data.ts` is the sample CCP cohort. Run `npx tsx scripts/export-sample-data.ts` after changing it, so the backend uses the same data.
- `lib/store/` holds the app's data in the browser and saves changes to the backend.
