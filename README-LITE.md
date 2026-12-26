# CareShift

**Staff workload and estimated operational fatigue risk for an emergency department.**
A web application built for the Software Engineering course project, implemented with the
**Python standard library only** so it runs on a machine where nothing can be installed.

No Flask, no SQLAlchemy, no Jinja2, no React, no Node, no build step, no external services.

## Run it

```bash
python app.py
```

Then open <http://127.0.0.1:5000>. The database `careshift.db` is created and filled with the
demonstration dataset on first run. If port 5000 is busy:
`CARESHIFT_PORT=5055 python app.py` (Windows: `set CARESHIFT_PORT=5055`).

Tested on Python 3.10; written to run unchanged on 3.10 through 3.14 (no removed stdlib modules,
no deprecated date/datetime SQLite adapters, no `datetime.utcnow()`). Imports used: `http.server`, `socketserver`,
`sqlite3`, `hashlib`, `hmac`, `urllib.parse`, `http.cookies`, `html`, `os`, `re`, `sys`,
`threading`, `datetime`.

## Demo accounts

| Role | Username | Password | Notes |
|---|---|---|---|
| Supervisor (ER head nurse) | `supervisor` | `super123` | full operational access |
| Medical staff (Sara Ahmed) | `nurse1` | `nurse123` | low FRI |
| Medical staff (Mona Khaled) | `nurse2` | `nurse123` | |
| Medical staff (Youssef Adel) | `nurse3` | `nurse123` | **high FRI**, good for the demo |
| Medical staff (Omar Samir) | `nurse5` | `nurse123` | has a break in progress |
| Administrator | `admin` | `admin123` | accounts, roles, skills, audit |

`nurse4`, `nurse6`, `nurse7` also exist (password `nurse123`). `nurse8` is **deliberately
deactivated** to demonstrate that inactive accounts cannot sign in and are excluded from
recommendations.

The dataset is **simulated** demonstration data, labelled as such in the interface. It is the only
place in the system where staff, tasks and shifts are invented.

## What is in the box

```
app.py                     http.server, routing table, sessions, static files
handlers.py                one function per route: validation + page assembly
web.py                     Request/Response objects, in-memory session store
data.py                    every SQL query the application needs
db.py                      schema, connection helper, demonstration dataset
security.py                PBKDF2-SHA256 password hashing, timestamp helpers
ui.py                      design system: layout, sidebar, topbar, cards, tables, charts, badges
views_auth.py              login page
views_supervisor.py        supervisor pages
views_staff.py             medical staff pages
views_admin.py             administrator pages
services/fatigue.py        Predictive Fatigue Model (AI Fatigue Score, FRI)
services/recommendation.py eligibility, ranking, Readiness Score, explanation, revalidation
services/forecast.py       Workload & Surge Forecasting (hourly profile, next 2 hours)
services/breaks.py         break lifecycle and delayed-break detection
services/alerts.py         operational alerts (deduplicated) and user notifications
static/app.css             design tokens, layout and components
static/fonts/              Inter (vendored woff2, served locally, works offline)
DEMO.md                    click-by-click viva script
```

## Pages by role

**Supervisor** - Dashboard, Staff Management (list, add, edit, detail, duty and availability
toggles), Shift Management (week grid, create shift, assign and remove staff), Task Management
(list by status, create, detail, status), Task Assignments (ranked recommendation, override
justification, high-risk confirmation, reject), Break Management (full lifecycle), Assistance
Requests (review, resolve, reject), Alerts & Notifications, Audit Log, Profile / Settings.

**Medical staff** - Dashboard, My Tasks, task detail with status update, My Breaks (request,
start, end), Request Assistance, Notifications, Profile.

**Administrator** - Admin Dashboard, User Management (create, activate, deactivate), Staff
Profiles, Role Management, Skills Management, Audit Log, Profile / Settings.

## Business rules and where they are enforced

| Rule | Where |
|---|---|
| Authentication and role-based access | `web.py` sessions + `handlers.require()` on every route |
| Only supervisors create tasks and confirm assignments | routes exist only under `/supervisor` |
| A task needs a priority and a required skill | `handlers.task_new_post` |
| Eligibility: active account, on duty, on an active shift, available, not on a break, holds the skill, below the task cap | `services/recommendation.py::_exclusion_reasons` |
| Eligibility is re-checked when the assignment is saved | `recommendation.revalidate()` inside `handlers.task_assign` |
| Ranking: FRI ascending, then workload points ascending, then active task count, then shift assignment ID ascending | `recommendation.evaluate()` sort key |
| Override of the top-ranked candidate requires a written justification, stored on the assignment | `handlers.task_assign` + `task_assignment.override_justification` |
| All eligible candidates at FRI >= 70 require a second supervisor confirmation, stored on the assignment | `handlers.task_assign` + `task_assignment.high_risk_confirmed` |
| Nothing is ever assigned automatically | the assignment page has no side effects |
| A break request never cancels tasks; approval does not change availability | `services/breaks.py` |
| Every assignment or status change recalculates workload and FRI | scores are computed per request from the database |
| Staff can only touch their own tasks | `handlers._my_task` |
| Alerts only for real operational conditions; notifications are separate | `services/alerts.py`, `notification` table |
| Audit trail of real actions | `data.log_audit()` called from every mutating handler |

## The three AI models

The project document (Part 5, "AI Component Description") requires three AI models. All three
are implemented in `services/`, named exactly as the document names them, and every number they
produce is shown in the interface with the inputs behind it.

**What they are, honestly.** The document allows a prototype built on simulated data. These are
deterministic prototype models with fixed coefficients. There are no trained weights, no real
hospital data, no ML library and no external service. Each model is a formula you can read and
check in the file named below, and the interface says so where the numbers are shown.

| Model | Requirement IDs | File | What it produces |
|---|---|---|---|
| Predictive Fatigue Model (ML Regression) | FR-05, FR-10 | `services/fatigue.py` | AI Fatigue Score (FRI, 0-100%) and the Low/Moderate/High risk band, with the three input sub-scores |
| Smart Matching & Recommendation | FR-05, FR-06 | `services/recommendation.py` | Ranked eligible staff, a Readiness Score (%) per candidate, and an Explainable AI tooltip for the top candidate |
| Workload & Surge Forecasting (Time-Series) | FR-10 | `services/forecast.py` | Hourly case volume for the next 2 hours, the predicted percentage change, a surge alert and a staffing recommendation |

### 1. Predictive Fatigue Model (services/fatigue.py)

```
H = min(100, consecutive_working_hours / 8  * 100)
B = min(100, hours_since_last_break   / 4  * 100)
W = min(100, active_workload_points   / 20 * 100)

FRI = 0.40 * H + 0.30 * B + 0.30 * W
```

Risk categories: **0 <= FRI < 40 Low (green)**, **40 <= FRI < 70 Moderate (yellow)**,
**70 <= FRI <= 100 High (red)**. Active workload points are the sum of `workload_points` for
tasks in status Assigned or In Progress. Every constant (the three full-score values, the three
weights, the band boundaries, the alert threshold) is in `FATIGUE_CONFIG` at the top of the file.

The three inputs, their 0-100 sub-scores and their weighted contribution are returned with every
prediction, so the interface shows the working behind the number instead of a bare percentage:
the staff detail page prints the full breakdown, and the FRI column on the supervisor dashboard
carries the same breakdown in a tooltip.

FRI is labelled **AI Fatigue Score (FRI)** everywhere, with the disclaimer:
*"FRI is an operational estimate based on recorded workload, working hours, and break information.
It is not a medical assessment."*

### 2. Smart Matching & Recommendation (services/recommendation.py)

Eligibility first (BR-01): active account, on duty, on the running shift, available, not on a
break, holds the required skill, below the active-task cap. Only eligible staff are ranked.

```
readiness = 100 - (0.55 * FRI + 0.30 * workload pressure + 0.15 * task load)
workload pressure = min(100, active workload points / 20 * 100)
task load         = min(100, active task count / 5 * 100)
```

Ranking itself stays the documented rule: **FRI ascending, then workload points ascending, then
active task count, then shift assignment ID** (the last key only makes ties reproducible). The
Readiness Score is a display score that explains how ready a candidate is; it is not the sort key.

The assignment page shows the **AI Suggestion Card** for the top candidate: Readiness Score ring,
FRI, workload points, active tasks, the written reasons, and an **Explainable AI tooltip** that
lists the same reasoning plus the scoring formula and the note that the coefficients are fixed.
Every ranked candidate also shows its Readiness Score next to FRI, workload and active tasks.

### 3. Workload & Surge Forecasting (services/forecast.py)

```
hourly_volume(day, hour) = BASE_HOURLY_VOLUME * HOUR_SHAPE[hour]
                           * DAY_FACTOR[weekday] * (1 + NOISE_SPREAD * seeded_noise(day, hour))
capacity_per_hour        = on-duty staff * CASES_PER_STAFF_PER_HOUR
```

`HOUR_SHAPE` is a typical emergency-department daily curve (quiet before dawn, busiest between
17:00 and 20:00), `DAY_FACTOR` lifts weekends, and `seeded_noise()` is a hash of the date and the
hour, so the simulated series is reproducible instead of random on every page load.

The forecast is the same profile evaluated for the next 2 hours. A surge alert is raised, and
stored as an alert row, when the forecast rises by **25% or more** over the last two hours *and*
the forecast volume is at least 60% of capacity (a large percentage rise from a very low
night-time base is not a surge), or when the predicted volume goes above the department's current
capacity. The alert carries a
staffing recommendation derived from the gap between the peak forecast and capacity, for example:
*"AI Surge Alert: expected +40% emergency surge in the next 2 hours (peak 24.0 cases/h at 18:00).
Prepare 2 backup nurses for 18:00 and hold non-urgent breaks for the next 2 hours."*

The supervisor dashboard shows the forecast as a bar chart (recorded hours in blue, forecast hours
in the alert colour), the predicted change, the peak hour and the capacity comparison, plus the
alert banner when the threshold is crossed.

**Demo aid.** The alert only fires when the simulated profile really crosses its threshold, which
is late afternoon and evening. To show it at any hour in a viva, start the app with
`CARESHIFT_FORECAST_HOUR=17 python app.py` (Windows: `set CARESHIFT_FORECAST_HOUR=17`). That pins
the hour the simulated profile is evaluated at and changes nothing else in the application.

## Design system

Colours, radii, spacing and every component live in `static/app.css`; markup for the layout,
sidebar, topbar, stat cards, badges, tables, buttons, forms, empty states and charts lives in
`ui.py`. No page styles itself. Fonts are vendored, so nothing is fetched from the internet.

Charts (workload distribution, fatigue distribution) are drawn with inline CSS and SVG from real
database values and show an empty state when there is no data.

The layout is responsive down to 390px: the sidebar collapses behind a menu button, cards stack
into one column, and tables scroll inside their card instead of breaking the page.

## If an old database is in the folder

`careshift.db` carries a schema version. On startup the app checks it (and the columns it
depends on). If the file was written by an older build it is renamed to
`careshift.db.old-<timestamp>` and a fresh demo database is created, with one line printed in the
terminal. An old or damaged file therefore never causes an error inside the app.

If something unexpected does fail, the page shows a short reference code, the full traceback is
printed in the terminal and appended to `careshift-errors.log` next to `app.py`.

## Putting it on the internet

The folder is ready for a free Render web service: `render.yaml`, `Procfile` and an empty
`requirements.txt` are included, and `app.py` reads the `PORT` environment variable and listens on
`0.0.0.0` when the host sets one. Locally nothing changes: with no `PORT` set it still runs on
`http://127.0.0.1:5000`.

Sessions are signed cookies, not server memory, so a restart or a second worker does not sign
people out. The signing key comes from `CARESHIFT_SECRET` when the host provides one, otherwise
from `.careshift-secret` next to `app.py`.

Step by step, in plain language: **DEPLOY.md**.

## Notes and limitations

* Sessions are signed cookies with a 7 day lifetime. Flash messages (the short confirmations shown
  after a redirect) are the only thing kept in memory, so they can be lost on a restart.
* No CSRF token (prototype scope). Passwords are hashed with PBKDF2-SHA256, never stored or shown
  in plain text.
* No patient data is stored. Tasks refer to bays and beds.
* No integration with a hospital system; single department, single site.
* The break duration is recorded but not enforced with a timer; the supervisor sees the elapsed
  time and can end a break.
* Role definitions are fixed in this prototype; Role Management shows the matrix and the accounts
  per role rather than editing permissions.
