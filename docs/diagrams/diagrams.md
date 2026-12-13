# Diagram sources

The Mermaid code behind the pictures in the README. To change a picture, edit
its code here, paste it into a Mermaid editor such as mermaid.live (the config at the top
gives the coloured look), export it as a PNG, and save it over the file named in its heading.

## architecture.png

```mermaid
---
config:
  look: neo
---
flowchart LR
    subgraph users["Who uses it"]
        participants["Participants<br/>no account, use the links they're sent"]
        staff["Program manager and staff<br/>sign in with email and password"]
    end

    subgraph web["Web app · Next.js, React, TypeScript"]
        public["Public pages<br/>personal page, event check-in, shared forms, staff invite"]
        pages["Pages<br/>Today, People, Calendar, Requirements, Partners, Import"]
        store["Data store<br/>shows a change on screen instantly, then saves it"]
        pass["Visitor's address<br/>passed on, so limits count each visitor"]
    end

    subgraph server["Server · FastAPI, Python"]
        api["API<br/>one endpoint per action, e.g. record attendance, hand work in"]
        limits["Limits<br/>public pages stop answering after too many wrong guesses"]
        accounts["Accounts and access<br/>sign-in, sessions, invites, roles"]
        statuses["Status calculator<br/>works out On track, At risk, Late or Can't meet, in one place"]
        daily["Daily update<br/>writes status changes to timelines, follows up reminders, gives links and codes, tells staff about hand-ins"]
        importer["Importer<br/>files and Google Sheets"]
    end

    db[("Database<br/>SQLite on a laptop, Postgres when hosted")]
    migrations["Migrations · Alembic<br/>update the tables when the data model changes"]
    google["Google<br/>Calendar and Sheets"]

    participants --> public
    staff --> pages
    pages --> store
    public --> pass
    store --> pass
    pass -- "sends each change, gets back what changed and the statuses" --> api
    api --> limits
    api --> accounts
    api --> statuses
    api --> daily
    api --> importer
    api -- "reads and writes through SQLAlchemy" --> db
    migrations --> db
    daily -- "keeps the program's calendar up to date" --> google
    importer -- "reads and syncs shared sheets" --> google

    classDef box fill:#ffffff,stroke:#111111,stroke-width:2px
    class participants,staff,public,pages,store,pass,api,limits,accounts,statuses,daily,importer,db,migrations,google box
    style users fill:#fdf4ff,stroke:#e879f9
    style web fill:#f0fdfa,stroke:#2dd4bf
    style server fill:#fff7ed,stroke:#fb923c
```

## schema-people.png

```mermaid
---
config:
  look: neo
---
erDiagram
    Organization ||--o{ Program : "runs"
    Organization ||--o{ Person : "keeps"
    Program ||--o{ Cohort : "runs one or more"
    Program ||--o{ CustomField : "defines its own"
    Program ||--o{ Partner : "works with"
    Program ||--o{ SyncedSheet : "imports from"
    Person ||--o{ Participant : "takes part as"
    Cohort ||--o{ Participant : "includes"
    Cohort ||--o{ Team : "is split into"
    Cohort ||--o{ Project : "offers"
    Partner |o--o{ Project : "proposes"
    Partner ||--o{ PartnerContact : "has"
    Project |o--o{ Team : "is worked on by"
    Participant ||--o{ TeamMember : "joins a team as"
    Team ||--o{ TeamMember : "has"

    Organization {
        text id PK
        text name
        text timezone "where the program runs, sets its today"
        list setup "its words for people and groups, parts it uses"
    }
    Program {
        text id PK
        text organization_id FK
        text name "e.g. a semester project course"
    }
    Cohort {
        text id PK
        text program_id FK
        text name "e.g. Fall 2026"
        date start_date
        date end_date
    }
    CustomField {
        text id PK
        text program_id FK
        text label "e.g. Major, Year"
        text type "text, number, date, choice..."
        yesno required
    }
    Person {
        text id PK
        text organization_id FK
        text name
        text email "optional, same person can join many cohorts"
    }
    Participant {
        text id PK
        text person_id FK
        text cohort_id FK
        text status "active or withdrawn"
        date joined_at
        date left_at
        list custom_values "answers to the custom fields"
        text personal_link "opens their own page, no account"
    }
    Team {
        text id PK
        text cohort_id FK
        text name
        text project_id FK
        text staff_id FK "staff member who looks after it"
        text team_link "opens the team's own page"
    }
    TeamMember {
        number id PK
        text participant_id FK
        text team_id FK
        date start_date
        date end_date "set when they leave or switch"
    }
    Project {
        text id PK
        text cohort_id FK
        text partner_id FK
        text title
        text description
    }
    Partner {
        text id PK
        text program_id FK
        text name "organization the team works with"
        text website
        text stage "prospect, confirmed, active, wrapping up"
        list checklist "what's done at each stage"
        text staff_id FK "staff member who looks after it"
    }
    PartnerContact {
        text id PK
        text partner_id FK
        text name
        text title
        text email
        text phone
    }
    SyncedSheet {
        text id PK
        text program_id FK
        text url "a Google Sheet"
        text kind "participants, teams, events or partners"
        list columns "where each column goes"
    }

    style Organization fill:#fdf4ff,stroke:#e879f9,stroke-width:2px
    style Program fill:#f0fdfa,stroke:#2dd4bf,stroke-width:2px
    style Person fill:#fff7ed,stroke:#fb923c,stroke-width:2px
    style Cohort fill:#ecfeff,stroke:#22d3ee,stroke-width:2px
    style CustomField fill:#f0fdf4,stroke:#4ade80,stroke-width:2px
    style Partner fill:#f5f3ff,stroke:#a78bfa,stroke-width:2px
    style SyncedSheet fill:#fefce8,stroke:#facc15,stroke-width:2px
    style Participant fill:#fef2f2,stroke:#f87171,stroke-width:2px
    style Team fill:#f7fee7,stroke:#a3e635,stroke-width:2px
    style Project fill:#eef2ff,stroke:#818cf8,stroke-width:2px
    style PartnerContact fill:#fdf4ff,stroke:#e879f9,stroke-width:2px
    style TeamMember fill:#f0fdfa,stroke:#2dd4bf,stroke-width:2px
```

## schema-requirements.png

```mermaid
---
config:
  look: neo
---
erDiagram
    Cohort ||--o{ Event : "schedules"
    Cohort ||--o{ Requirement : "sets"
    Event ||--o{ Attendance : "records"
    Participant ||--o{ Attendance : "checks in as"
    Requirement ||--o{ MarkedDone : "is marked done by"
    Requirement ||--o{ Excusal : "can be excused for"
    Requirement ||--o{ HandIn : "is handed in as"
    Requirement |o--o{ Reminder : "is the reason for"
    Participant ||--o{ MarkedDone : "or a team"
    Participant ||--o{ Excusal : "or a team"
    Participant ||--o{ HandIn : "or a team"
    Team ||--o{ Reminder : "or a participant or partner receives"
    Team ||--o{ Note : "or a participant or partner has"
    Team ||--o{ TimelineEntry : "or a participant or partner has"

    Event {
        text id PK
        text cohort_id FK
        text title
        text category "workshop, meeting, deadline..."
        date date
        date end_date
        text times "start and end"
        yesno is_required
        text partner_id FK "when it's with one partner"
        text checkin_code "6 letters, typed to check in"
        yesno attendance_taken "staff say the list is complete"
    }
    Attendance {
        text event_id PK
        text participant_id PK
        text source "check-in link or added by staff"
    }
    Requirement {
        text id PK
        text cohort_id FK
        text name "e.g. Attend 3 workshops"
        text applies_to "participant or team"
        text type "attend N events, hand in by a date, log N records, team size"
        list settings "the N, the event type, the due date"
    }
    MarkedDone {
        text requirement_id PK
        text participant_or_team_id PK
        date done_on
        text source "staff, or handed in"
    }
    Excusal {
        text requirement_id PK
        text participant_or_team_id PK
        text reason "e.g. medical leave"
        date until "empty means for good"
    }
    HandIn {
        text id PK
        text requirement_id FK
        text participant_or_team_id
        text link_or_text
        text handed_in_by "for a team, one of its members"
        date handed_in_on
    }
    Reminder {
        text id PK
        text requirement_id "optional"
        text participant_team_or_partner_id
        text sent_by
        date sent_on
        date follow_up_on "when to check it worked"
        text outcome "resolved, escalated or replaced"
    }
    Note {
        text id PK
        text about "participant, team or partner"
        text about_id
        text body
        text author
        date follow_up_date
        yesno follow_up_done
    }
    TimelineEntry {
        text id PK
        text about "participant, team, partner or event"
        text about_id
        text kind "status change, hand-in, check-in, reminder result..."
        text text
        date on
    }

    style Cohort fill:#fdf4ff,stroke:#e879f9,stroke-width:2px
    style Event fill:#f0fdfa,stroke:#2dd4bf,stroke-width:2px
    style Requirement fill:#fff7ed,stroke:#fb923c,stroke-width:2px
    style Attendance fill:#ecfeff,stroke:#22d3ee,stroke-width:2px
    style Participant fill:#f0fdf4,stroke:#4ade80,stroke-width:2px
    style MarkedDone fill:#f5f3ff,stroke:#a78bfa,stroke-width:2px
    style Excusal fill:#fefce8,stroke:#facc15,stroke-width:2px
    style HandIn fill:#fef2f2,stroke:#f87171,stroke-width:2px
    style Reminder fill:#f7fee7,stroke:#a3e635,stroke-width:2px
    style Team fill:#eef2ff,stroke:#818cf8,stroke-width:2px
    style Note fill:#fdf4ff,stroke:#e879f9,stroke-width:2px
    style TimelineEntry fill:#f0fdfa,stroke:#2dd4bf,stroke-width:2px
```

## schema-records.png

```mermaid
---
config:
  look: neo
---
erDiagram
    Program ||--o{ RecordType : "defines its own"
    Program ||--o{ TrackedNumber : "defines"
    RecordType ||--o{ RecordField : "has"
    RecordType ||--o{ Record : "stores"
    RecordType ||--o{ SharedForm : "is collected through"
    RecordType ||--o{ TrackedNumber : "is counted by"
    TrackedNumber ||--o{ WarningRule : "is checked by"

    RecordType {
        text id PK
        text program_id FK
        text name "e.g. Partner meetings, Issues"
    }
    RecordField {
        text id PK
        text record_type_id FK
        text label "e.g. Date, Team, Summary"
        text type "text, date, choice, or a link"
        text links_to "participant, team, event, or another record type"
    }
    Record {
        text id PK
        text record_type_id FK
        text cohort_id FK
        list values "one value per field"
    }
    SharedForm {
        text id PK
        text record_type_id FK
        text title
        list fields_shown
        text form_code "used in the form link"
        yesno is_open
    }
    TrackedNumber {
        text id PK
        text label "e.g. Days since last partner meeting"
        text shown_on "participant, team, or a record type"
        text kind "count, latest, days since, percent"
        text record_type_id FK
        list filter "e.g. only open issues"
    }
    WarningRule {
        text id PK
        text tracked_number_id FK
        text comparison "more than, less than..."
        number value "e.g. 21"
        text result "at risk or late"
        text message "shown on Today with what it found"
    }

    style Program fill:#fdf4ff,stroke:#e879f9,stroke-width:2px
    style RecordType fill:#f0fdfa,stroke:#2dd4bf,stroke-width:2px
    style TrackedNumber fill:#fff7ed,stroke:#fb923c,stroke-width:2px
    style RecordField fill:#ecfeff,stroke:#22d3ee,stroke-width:2px
    style Record fill:#f0fdf4,stroke:#4ade80,stroke-width:2px
    style SharedForm fill:#f5f3ff,stroke:#a78bfa,stroke-width:2px
    style WarningRule fill:#fefce8,stroke:#facc15,stroke-width:2px
```

## schema-staff.png

```mermaid
---
config:
  look: neo
---
erDiagram
    Organization ||--o{ Staff : "employs"
    Staff ||--o{ SignInSession : "signs in with"
    Staff ||--o{ Invite : "joins through"
    Staff ||--o{ ToDo : "keeps"
    Staff |o--o{ Team : "looks after"
    Staff |o--o{ Partner : "looks after"

    Staff {
        text id PK
        text organization_id FK
        text name
        text email "used to sign in"
        text role "manager or staff"
        text password_hash "never stored as plain text"
        number failed_logins "locks the account after too many"
        yesno email_confirmed
    }
    SignInSession {
        text id PK
        text staff_id FK
        datetime expires_at
    }
    Invite {
        text id PK
        text staff_id FK
        text invited_by
        datetime expires_at
    }
    ToDo {
        text id PK
        text staff_id FK
        text kind "to-do or note"
        text body
        text description "a hand-in's to-do links to it"
        yesno done
    }
    Team {
        text id PK
        text staff_id FK
    }
    Partner {
        text id PK
        text staff_id FK
    }

    style Organization fill:#fdf4ff,stroke:#e879f9,stroke-width:2px
    style Staff fill:#f0fdfa,stroke:#2dd4bf,stroke-width:2px
    style SignInSession fill:#fff7ed,stroke:#fb923c,stroke-width:2px
    style Invite fill:#ecfeff,stroke:#22d3ee,stroke-width:2px
    style ToDo fill:#f0fdf4,stroke:#4ade80,stroke-width:2px
    style Team fill:#f5f3ff,stroke:#a78bfa,stroke-width:2px
    style Partner fill:#fefce8,stroke:#facc15,stroke-width:2px
```
