# CareShift-Lite

The same CareShift web application, built with the **Python standard library only**.
No Flask, no SQLAlchemy, no Jinja2, nothing to install. It exists so the project can be
demonstrated on a machine where `pip install` is not available.

## Run it

```bash
python app.py
```

Then open <http://127.0.0.1:5000>. That is the whole setup: the database file
`careshift.db` is created and filled with the demo data on first run.

Tested on Python 3.10 and safe on 3.13 / 3.14: it imports only `http.server`,
`socketserver`, `sqlite3`, `hashlib`, `hmac`, `urllib.parse`, `http.cookies`,
`html`, `os`, `re`, `sys`, `threading`, `datetime`.

If port 5000 is busy: `CARESHIFT_PORT=5055 python app.py` (Windows: `set CARESHIFT_PORT=5055`).

## Demo accounts

| Role | Username | Password |
|---|---|---|
| Supervisor (ER head nurse) | `supervisor` | `super123` |
| Staff (nurse) - Sara Ahmed | `nurse1` | `nurse123` |
| Staff (nurse) - Mona Khaled | `nurse2` | `nurse123` |
| Staff (nurse) - Youssef Adel (high fatigue) | `nurse3` | `nurse123` |
| Administrator | `admin` | `admin123` |

## What is inside

```
app.py                    http.server, routing table, sessions, static files
handlers.py               one function per route: validation + page assembly
web.py                    Request/Response objects and the in-memory session store
data.py                   every SQLite query the app needs
db.py                     schema, connection helper, demo seed
security.py               PBKDF2 password hashing, timestamp helpers
services/fatigue.py       fatigue risk index (same constants as the main build)
services/recommendation.py eligibility, ranking, reasons, BR-09 warning
views_common.py           page shell, navbar, badges, login page
views_supervisor.py       supervisor screens
views_staff.py            staff screens
views_admin.py            administrator screen
static/                   Bootstrap 5.3.3 (vendored) and the custom CSS
```

The screens, routes, rules and demo data are the same as the main CareShift build, so
`DEMO.md` from that project applies here unchanged (the URLs are identical).

## Notes

* Sessions live in memory: restarting the server signs everyone out. That is fine for a demo.
* Passwords are hashed with PBKDF2-SHA256 (`hashlib.pbkdf2_hmac`), never stored in plain text.
* Nothing is fetched from the internet except the optional Bootstrap Icons font; the layout
  itself is served from `static/`.
* It is a prototype: fatigue scores are estimates, not clinical measurements.
