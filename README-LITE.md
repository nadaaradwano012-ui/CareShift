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
services/fatigue.py        estimated operational fatigue risk (FRI)
services/recommendation.py eligibility, ranking, reasons, high-risk detection, revalidation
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
| Ranking: FRI ascending, then workload points ascending, then shift assignment ID ascending | `recommendation.evaluate()` sort key |
| Override of the top-ranked candidate requires a written justification, stored on the assignment | `handlers.task_assign` + `task_assignment.override_justification` |
| All eligible candidates at FRI >= 70 require a second supervisor confirmation, stored on the assignment | `handlers.task_assign` + `task_assignment.high_risk_confirmed` |
| Nothing is ever assigned automatically | the assignment page has no side effects |
| A break request never cancels tasks; approval does not change availability | `services/breaks.py` |
| Every assignment or status change recalculates workload and FRI | scores are computed per request from the database |
| Staff can only touch their own tasks | `handlers._my_task` |
| Alerts only for real operational conditions; notifications are separate | `services/alerts.py`, `notification` table |
| Audit trail of real actions | `data.log_audit()` called from every mutating handler |

## Fatigue model (services/fatigue.py)

```
H = min(100, consecutive_working_hours / 8  * 100)
B = min(100, hours_since_last_break   / 4  * 100)
W = min(100, active_workload_points   / 20 * 100)

FRI = 0.40 * H + 0.30 * B + 0.30 * W
```

Risk categories: **0 <= FRI < 40 Low**, **40 <= FRI < 70 Moderate**, **70 <= FRI <= 100 High**.
Active workload points are the sum of `workload_points` for tasks in status Assigned or In
Progress. Every constant (the three full-score values, the three weights, the band boundaries, the
alert threshold) is in `FATIGUE_CONFIG` at the top of the file.

FRI is labelled **Estimated Operational Fatigue Risk** everywhere, with the disclaimer:
*"FRI is an operational estimate based on recorded workload, working hours, and break information.
It is not a medical assessment."*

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

## Notes and limitations

* Sessions are held in memory: restarting the server signs everyone out.
* No CSRF token (prototype scope). Passwords are hashed with PBKDF2-SHA256, never stored or shown
  in plain text.
* No patient data is stored. Tasks refer to bays and beds.
* No integration with a hospital system; single department, single site.
* The break duration is recorded but not enforced with a timer; the supervisor sees the elapsed
  time and can end a break.
* Role definitions are fixed in this prototype; Role Management shows the matrix and the accounts
  per role rather than editing permissions.
