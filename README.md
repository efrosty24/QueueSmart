# QueueSmart

Monorepo with a React frontend and a Python FastAPI backend. It runs locally with Node and Python; Docker is optional.

## Structure

```
QueueSmart/
├── frontend/            # React + TypeScript (Vite)
├── backend/             # Python FastAPI
├── Dockerfile           # optional: frontend image (built with nginx)
└── docker-compose.yml   # optional: frontend + backend together
```

### Backend layout

```
backend/
├── app/
│   ├── main.py          # FastAPI app, routers, CORS
│   ├── errors.py        # 422 validation error format
│   ├── database.py      # SQLite path, connections and transactions
│   ├── schema.sql       # every table: UserCredentials, UserProfile, Service, Queue, QueueEntry, activity
│   ├── service_store.py # SQLite services: create/update/archive, seeding, old-database upgrade
│   ├── services.py      # service routes and validation (status comes from the service's Queue row)
│   ├── queue_store.py   # SQLite queues: ordering, join/leave/serve, position updates
│   ├── queues.py        # /api/queues routes for patients and admins
│   ├── wait_time.py     # basic wait calculation and history-assisted smart estimate
│   ├── notifications.py # authenticated notification/read-state endpoints (Module 5)
│   ├── notification_store.py # SQLite notifications and sent/viewed state
│   ├── history.py       # authenticated visit-history endpoint (Module 6)
│   ├── history_store.py # SQLite completed/left visits
│   ├── reports.py       # admin-only /api/reports routes: JSON report + CSV/PDF export
│   ├── report_store.py  # report queries and statistics over History, Service, Queue and profiles
│   ├── report_export.py # CSV (csv module) and PDF (ReportLab) report files
│   ├── demo_activity.py # optional: python -m app.demo_activity adds past visits for report demos
│   └── auth/            # Authentication module
│       ├── router.py        # /api/auth endpoints
│       ├── schemas.py       # request/response models
│       ├── validation.py    # regex rules: email (username) + password
│       ├── passwords.py     # bcrypt hashing
│       ├── roles.py         # patient vs admin
│       ├── sessions.py      # 7-day session tokens
│       ├── store.py         # SQLite credentials and user profiles
│       └── dependencies.py  # get_current_user, require_admin
└── tests/               # pytest unit tests
```

### Frontend layout

```
frontend/src/
├── theme/           # design tokens, panel styles, light/dark/system logic
├── components/      # shared UI (AppShell sidebar, ConfirmDialog, PageHeader, TextField, ...)
├── lib/             # API client (api.ts) and small helpers (date/time formatting)
├── mocks/           # legacy A2 samples; history and notifications now use the API
└── features/
    ├── auth/        # login, registration, validation, session, route guards (calls the backend)
    ├── admin/       # admin dashboard, service and queue management, reports
    ├── services/    # shared service API calls and patient service loading
    ├── dashboard/   # overview: current queue + recent visits
    ├── join/        # service selection, wait estimates, join/leave controls
    ├── queue/       # queue API calls, polling hook, Queue status screen
    ├── notifications/ # notification API, provider and screens
    └── history/     # visit-history API, polling hook and screen
```

Styling follows the shared theme. **Read [frontend/THEMING.md](frontend/THEMING.md) before writing UI.**

## Features so far

- **Login** (`/login`) and **Registration** (`/register`), backed by SQLite through the FastAPI auth module. Registration collects a full name, email and password. Email is the username.
- **Profile** (`/profile`): view and update your full name, optional contact information, preferences and queue heads-up time. Saved accounts and profiles survive backend restarts. Patients open Profile from the sidebar; admins can open it from their dashboard.
- Validation on both sides: email format (an allowlist that also blocks SQL-injection input), password rules (8–64 characters with an uppercase letter and a special character), and matching confirmation on sign-up. The server re-checks everything.
- **Sessions:** signing in returns a token that lasts **7 days**. It's kept in the browser and re-checked with the server on every page load. **Sign out** revokes it on the server.
- **Roles:** an account is an **admin** when the name part of its email (before the @) contains "admin"; everyone else is a patient. The role always comes from the server, and admin pages require it.
- **Service management** (`/admin/services`): admins create, edit and delete services through the backend. The admin dashboard can open or close a service. The patient dashboard and join page load this same list, including new services. Services are saved in SQLite and survive restarts; each service's open/closed status is its queue's status. Deleting a service archives it rather than erasing it, so patients' past visits keep their service.
- **Smart wait estimates (Final project):** the backend blends the current queue calculation with recent served-visit history and returns `estimatedWaitMinutes`. The student dashboard, join page and queue status display the API value. See [Smart wait-time estimation](#smart-wait-time-estimation-module-4--final-project).
- **Smart notification timing (Final project):** each patient chooses how many minutes of notice they need, and the "time to head over" notification is sent when their estimated wait reaches it. See [Smart notification timing](#smart-notification-timing-final-project).
- **Queue management (Module 3):** patients join and leave a service's queue through the backend. Admins view each queue (`/admin/queue`), serve the next person, and can mark a patient urgent. Queues are ordered by priority (urgent first), then arrival order. Queues and entries are saved in SQLite and survive backend restarts.
- **Reports** (`/admin/reports`, admins only): queue usage statistics (visits, patients served, served rate, average and longest wait, busiest hour, waiting now), each service's details and activity, and each patient's queue participation history. Filter by date range and service, then download the same report as **CSV** or **PDF**. See [Report endpoints](#report-endpoints-final-project).
- **Route guards:** signed-out users who open a signed-in page are sent to `/login`. Signed-in users who open `/login` or `/register` go to `/admin` or `/dashboard` depending on their role.
- **Sidebar layout** for signed-in pages, with Dashboard, Queue status and History. Below 900px it becomes a slide-in menu. **Sign out** is a pill that turns red on hover and asks for confirmation in a popup.
- **Dashboard** (`/dashboard`): current queue, available campus clinic services and estimated waits, recent in-app notifications, and the three most recent visits.
- **Join queue** (`/join-queue`): select an open service, preview its wait, and join. Students can have one active queue at a time. Leaving requires confirmation and records a Left queue visit in History.
- **Queue status** (`/queue`): current position, estimated wait, people ahead, and status (Waiting → Almost ready → Served), with a feed of status updates from the backend. The page checks for changes every 3 seconds.
- **History** (`/history`): past queues with date, service, wait and outcome (Served, Left queue, No-show), summary totals, and an outcome filter.
- Light, dark and system themes: red brand color on solid neutral backgrounds.

### Backend data

Authentication, services, queues, notifications and history all use the backend (see [Backend API](#backend-api)). The old A2 history samples are no longer displayed.

- **Queue state** comes from the backend. A queue only moves when an admin serves someone, someone leaves, or a patient is marked urgent. To try it, sign in as the student in one browser and as the admin in another (or a private window), then serve the student from `/admin/queue`.
- **History:** the server saves served and left visits in SQLite, including when an admin deletes an occupied service. It retains the service name, ticket, timestamps, outcome and actual elapsed wait. Records remain after joining another queue, changing browsers, signing in again or restarting the backend.
- **Notifications:** the server saves queue events in SQLite, including joining and the heads-up sent when the estimated wait reaches the patient's chosen heads-up time. The feed remains available after leaving, joining another queue or restarting the backend. Sent/viewed state is stored in SQLite and exposed as the existing API's `read` boolean. The UI checks notifications and history every 3 seconds and when the tab regains focus.
- Patient service lists reload when the page opens or the tab regains focus.

## Setup

### Prerequisites

- [Node.js](https://nodejs.org/) 26 (current release)
- npm 12.2 or newer. Node 26 ships with npm 11, so upgrade it once:

  ```bash
  npm install -g npm@latest
  ```

  Check with `npm -v`.
- [Python](https://www.python.org/) 3.13 (for the backend)
- [Docker](https://www.docker.com/) is **optional**. You only need it to try the containers (see [Optional: run with Docker](#optional-run-with-docker)).

### Clone

```bash
git clone https://github.com/efrosty24/QueueSmart.git
cd QueueSmart
```

### Run locally

This is the normal way to run QueueSmart while developing: no Docker needed. Use two terminals.

Start the backend first (terminal 1):

```bash
cd backend
python3.13 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/uvicorn app.main:app --reload --port 8000
```

On Windows, use `.venv\Scripts\pip` and `.venv\Scripts\uvicorn` instead of `.venv/bin/...` (and `python` or `py -3.13` instead of `python3.13`).

API docs are at http://localhost:8000/docs.

Then the frontend (terminal 2):

```bash
cd frontend
npm install
npm run dev      # http://localhost:5173
```

Open http://localhost:5173. The Vite dev server forwards `/api` to the backend on port 8000, so the two connect automatically. Other frontend scripts: `npm run build`, `npm run preview`, `npm run lint`.

### Backend tests and coverage

```bash
cd backend
.venv/bin/pytest
```

This runs the unit tests and prints a coverage report. The run fails if coverage drops below 80%. For an HTML report, add `--cov-report=html` and open `htmlcov/index.html`.

### Optional: run with Docker

Skip this if you don't use Docker; nothing else depends on it. It's handy for a one-command demo, since it needs no local Node or Python. From the repo root:

```bash
docker compose up --build
```

Then open http://localhost:8080 (not 5173). nginx serves the frontend and forwards `/api` to the backend container (config in `frontend/nginx.conf`). The frontend image builds on Node 26 with npm 12.2.0. To use a different npm version, pass `--build-arg NPM_VERSION=<version>`.

## Backend API

Assignment 4's **UserCredentials**, **UserProfile**, **Service**, **Queue**, **QueueEntry**, **Notification** and **History** use SQLite. Only sign-in sessions still live in memory and reset when the server restarts. Sign in again after a backend restart; your account, profile, services, queue place, notifications, read status and history remain saved. Run one backend process so the in-memory sessions are shared.

### SQLite setup and schema (Assignment 4)

Python's built-in `sqlite3` module handles the database; no database server or extra dependency is required. The backend automatically creates `backend/data/queuesmart.sqlite3` and its tables on first start. To use another file, set `QUEUESMART_DATABASE_PATH` before starting the backend (for example, `$env:QUEUESMART_DATABASE_PATH = 'C:\data\queuesmart.sqlite3'` in PowerShell). Parent directories are created automatically. Local database files are ignored by Git.

The executable [SQL schema](backend/app/schema.sql) defines the primary keys, unique constraints (email, active service name), required fields, length checks and foreign keys. `UserCredentials.user_id` is a UUID; `UserProfile.email` is both its primary key and a foreign key to the unique credentials email, creating a one-to-one relationship. `UserProfile.notify_lead_minutes` stores the patient's heads-up time (whole minutes, 1–60, default 10; see [Smart notification timing](#smart-notification-timing-final-project)). The database cascades email changes and account deletions to the profile. Existing API role names are retained: `patient` represents User and `admin` represents Administrator.

**Service** stores each clinic service: `service_id` (primary key; the four demo services use readable IDs like `sick-visit`, new ones get a UUID), `name`, `description`, `expected_duration_minutes`, `priority` (`low`, `medium` or `high`), `created_at`, `updated_at` and `deleted_at`. Check constraints require every field and enforce the API's limits: names 1–100 characters on one line (no tabs, line breaks or double spaces), descriptions 1–1000, durations 1–480 whole minutes, and ISO 8601 timestamps. The table is `STRICT`. A partial unique index keeps active service names unique, ignoring case. Deleting a service through the API **archives** it (sets `deleted_at`) instead of removing the row: it disappears from listings and can't be changed or joined, but past queue entries, notifications and history still point at it, and its name can be reused.

**Queue** has one row per service: a UUID `queue_id`, a unique `service_id`, `status` (`open`/`closed`, the service's availability) and `created_at`. `service_id` is a foreign key to `Service(service_id)` with `ON DELETE RESTRICT`: every queue belongs to a real service, and SQLite refuses to hard-delete a service that has a queue, so history can never lose its service. Deleting a service closes its queue but keeps the row, so past entries keep their service.

Databases created before the Service table existed are upgraded once on startup. SQLite can't add a foreign key to an existing table, so the backend follows SQLite's documented table rebuild: first the four demo services are added and any queue whose service only existed in memory gets an archived stand-in (named from its latest entry); then, in a single transaction, the Queue table is rebuilt with the foreign key, and `PRAGMA foreign_key_check` must pass or the rebuild rolls back. Queue IDs, statuses, entries and history are kept.

**QueueEntry** stores `queue_id` (foreign key to Queue), `user_id` (foreign key to UserCredentials), `position`, `joined_at` and `status` (`waiting`, `served` or `left`; the existing API name `left` represents canceled). It also keeps the ticket, arrival counter (unique, breaks ties between equal join times), priority, `finished_at`, and the service name and duration copied at join time. Check constraints require a position and no finish time exactly when an entry is waiting. A partial unique index allows only one waiting entry per user. The queue tables are `STRICT`, so SQLite rejects values of the wrong data type, and check constraints enforce length limits, allowed values and ISO 8601 timestamps. Deleting an account or queue cascades to its entries. **QueueEntryUpdate** stores each entry's numbered status-update feed.

**Notification** stores a generated `notification_id`, `user_id`, `entry_id`, event key, ticket, service snapshot, event kind, category, title, message, timestamp and `status` (`sent` or `viewed`). Here sent means available in the in-app feed; no email/SMS delivery is performed. `(entry_id, event_key)` is unique, preventing a repeated event or database upgrade from adding a duplicate or resetting viewed state. Messages allow 1–400 characters (including the service name), titles 1–100, event keys 1–100 and tickets 3–20. Service IDs and names allow up to 100 characters. Required fields, enum values and timestamps have SQL constraints, and `STRICT` rejects incompatible types.

**History** stores one row per completed queue entry, with `entry_id` as its primary key, `user_id`, ticket, service snapshot, join/finish timestamps, outcome (`served` or `left`) and non-negative whole `waited_minutes`. The entry primary key prevents duplicate history. Both activity tables have a foreign key to UserCredentials and a composite foreign key `(entry_id, user_id)` to QueueEntry, ensuring the activity belongs to that entry's account. Account or physical queue/entry deletion cascades to the associated activity. Normal service deletion closes its queue and keeps completed entries, notifications and history. Service-name snapshots remain available even if a service is renamed or removed. Indexes support per-account retrieval.

Queue changes run in `BEGIN IMMEDIATE` transactions, so concurrent joins get distinct positions and tickets. Queue entries, status updates, notifications and history now commit in the same transaction: failure in any write rolls everything back. The activity stores accept the existing connection during queue operations, avoiding a second writer connection. On a new database, startup creates the four demo services, their queues and six demo patients (`jordan.lee@university.edu` and others, password `Queue$mart1`); later starts never re-add them or overwrite saved services or statuses.

Existing database files are upgraded automatically with the new activity tables. Startup recovers completed history and recorded queue-update notifications from saved QueueEntry/QueueEntryUpdate data. Stable event keys make this safe to repeat and preserve read status. No database reset or manual data deletion is required. The notification/history endpoint shapes remain compatible with the A3 frontend, so the existing screens display persisted data without a separate UI rewrite.

Registration saves both records in one transaction. Passwords are stored as salted bcrypt hashes, never plaintext or reversible ciphertext. All queries bind user input as parameters. Startup inserts missing demo accounts without replacing saved account IDs, passwords or profile details. Docker Compose uses the `backend-data` volume so these records also survive container replacement.

Tests always use a temporary database, separate from your saved local accounts. They cover constraints directly in SQLite, account isolation, duplicate registration (including concurrent attempts), rollback when profile creation fails, and login/profile retrieval from a new backend process. Queue tests cover Queue/QueueEntry constraints, cascades, persistence after reopening the database or starting a new backend process, concurrent joins, and rollback of failed queue changes. `test_service_database.py` covers every Service constraint directly in SQLite, persistence after reopening, unique names and seeding; `test_service_queue_link.py` covers the Queue → Service foreign key, `RESTRICT` deletes and upgrading an older database (including rollback). Part 6 adds `test_activity_database.py` for notification/history SQL constraints, cross-account foreign keys, sent/viewed persistence, reopening and process restarts, existing-data upgrades, duplicate prevention, concurrent completion and atomic rollback of failed activity writes. Run the test commands above for coverage; add `--cov-report=html` to generate the assignment's coverage report at `backend/htmlcov/index.html`.

### Demo accounts

Inserted if missing on startup (test values only):

| Email | Password | Role |
|---|---|---|
| `admin@university.edu` | `Queue$mart1` | admin |
| `student@university.edu` | `Queue$mart1` | patient |

### Auth endpoints

| Method | Path | Body | Returns |
|---|---|---|---|
| `POST` | `/api/auth/register` | `{full_name, email, password, contact_info?, preferences?, notify_lead_minutes?}` | `201` `{token, expires_at, user}`, signed in right away |
| `POST` | `/api/auth/login` | `{email, password}` | `200` `{token, expires_at, user}` |
| `GET` | `/api/auth/me` | — | `200` `{id, email, role}` for the current token |
| `GET` | `/api/auth/profile` | — | `200` `{user_id, email, full_name, contact_info, preferences, notify_lead_minutes}` for the current account |
| `PUT` | `/api/auth/profile` | `{full_name, contact_info?, preferences?, notify_lead_minutes?}` | `200` saved profile |
| `POST` | `/api/auth/logout` | — | `204`, token revoked |
| `GET` | `/api/health` | — | `200` `{status: "ok"}` |

Send the token as `Authorization: Bearer <token>`. `user` is `{id, email, role}`, with `role` either `patient` or `admin`.

Profile endpoints require a valid session and operate only on that session's account. Full name is required text, trimmed and limited to 100 characters. Optional contact information and preferences are trimmed text, limited to 100 and 1,000 characters; omitted, empty or null optional fields are saved as null. `PUT` replaces the editable profile details, except `notify_lead_minutes`: a whole number from 1 to 60 that keeps its saved value when omitted. Email, user ID, password and role cannot be changed through the profile endpoint. Unknown fields and invalid values return `422`; a missing profile returns `404`.

### Service endpoints (Module 2)

All service requests require `Authorization: Bearer <token>`. Patients and admins can list services; all changes require an admin.

| Method | Path | Body | Returns |
|---|---|---|---|
| `GET` | `/api/services` | — | `200` list of services |
| `POST` | `/api/services` | `{name, description, expectedDurationMinutes, priority}` | `201` new service |
| `PUT` | `/api/services/{id}` | All four service fields | `200` updated service |
| `PATCH` | `/api/services/{id}/status` | `{status: "open"}` or `{status: "closed"}` | `200` updated service |
| `DELETE` | `/api/services/{id}` | — | `204`, no body |

Service responses include `id`, `name`, `description`, `expectedDurationMinutes`, `priority`, `status`, `queueLength` (people waiting in its queue right now), and the calculated `estimatedWaitMinutes`. New services start closed with a generated ID and a count of zero. Updating details preserves the ID, availability and count, and recalculates the estimate using the new duration. The estimate is calculated when returning a service, so it stays in sync with the current count and duration. Clients cannot submit their own estimate.

Names and descriptions are required text, trimmed before validation, with limits of 100 and 1,000 characters. Names must be one line (tabs, line breaks and hidden control characters are rejected) and runs of spaces collapse to one. Active service names must be unique, ignoring case: a duplicate returns `409`. Descriptions may span lines but can't contain hidden control characters. Duration must be a whole number from 1 to 480 (strings, decimals and booleans are rejected). Priority must be `low`, `medium` or `high`. Unknown fields are rejected. Invalid input returns `422` with field errors, missing services return `404`, missing/invalid sessions return `401`, and patient changes return `403`.

The service tests cover create/list/update/delete, availability, permissions, validation boundaries, duplicate names, saving to the database, and rejected requests leaving data unchanged. Deleting a service archives it, removes everyone waiting in its queue, records their Left queue history, and notifies them. An archived service returns `404` for changes and joins.

### Queue endpoints (Module 3)

All queue requests require `Authorization: Bearer <token>`. Each service has one queue.

| Method | Path | Who | Body | Returns |
|---|---|---|---|---|
| `GET` | `/api/queues/me` | anyone signed in | — | `200` your queue entry, or `null` |
| `POST` | `/api/queues/{serviceId}/join` | anyone signed in | — | `201` your new entry |
| `DELETE` | `/api/queues/me` | anyone signed in | — | `204`, you left the queue |
| `GET` | `/api/queues/{serviceId}` | admin | — | `200` the waiting entries, front of the line first |
| `POST` | `/api/queues/{serviceId}/serve-next` | admin | — | `200` `{served, queue}`; `served` is `null` if nobody was waiting |
| `PATCH` | `/api/queues/{serviceId}/entries/{entryId}` | admin | `{priority: "urgent"}` or `{priority: "normal"}` | `200` the reordered queue |

An entry includes `id`, `ticket`, `serviceId`, `serviceName`, `email`, `priority`, `status` (`waiting` or `served`), `position` (1 = next, `null` once served), `peopleAhead`, `estimatedWaitMinutes`, `expectedDurationMinutes`, `joinedAt`, `headsUpSent` (true once this entry's "time to head to the clinic" notification has been sent; see [Smart notification timing](#smart-notification-timing-final-project)), and `updates` (newest first; each has `kind`, `message` and `at`).

**Ordering:** urgent entries go ahead of normal ones. Within the same priority, whoever joined first is served first; a join counter breaks ties when two joins share a timestamp. Everyone joins as `normal`, and only admins can change priority. Service priority (`low`/`medium`/`high`) describes the service and doesn't reorder anyone, because each queue holds a single service.

**Rules:**
- You can be waiting in one queue at a time. Joining a second one returns `409`. A served entry stays visible on `/me` until you join again.
- Closed services can't be joined (`409`), but admins can still serve the people already waiting.
- Leaving when you aren't waiting returns `404`. Leaving moves everyone behind you up.
- Whenever someone's position changes, the backend adds an update (`moved`, `delayed` if they moved back, `served`). The Queue status feed and notifications show these. Databases saved before smart notification timing may also contain `almost-ready` updates from the old position-2 rule.
- After each change, patients whose estimated wait is at or below their heads-up time get a one-time `almost-ready` notification (see [Smart notification timing](#smart-notification-timing-final-project)).
- Each estimate uses `estimate_smart_wait(position - 1, duration, historical_average_wait)`, using the service's current duration and recent served-visit history. The next person in line always has zero estimated queue wait.
- On every start, the backend seeds demo patients: 4 in Sick Visit and 2 in Flu Shot.

Unknown services return `404` (`Service not found.`), and an entry ID that isn't waiting in that queue returns `404`. Invalid priorities or extra fields return `422`. Patients calling admin routes get `403`.

### Smart wait-time estimation (Module 4 / Final project)

QueueSmart's smart feature is a **rules-based, history-assisted wait estimate**. It combines the number of people currently ahead with observed waiting times for the same clinic service. It requires no external AI API or machine-learning model.

**How it works:**

1. `estimate_wait(people_ahead, duration_minutes)` calculates the live baseline: people ahead × the service's expected duration.
2. `HistoryStore.average_wait_for_service()` reads up to the **20 most recently finished served visits** for that service from SQLite and averages their recorded `waited_minutes`. Visits where someone left the queue are excluded.
3. When history exists, `estimate_smart_wait()` returns `round(0.75 × live baseline + 0.25 × historical average)` in whole minutes.
4. Without served-visit history, it returns the live baseline. With no one ahead, it always returns **0**, even when history exists.

For example, four people ahead at 12 minutes each gives a live baseline of 48 minutes. If recent served visits averaged 24 minutes, the smart estimate is `round(0.75 × 48 + 0.25 × 24) = 42 minutes`. Without history, the same queue returns 48 minutes.

**What makes it smart and how it helps students:** the estimate responds to both the current line and the service's recent recorded experience instead of relying only on a fixed duration. The current queue has the larger weight so it remains the primary signal. Students can review this estimate before joining and follow it as their position changes. It is an estimate, not an appointment time or a guarantee; improved prediction accuracy has not been measured. Historical waits also reflect past queue lengths and do not directly measure treatment duration.

**Integration:** serving a patient records the completed visit and actual elapsed wait in the persistent History table. The service API passes `queueLength` as people ahead for a prospective student; the queue API passes `position - 1` for a student already waiting. Both use the same smart helper and the same service-specific history. Their responses expose `estimatedWaitMinutes`, which the dashboard service cards, join page and My queue page display. Queue status refreshes every three seconds; service previews reload when their page opens or the tab regains focus. Closed services still return a numeric estimate, while the student UI displays "Unavailable".

Counts must be non-negative whole numbers, durations must be positive whole numbers, and supplied historical averages must be non-negative numbers; invalid values raise `ValueError`. Tests in `backend/tests/test_wait_time.py` cover the weighted calculation, missing history, zero wait and validation. API and database tests additionally cover queue changes, recorded history and response values.

### Smart notification timing (Final project)

**The problem.** Our A1 design noted that if a notification arrives too late the patient may miss their turn, and if it arrives too early they sit in the waiting room anyway. QueueSmart used to send its "almost ready" alert at a fixed point, queue position 2, no matter how long the service takes or how far away the patient is.

**What we built.** Each patient chooses a **heads-up time**: how many minutes of notice they need to get to the clinic (for example, a 10-minute walk from the library). The backend sends the "time to head over" notification when the patient's **estimated wait** drops to that many minutes or fewer, instead of at a fixed position.

**What makes it smart.** The trigger is based on predicted time, not a place in line. It reuses the [smart wait estimate](#smart-wait-time-estimation-module-4--final-project), which blends the live queue with recent served-visit history, so it adapts to each service's typical duration, to how fast the clinic has really been moving, and to each patient's own needs. Position 2 of a 5-minute flu shot (5 minutes away) and position 2 of a 12-minute sick visit (12 minutes away) are treated differently, and a patient with a 30-minute walk is told earlier than one sitting next door. No external AI service or model is used.

**How it improves the experience.** Patients who are far away get enough notice not to miss their turn; patients who are close by aren't pulled back too early to sit and wait. The message says how long is left ("About 8 minutes left: time to head to the clinic."), so the patient can plan the trip. The Queue Status page shows "We'll notify you about 10 min before your turn" with a link to change it, and its "Almost ready" badge turns on at the same moment the heads-up is sent.

**How it integrates.**

- **Database:** a new `UserProfile.notify_lead_minutes` column: `INTEGER NOT NULL DEFAULT 10`, with `CHECK (typeof(notify_lead_minutes) = 'integer' AND notify_lead_minutes BETWEEN 1 AND 60)`, so SQLite itself rejects values out of range, decimals, text and null. Existing databases are upgraded automatically on startup: `database.upgrade_schema()` checks `PRAGMA table_info` inside a `BEGIN IMMEDIATE` transaction and runs `ALTER TABLE UserProfile ADD COLUMN ...` only if the column is missing. Existing profiles get the default of 10 minutes; repeating the upgrade, or two processes starting at once, is safe.
- **Profile API:** `GET /api/auth/profile` returns `notify_lead_minutes`; `PUT /api/auth/profile` and `POST /api/auth/register` accept it. It must be a whole number from 1 to 60 (`StrictInt`, so `"10"`, `10.5` and `true` are rejected). Leaving it out keeps the saved value (or the default for a new account); `null` is rejected. Invalid values return `422` in the usual shape, for example `{"detail": "Please fix the highlighted fields.", "errors": {"notify_lead_minutes": "Choose a heads-up time between 1 and 60 minutes."}}`.
- **Profile page:** a "Queue heads-up time" dropdown (5, 10, 15, 20 or 30 minutes; a different value saved through the API is also listed).
- **Wait estimate:** after every queue change that renumbers the line (join, leave, serve next, priority change), `QueueStore._send_heads_ups()` estimates each waiting patient's wait exactly as the queue API shows it: `estimate_smart_wait(position - 1, the service's current duration, HistoryStore.average_wait_for_service(...))`. It reads inside the same transaction, so a visit that was just served already counts.
- **Notifications:** the heads-up uses the existing `almost-ready` notification kind (title "Almost ready"), so the notification table, its `CHECK` on kinds, the API and the frontend needed no changes. It commits in the same transaction as the queue change, so a failed change sends nothing.

**The trigger rule** (`notification_timing.py`): send the heads-up when `estimated wait <= heads-up time`.

- An estimate exactly equal to the heads-up time triggers it; one minute more does not.
- The patient at position 1 has an estimated wait of 0, so they always qualify (the heads-up time is at least 1). This is the safety net: nobody reaches the front without being told.
- **Once per queue entry.** The notification's event key is `heads-up`, and `(entry_id, event_key)` is unique in the Notification table, so later queue changes and restarts can't add a second one. An entry that was already alerted under the old position-2 rule (in a database saved before this feature) isn't alerted again. Joining a queue again creates a new entry, which gets its own heads-up.
- Saving a longer heads-up time while waiting, or an admin shortening a service's duration, re-checks the line right away (`QueueStore.send_due_heads_ups`), since either can make a heads-up due without anyone moving.
- Estimates only change on these events; there is no background timer. A patient whose wait shrinks only because time passes (no one is served yet) is told at the next queue event. Serving and leaving are what move a line, so in practice the check runs exactly when the estimate changes.

**Replacing the fixed position-2 alert.** We removed the old trigger instead of keeping it as a fallback. Keeping it would override the patient's own choice: someone who asked for 5 minutes' notice would still be told to come back 12 minutes early at position 2 of a sick visit, which is the "too early" problem this feature fixes. The fallback is unnecessary, because position 1 always qualifies. Position 2 now gets a normal "You moved up to position 2." update in the status feed. The patient screens' "Almost ready" status (the badge on the dashboard, join page and Queue Status page, the "head to the clinic now" callout and the progress steps) comes from each queue entry's `headsUpSent` field, which is true exactly when the heads-up notification has been sent. So the status always matches the notification, and stays on once sent, even if an urgent patient later moves ahead. Startup recovery of notifications for databases saved before notifications existed still rebuilds their old position-based alert, and only for those entries, so restarts never duplicate a heads-up.

**Tests.** `test_notification_timing.py` covers the rule and its boundaries (equal, one minute above, position 1 with the shortest setting), per-patient settings, history blending, the service's current or join-time duration, once-per-entry through later changes, restarts and backfill, and rollback. `test_notify_lead_setting.py` covers storage, the database `CHECK`, upgrading an old-format database (including repeated and concurrent upgrades) and persistence across reopening. `test_notify_lead_api.py` covers the profile API, `422` validation, per-user values and the re-checks. `test_heads_up_status.py` checks that `headsUpSent` matches the notification at every step of a line moving, in both the patient and admin queue views.

### Notification endpoints (Module 5)

All requests require `Authorization: Bearer <token>`. Each account sees and changes only its own notifications. No email or SMS is sent.

| Method | Path | Body | Returns |
|---|---|---|---|
| `GET` | `/api/notifications` | — | `200` notifications, newest first |
| `PATCH` | `/api/notifications/{id}/read` | `{read: true}` or `{read: false}` | `200` updated notification |
| `POST` | `/api/notifications/read-all` | — | `204`, all of your current notifications marked read |

A notification contains `id`, `entryId`, `ticket`, `serviceId`, `serviceName`, `kind`, `category`, `title`, `message`, `at` and `read`. Kinds are `joined`, `moved`, `delayed`, `almost-ready`, `served` and `left`. Mutating a queue saves notifications in SQLite; reading an endpoint never generates duplicate events. The `almost-ready` alert is sent once per queue entry when the patient's estimated wait reaches their heads-up time (position 1 always qualifies), whether that happens on joining, when the line moves or after a priority change. See [Smart notification timing](#smart-notification-timing-final-project). The database keeps both the feed and read state across backend restarts.

The read flag is a required JSON boolean; strings, numbers, nulls and extra fields return `422`. Notification IDs must be UUIDs; malformed/overlong IDs return `422`. Unknown IDs and another account's IDs both return `404`. Missing or invalid sessions return `401`.

### History endpoint (Module 6)

`GET /api/history` requires a bearer token and returns only the current account's completed queue visits, newest completion first. New accounts start with an empty history. Waiting entries are shown on Queue status, and enter history once served or left.

Each record contains `id` (the queue entry ID), `ticket`, `serviceId`, `serviceName`, `joinedAt`, `finishedAt`, `outcome` (`served` or `left`), and `waitedMinutes` (elapsed whole minutes, rounded down, never negative). Service details are retained even after a service is renamed or deleted. Rejoining does not erase earlier visits. History is created by the backend queue operations even if the student has closed the browser; clients cannot submit fabricated completion records. Missing or invalid sessions return `401`.

The Module 5/6 tests cover join and near-turn triggers, serving, leaving, priority changes, duplicate/failed operations, account isolation, read-state validation, history ordering and wait calculation, service deletion, and isolated test resets. A4 persistence tests additionally verify both activity tables and saved read state across backend restarts. Run the full suite with `pytest`; the existing 80% coverage requirement also applies to these modules. Backend tests are required for A3/A4.

### Report endpoints (Final project)

Both endpoints require an **admin** session (`401` without one, `403` for patients) and take the same optional query filters:

| Parameter | Meaning |
| --- | --- |
| `start`, `end` | Inclusive dates (`YYYY-MM-DD`). Visits count on the local day the patient **joined** the queue. `start` after `end` returns `422`. |
| `serviceId` | Limit the report to one service (archived services work too). Unknown IDs return `404`. |
| `tzOffset` | The browser's `Date.getTimezoneOffset()` in minutes (−840 to 840), so date filters and times match the admin's clock. Defaults to UTC. |

- `GET /api/reports` returns JSON for the reports page: `summary` (`totalVisits`, `served`, `left`, `uniquePatients`, `averageWaitMinutes`, `longestWaitMinutes`, `servedRate`, `waitingNow`, `busiestHour`), `services` (details, open/closed/archived status, people waiting now and visit statistics), `patients` (name, email, visit counts, average wait, first/last visit, services used) and `visits` (every finished visit, newest first).
- `GET /api/reports/export?format=csv|pdf` downloads the same report. The CSV holds four stacked sections (Summary, Services, Patients, Visits) and opens in Excel; cells that start with `=`, `+`, `-` or `@` are prefixed with `'` so patient-entered names can't run as spreadsheet formulas. The PDF (ReportLab) has the same sections as tables with page numbers. Downloads are sent with `Cache-Control: no-store`.

Wait statistics count **served** visits only, because patients who left never finished waiting. Reports read the History table, so they include visits from services that were later deleted.

**Submission example:** [Generated CSV report](docs/examples/queuesmart-report-example.csv) and [generation steps, contents and access explanation](docs/examples/README.md). The example contains fictional data from a separate temporary database.

**Demo data:** a new database has patients waiting but no finished visits yet. To fill reports for a demo, add two weeks of past weekday visits from 12 demo patients (it does nothing if visits are already saved; `--force` adds more):

```bash
cd backend
.venv/Scripts/python -m app.demo_activity   # macOS/Linux: .venv/bin/python -m app.demo_activity
```

### Authentication rules

- **Email (username):** trimmed and lowercased, at most 254 characters (64 before the @). Checked against an **allowlist** regex of characters found in real addresses, so quotes, `;`, `=`, spaces, `/` and `*` can never get through. `--` (SQL comment) and `..` are rejected too. Parameterized SQL queries protect database operations from SQL injection.
- **Password at sign-up:** 8–64 characters (and at most 72 bytes, bcrypt's limit), with at least one uppercase letter and one special character (anything that isn't a letter, digit or space).
- **Password at login:** required, same length cap.
- **Types and extra fields:** values must be strings (no numbers or lists). Unknown fields are rejected, so a client can't send `"role": "admin"`.
- **Passwords** are hashed with **bcrypt** (cost 12) and never stored or returned in plain text.
- **Roles:** admin if the email's name part contains "admin" (`clinic.admin@university.edu` yes, `jane@admin.edu` no). Admin-only endpoints use the `require_admin` dependency: `401` without a session, `403` for patients.
- **Sessions** last 7 days. The server keeps only a SHA-256 hash of each token.

### Errors

| Status | When | Body |
|---|---|---|
| `401` | Wrong email/password, or a missing, expired or revoked token | `{detail}` (one generic login message, so it doesn't reveal which emails exist) |
| `403` | A patient calls an admin-only endpoint | `{detail}` |
| `404` | A service ID does not exist, a queue entry isn't waiting, or you leave without being in a queue | `{detail}` |
| `409` | Registering an email that already has an account, creating or renaming a service to a name another active service uses, joining a closed service, or joining while already waiting | `{detail}` |
| `422` | Missing fields, wrong types, values too long, or a rule failed | `{detail, errors: {field: message}}` |
