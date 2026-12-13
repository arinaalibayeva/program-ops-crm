# Program Ops CRM

A CRM for cohort-based programs, such as fellowships, accelerators, internship programs, hackathons, and university project courses.

These programs usually run on a mix of spreadsheets, forms, calendars, and group chats. The people running them keep track of who attended what, which teams handed in their work, which partners have heard from their team, and who needs a reminder. Most of that lives in someone's head until something slips. Program Ops CRM puts participants, teams, partners, events, and requirements in one place, works out who is on track, and shows staff what needs their attention each day.

The platform is configurable. Each program defines its own participant fields, requirements, record types, and warning rules without changing any code.

## Features

- **Today.** A daily overview for each staff member. It ranks the participants and teams that need attention, says why and what to do next, and shows the day's events and deadlines, open follow-ups, a personal to-do list, and how far into the term the program is.
- **Participants and teams.** A searchable list of everyone in the program, with custom fields, notes, follow-up dates, and status against each requirement. Each profile has a timeline of what happened: attendance, hand-ins, status changes, reminders, and notes. Each team page shows its project, members, partner, and progress.
- **Personal pages.** Every participant and team gets a private link to their own page, with their deadlines and events. They can hand in work and check in to events there without an account. If a link is shared by mistake, staff can replace it.
- **Import.** Bring in participants, teams, and events from a CSV, a pasted table, or a Google Sheet, in almost any layout. Check and fix the list before importing, and keep a sheet in sync.
- **Calendar.** Workshops, meetings, and deadlines in a month or week view. Participants check in through a shared link, a short code, or their own page, and attendance counts toward requirements automatically. Events can also go to a Google Calendar, or to any calendar app through a private feed link.
- **Requirements.** Rules that participants or teams must meet, such as attending a minimum number of workshops, handing something in by a date, logging a set number of records, or filling in a field like a paid deposit. The platform calculates whether each person and team is on track, at risk, or can no longer meet a rule. Staff can mark items done, excuse someone until a date, and send a reminder that's followed up after a few days. Problems that affect the whole program, like attendance nobody took, show at the top of the page.
- **Partners.** The organizations that teams work with, the project each team is doing for them, and the staff member who looks after them. Each partner moves through stages, from prospect to wrapping up, and shows when someone was last in touch.
- **Records.** Custom record types, such as partner meeting reports or issues, each with its own fields. Teams can submit records through a shared form link.
- **Customize.** Set up record types, tracked numbers (for example, days since a team's last partner meeting), and warning rules that flag a team when a number crosses a threshold.
- **Access.** Each organization has its own programs, staff, and words for things, like "Fellows" instead of "Participants." Managers invite staff with a link and choose their role.

## How to use it

1. **Set up the program.** Add participant fields, requirements, and any record types the program needs in Customize and Requirements.
2. **Add people.** Import participants and teams from a CSV, then assign each team a staff member and a partner.
3. **Run the program.** Add events to the calendar and send participants and teams their personal page links.
4. **Check in daily.** Open Today to see who is falling behind, follow up with notes and reminders, and mark work as done.

The repository includes a sample cohort of 20 teams working with community partners over one semester, so every page has data to explore.

## Built with

- **Frontend:** Next.js, React, TypeScript, and Tailwind CSS
- **Backend:** FastAPI, SQLAlchemy, and Alembic
- **Database:** SQLite locally, Postgres when hosted

## How it works

![How the web app, server, and database connect](docs/diagrams/architecture.png)

The platform has three parts. The web app is what managers and staff use day to day, and it also has a few public pages for participants. The server handles accounts, saves changes, checks requirements, and imports files and Google Sheets. The database stores everything.

Participants don't need an account. They only open links they are sent, such as their personal page, an event check-in, or a shared form, and their answers go straight to the server. These pages stop answering for a while after too many wrong guesses, so nobody can try links or emails until one works.

When staff make a change, like recording attendance or marking something done, it shows on the page right away and then saves to the server. The server replies with only what changed. If the save fails, the page reloads what the server has, so nobody works from data that wasn't saved.

Statuses like "On track," "At risk," and "Can't meet" are calculated on the server, in one place, every time something changes. They come back with the data, so every page and every staff member sees the same answer. The server also carries the program forward each day: it writes status changes to each timeline, follows up reminders that haven't been answered, gives new participants and events their links and codes, and keeps the program's Google Calendar up to date.

## Data model

The database is split into four areas. The diagrams use plain names, so a "Participant" here is the `enrollments` table in the code and a "Reminder" is a `nudge`.

### Programs and people

![Programs, cohorts, participants, teams, projects, and partners](docs/diagrams/schema-people.png)

A program, such as a semester project course, runs one cohort per term. A person joins a cohort as a participant, so the same person can take part in more than one cohort and keep their history. Each program defines its own custom fields, like major or year, and each participant's answers are stored with them. Adding a field doesn't need a database change.

Participants join teams, and each team works on a project proposed by a partner organization. Team membership has start and end dates, so if someone switches teams or leaves, the platform still knows where they were before. Each team and partner can be assigned a staff member who looks after them. Partners also have contacts and a stage, from prospect to wrapping up. If a program imports from a Google Sheet, the platform remembers it, so the sheet can be synced again later.

### Events and requirements

![Events, attendance, requirements, and follow-ups](docs/diagrams/schema-requirements.png)

A cohort schedules events, such as workshops and meetings, and sets requirements, such as "attend 3 of 4 workshops" or "hand in a report by December 18." Attendance is recorded through the check-in link or added by staff.

A requirement can apply to a participant or a team. Staff can mark it done, excuse someone with a reason, or send a reminder, and each of these is saved against that participant or team. Participants and teams can also hand work in from their personal page. Notes with follow-up dates work the same way and can also be about a partner. Each reminder has a follow-up date, and the server later marks it as resolved or escalated.

Statuses themselves aren't stored. The platform works them out from attendance, completed items, excusals, hand-ins, and records every time the data changes, so they are always up to date. It keeps only each one's last status, so a change is written once to the timeline, which also records hand-ins, check-ins, and how reminders turned out.

### Custom records and warnings

![Record types, records, shared forms, tracked numbers, and warning rules](docs/diagrams/schema-records.png)

This is the part that makes the platform configurable. A program creates its own record types, such as partner meeting reports or issues, and chooses their fields. A field can link to a participant, team, event, or another record type. Records can be added by staff or collected through a shared form that participants fill in without signing in.

A tracked number is calculated from records, for example days since a team's last partner meeting. A warning rule flags the team when that number crosses a limit, like more than 21 days, and the warning shows up on the Today page.

### Staff accounts

![Staff accounts, sign-in sessions, invites, and to-dos](docs/diagrams/schema-staff.png)

Only staff have accounts. Each account belongs to an organization, which can run several programs. A manager invites staff with a link that expires, and they set their own password when they open it. Passwords are stored as hashes, and an account locks for a while after too many failed sign-ins. Each staff member also has their own to-do list and notes on the Today page. When work is handed in, the staff member who looks after that team, or a manager, gets a to-do linking to it.

## Running it locally

You need Node.js 20 or later and Python 3.11 or later.

**1. Start the backend**

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/alembic upgrade head
.venv/bin/python -m app.seed
.venv/bin/uvicorn app.main:app --reload --port 8000
```

**2. Start the frontend** (in a second terminal)

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

Open http://localhost:3000. The app opens on the dashboard as the program manager, with no sign-in.

Sign-in is built but turned off for this version. To turn it on, create a manager account with `.venv/bin/python -m app.create_user you@example.com --name "Your Name" --role manager` (it asks for a password), then set `REQUIRE_SIGN_IN=true` in `backend/.env` and `NEXT_PUBLIC_REQUIRE_SIGN_IN=true` in `frontend/.env.local`.

## Project structure

```
frontend/   Next.js app (pages, components, requirement rules, sample data)
backend/    FastAPI app (API, database models, migrations, tests)
```

See [frontend/README.md](frontend/README.md) and [backend/README.md](backend/README.md) for checks, tests, and more detail on each part.
