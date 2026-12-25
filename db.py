"""SQLite schema and demo seed for CareShift-Lite.

Only the Python standard library is used: sqlite3, datetime, os.

The seed data is a SIMULATED demonstration dataset (see README-LITE.md); it is
labelled as such in the interface footer.
"""

import os
import sqlite3
from datetime import datetime, timedelta

from security import hash_password, to_str

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "careshift.db")

# Bump this whenever the schema changes. A database file written by an older
# version is detected on startup, moved aside and rebuilt automatically, so an
# old careshift.db can never cause an error later.
SCHEMA_VERSION = "3"

SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL,
    staff_id INTEGER REFERENCES staff(id),
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS staff (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    job_title TEXT NOT NULL DEFAULT 'Nurse',
    phone TEXT,
    on_duty INTEGER NOT NULL DEFAULT 0,
    available INTEGER NOT NULL DEFAULT 1,
    on_break INTEGER NOT NULL DEFAULT 0,
    last_break_at TEXT,
    shift_started_at TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS skill (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL
);
CREATE TABLE IF NOT EXISTS staff_skills (
    staff_id INTEGER NOT NULL REFERENCES staff(id),
    skill_id INTEGER NOT NULL REFERENCES skill(id),
    PRIMARY KEY (staff_id, skill_id)
);
CREATE TABLE IF NOT EXISTS shift (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    start TEXT NOT NULL,
    end TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS shift_assignment (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shift_id INTEGER NOT NULL REFERENCES shift(id),
    staff_id INTEGER NOT NULL REFERENCES staff(id),
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS task (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT,
    priority TEXT NOT NULL,
    workload_level TEXT NOT NULL DEFAULT 'Low',
    required_skill_id INTEGER NOT NULL REFERENCES skill(id),
    workload_points INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'Pending',
    created_at TEXT NOT NULL,
    updated_at TEXT
);
CREATE TABLE IF NOT EXISTS task_assignment (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER NOT NULL REFERENCES task(id),
    staff_id INTEGER NOT NULL REFERENCES staff(id),
    assigned_by_id INTEGER REFERENCES users(id),
    assigned_at TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1,
    shift_assignment_id INTEGER,
    override_justification TEXT,
    high_risk_confirmed INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS break_request (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    staff_id INTEGER NOT NULL REFERENCES staff(id),
    request_type TEXT NOT NULL DEFAULT 'Break',
    reason TEXT,
    status TEXT NOT NULL DEFAULT 'Pending',
    requested_minutes INTEGER,
    created_at TEXT NOT NULL,
    decided_by_id INTEGER REFERENCES users(id),
    decided_at TEXT,
    actual_start_at TEXT,
    actual_end_at TEXT
);
CREATE TABLE IF NOT EXISTS assistance_request (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    staff_id INTEGER NOT NULL REFERENCES staff(id),
    task_id INTEGER REFERENCES task(id),
    request_type TEXT NOT NULL DEFAULT 'Assistance',
    reason TEXT,
    status TEXT NOT NULL DEFAULT 'Pending',
    resolution_notes TEXT,
    created_at TEXT NOT NULL,
    decided_by_id INTEGER REFERENCES users(id),
    decided_at TEXT
);
CREATE TABLE IF NOT EXISTS alert (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_type TEXT NOT NULL,
    message TEXT NOT NULL,
    staff_id INTEGER REFERENCES staff(id),
    task_id INTEGER REFERENCES task(id),
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notification (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    notification_type TEXT NOT NULL,
    message TEXT NOT NULL,
    link TEXT,
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_id INTEGER REFERENCES users(id),
    actor_name TEXT,
    action TEXT NOT NULL,
    entity_type TEXT,
    entity_id INTEGER,
    detail TEXT,
    created_at TEXT NOT NULL
);
"""


def get_conn():
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_conn()
    conn.executescript(SCHEMA)
    conn.execute(
        "INSERT OR REPLACE INTO schema_meta (key, value) VALUES ('version', ?)",
        (SCHEMA_VERSION,),
    )
    conn.commit()
    conn.close()


# Columns that must exist for this version of the application to work. Used to
# recognise a database created by an older build even if its version row is
# missing or unreadable.
REQUIRED_COLUMNS = {
    "users": {"id", "username", "password_hash", "role", "staff_id", "is_active", "created_at"},
    "staff": {"id", "full_name", "job_title", "on_duty", "available", "on_break",
              "last_break_at", "shift_started_at"},
    "task": {"id", "title", "priority", "workload_level", "required_skill_id",
             "workload_points", "status"},
    "task_assignment": {"id", "task_id", "staff_id", "active", "shift_assignment_id",
                        "override_justification", "high_risk_confirmed"},
    "break_request": {"id", "staff_id", "status", "requested_minutes", "actual_start_at",
                      "actual_end_at"},
    "assistance_request": {"id", "staff_id", "status", "resolution_notes"},
    "alert": {"id", "alert_type", "message", "is_read", "created_at"},
    "notification": {"id", "user_id", "notification_type", "message", "is_read"},
    "audit_log": {"id", "actor_id", "action", "entity_type", "entity_id", "detail"},
}


def schema_is_current(conn):
    """True when this file matches the schema the application expects."""
    try:
        row = conn.execute(
            "SELECT value FROM schema_meta WHERE key = 'version'").fetchone()
        if row is None or row["value"] != SCHEMA_VERSION:
            return False
        for table, columns in REQUIRED_COLUMNS.items():
            found = {info["name"] for info in conn.execute(
                "PRAGMA table_info({})".format(table))}
            if not info_ok(found, columns):
                return False
        return True
    except sqlite3.DatabaseError:
        return False


def info_ok(found, required):
    return bool(found) and required.issubset(found)


def ensure_schema():
    """Prepare the database file. Returns 'created', 'ok' or 'rebuilt'."""
    if not os.path.exists(DB_PATH):
        init_db()
        return "created"

    current = False
    try:
        conn = get_conn()
        try:
            current = schema_is_current(conn)
        finally:
            conn.close()
    except sqlite3.DatabaseError:
        current = False

    if current:
        return "ok"

    # Old or unreadable database: keep it, but start from a clean one.
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = "{}.old-{}".format(DB_PATH, stamp)
    try:
        os.replace(DB_PATH, backup)
    except OSError:
        try:
            os.remove(DB_PATH)
        except OSError:
            pass
    init_db()
    return "rebuilt"


def is_seeded():
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
    conn.close()
    return count > 0


SKILL_NAMES = (
    "Triage",
    "Medication Administration",
    "IV Insertion",
    "Wound Care",
    "Patient Monitoring",
    "Documentation",
)

STAFF_SPEC = [
    # name, title, phone, on_duty, available, on_break, hours_since_shift_start, hours_since_break, skills
    ("Sara Ahmed", "Senior Nurse", "0100 111 2233", 1, 1, 0, 3.0, 1.0,
     ["Triage", "Patient Monitoring", "Documentation"]),
    ("Mona Khaled", "ER Nurse", "0100 222 3344", 1, 1, 0, 2.0, 1.0,
     ["Medication Administration", "IV Insertion"]),
    ("Youssef Adel", "ER Nurse", "0100 333 4455", 1, 1, 0, 9.0, 5.0,
     ["Triage", "Wound Care"]),
    ("Hana Mostafa", "Nurse", "0100 444 5566", 1, 1, 0, 5.0, 2.0,
     ["Patient Monitoring", "Documentation"]),
    ("Omar Samir", "ER Nurse", "0100 555 6677", 1, 1, 1, 4.0, 0.2,
     ["IV Insertion", "Medication Administration", "Wound Care"]),
    ("Nour Hassan", "Senior Nurse", "0100 666 7788", 1, 1, 0, 6.0, 3.0,
     ["Medication Administration", "Patient Monitoring", "Documentation"]),
    ("Karim Nabil", "Nurse", "0100 777 8899", 1, 0, 0, 2.0, 0.5,
     ["Triage", "IV Insertion"]),
    ("Laila Ibrahim", "Nurse", "0100 888 9900", 0, 1, 0, None, None,
     ["Wound Care", "Documentation"]),
]

# priority and workload level are separate fields: priority is urgency,
# workload level is how much capacity the task consumes.
TASK_SPEC = [
    # title, description, priority, workload_level, skill, status, assignee, hours_ago
    ("Triage incoming chest-pain patient",
     "New arrival in bay 1 with chest pain and shortness of breath. Immediate triage scoring "
     "and escalation to the duty physician.",
     "Critical", "High", "Triage", "Pending", None, 0.2),
    ("Administer IV antibiotics - bed 4",
     "Post-operative patient in bed 4 is due IV antibiotics. Check allergies, administer and "
     "document the dose.",
     "High", "Medium", "IV Insertion", "In Progress", "Mona Khaled", 2.0),
    ("Wound dressing change - bay 2",
     "Road-traffic patient in bay 2 needs a dressing change and wound assessment.",
     "Medium", "Low", "Wound Care", "Assigned", "Omar Samir", 1.5),
    ("Continuous monitoring - bay 6",
     "Bay 6 patient is on continuous cardiac monitoring; record observations hourly.",
     "High", "Medium", "Patient Monitoring", "Assigned", "Hana Mostafa", 1.2),
    ("Medication round - beds 1-5",
     "Evening medication round for beds 1 to 5, including controlled drugs witnessed by a "
     "second nurse.",
     "Critical", "High", "Medication Administration", "In Progress", "Youssef Adel", 3.0),
    ("Triage walk-in queue",
     "Work through the walk-in queue and assign triage categories.",
     "High", "Medium", "Triage", "Assigned", "Youssef Adel", 2.5),
    ("Documentation catch-up - shift log",
     "Complete the shift log entries for the afternoon admissions.",
     "Low", "Low", "Documentation", "Pending", None, 0.8),
    ("Patient monitoring - bay 3",
     "Half-hourly observations for the elderly patient in bay 3.",
     "Medium", "Low", "Patient Monitoring", "Assigned", "Hana Mostafa", 0.9),
    ("IV insertion - new admission",
     "New admission needs a large-bore IV line before fluids start.",
     "Medium", "Medium", "IV Insertion", "Pending", None, 0.4),
    ("Wound care follow-up - bay 5",
     "Review the sutured laceration in bay 5 and re-dress if needed.",
     "High", "Medium", "Wound Care", "Pending", None, 0.6),
    ("Emergency triage support",
     "Second triage nurse for the resuscitation area during the evening peak.",
     "Critical", "High", "Triage", "Assigned", "Youssef Adel", 3.5),
    ("Discharge paperwork - bed 8",
     "Discharge summary and take-home medication instructions for bed 8.",
     "Low", "Low", "Documentation", "Completed", "Sara Ahmed", 4.0),
    ("Restock emergency trolley",
     "Restock the emergency trolley after the morning procedure.",
     "Low", "Low", "Documentation", "Cancelled", "Nour Hassan", 5.0),
]

ACCOUNTS = [
    ("admin", "admin123", "admin", None),
    ("supervisor", "super123", "supervisor", None),
    ("nurse1", "nurse123", "staff", "Sara Ahmed"),
    ("nurse2", "nurse123", "staff", "Mona Khaled"),
    ("nurse3", "nurse123", "staff", "Youssef Adel"),
    ("nurse4", "nurse123", "staff", "Hana Mostafa"),
    ("nurse5", "nurse123", "staff", "Omar Samir"),
    ("nurse6", "nurse123", "staff", "Nour Hassan"),
    ("nurse7", "nurse123", "staff", "Karim Nabil"),
    ("nurse8", "nurse123", "staff", "Laila Ibrahim"),
]


def _hours_ago(now, hours):
    return to_str(now - timedelta(hours=hours))


def seed_database():
    now = datetime.now()
    conn = get_conn()
    cur = conn.cursor()

    skills = {}
    for name in SKILL_NAMES:
        cur.execute("INSERT INTO skill (name) VALUES (?)", (name,))
        skills[name] = cur.lastrowid

    staff_ids = {}
    for (name, title, phone, on_duty, available, on_break, shift_hours, break_hours,
         skill_names) in STAFF_SPEC:
        cur.execute(
            "INSERT INTO staff (full_name, job_title, phone, on_duty, available, on_break,"
            " last_break_at, shift_started_at, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (name, title, phone, on_duty, available, on_break,
             _hours_ago(now, break_hours) if break_hours is not None else None,
             _hours_ago(now, shift_hours) if shift_hours is not None else None,
             to_str(now)),
        )
        staff_ids[name] = cur.lastrowid
        for skill_name in skill_names:
            cur.execute(
                "INSERT INTO staff_skills (staff_id, skill_id) VALUES (?,?)",
                (staff_ids[name], skills[skill_name]),
            )

    user_ids = {}
    for username, password, role, staff_name in ACCOUNTS:
        # Laila's account is deliberately deactivated: the recommendation must
        # exclude staff whose account is inactive.
        is_active = 0 if username == "nurse8" else 1
        cur.execute(
            "INSERT INTO users (username, password_hash, role, staff_id, is_active, created_at)"
            " VALUES (?,?,?,?,?,?)",
            (username, hash_password(password), role,
             staff_ids[staff_name] if staff_name else None, is_active, to_str(now)),
        )
        user_ids[username] = cur.lastrowid
    supervisor_id = user_ids["supervisor"]

    # --- shifts around the moment of seeding ---------------------------
    current_start = (now - timedelta(hours=7)).replace(minute=0, second=0, microsecond=0)
    current_end = current_start + timedelta(hours=8)
    previous_start = current_start - timedelta(hours=8)
    next_end = current_end + timedelta(hours=8)

    def shift_label(start):
        hour = start.hour
        if 5 <= hour < 12:
            return "Morning"
        if 12 <= hour < 18:
            return "Evening"
        return "Night"

    shift_spec = [
        (previous_start, current_start, ["Laila Ibrahim"]),
        (current_start, current_end,
         ["Sara Ahmed", "Mona Khaled", "Youssef Adel", "Hana Mostafa", "Omar Samir",
          "Karim Nabil", "Nour Hassan"]),
        (current_end, next_end, []),
    ]
    current_shift_id = None
    for start, end, members in shift_spec:
        cur.execute(
            "INSERT INTO shift (name, start, end, created_at) VALUES (?,?,?,?)",
            ("{} ({}-{})".format(shift_label(start), start.strftime("%H:%M"), end.strftime("%H:%M")),
             to_str(start), to_str(end), to_str(now)),
        )
        shift_id = cur.lastrowid
        if start <= now <= end:
            current_shift_id = shift_id
        for member in members:
            cur.execute(
                "INSERT INTO shift_assignment (shift_id, staff_id, created_at) VALUES (?,?,?)",
                (shift_id, staff_ids[member], to_str(now)),
            )

    if current_shift_id is not None:
        running_start = cur.execute(
            "SELECT start FROM shift WHERE id = ?", (current_shift_id,)
        ).fetchone()["start"]
        cur.execute(
            "UPDATE staff SET shift_started_at = ? WHERE on_duty = 1 AND shift_started_at IS NOT NULL"
            " AND shift_started_at < ?",
            (running_start, running_start),
        )

    # --- tasks ---------------------------------------------------------
    workload_points = {"Low": 1, "Medium": 3, "High": 5}
    task_ids = []
    for (title, description, priority, level, skill_name, status, assignee,
         hours_ago) in TASK_SPEC:
        cur.execute(
            "INSERT INTO task (title, description, priority, workload_level, required_skill_id,"
            " workload_points, status, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (title, description, priority, level, skills[skill_name], workload_points[level],
             status, _hours_ago(now, hours_ago), _hours_ago(now, hours_ago)),
        )
        task_id = cur.lastrowid
        task_ids.append(task_id)
        if assignee:
            shift_row = cur.execute(
                "SELECT sa.id FROM shift_assignment sa JOIN shift sh ON sh.id = sa.shift_id"
                " WHERE sa.staff_id = ? AND sh.start <= ? AND sh.end >= ? ORDER BY sh.start DESC"
                " LIMIT 1",
                (staff_ids[assignee], to_str(now), to_str(now)),
            ).fetchone()
            cur.execute(
                "INSERT INTO task_assignment (task_id, staff_id, assigned_by_id, assigned_at,"
                " active, shift_assignment_id, high_risk_confirmed) VALUES (?,?,?,?,1,?,0)",
                (task_id, staff_ids[assignee], supervisor_id,
                 _hours_ago(now, max(hours_ago - 0.3, 0.1)),
                 shift_row["id"] if shift_row else None),
            )

    # --- break requests: the full lifecycle is visible ------------------
    cur.execute(
        "INSERT INTO break_request (staff_id, reason, status, requested_minutes, created_at,"
        " decided_by_id, decided_at, actual_start_at, actual_end_at) VALUES (?,?,?,?,?,?,?,?,?)",
        (staff_ids["Hana Mostafa"], "Observations finished early, quick tea break.", "Completed",
         15, _hours_ago(now, 2.4), supervisor_id, _hours_ago(now, 2.3),
         _hours_ago(now, 2.2), _hours_ago(now, 2.0)),
    )
    cur.execute(
        "INSERT INTO break_request (staff_id, reason, status, requested_minutes, created_at,"
        " decided_by_id, decided_at, actual_start_at) VALUES (?,?,?,?,?,?,?,?)",
        (staff_ids["Omar Samir"], "Quick 15 minute break after the IV round.", "Active",
         15, _hours_ago(now, 0.5), supervisor_id, _hours_ago(now, 0.45), _hours_ago(now, 0.2)),
    )
    cur.execute(
        "INSERT INTO break_request (staff_id, reason, status, requested_minutes, created_at,"
        " decided_by_id, decided_at) VALUES (?,?,?,?,?,?,?)",
        (staff_ids["Karim Nabil"], "Short break before the next admission.", "Rejected",
         10, _hours_ago(now, 1.2), supervisor_id, _hours_ago(now, 1.1)),
    )
    cur.execute(
        "INSERT INTO break_request (staff_id, reason, status, requested_minutes, created_at)"
        " VALUES (?,?,?,?,?)",
        (staff_ids["Nour Hassan"], "Six hours since my last break and I have not eaten.",
         "Pending", 20, _hours_ago(now, 0.3)),
    )
    cur.execute(
        "INSERT INTO break_request (staff_id, reason, status, requested_minutes, created_at)"
        " VALUES (?,?,?,?,?)",
        (staff_ids["Sara Ahmed"], "Back-to-back triage since the shift started.",
         "Pending", 15, _hours_ago(now, 0.2)),
    )

    # --- assistance requests -------------------------------------------
    cur.execute(
        "INSERT INTO assistance_request (staff_id, task_id, reason, status, created_at)"
        " VALUES (?,?,?,?,?)",
        (staff_ids["Karim Nabil"], task_ids[2],
         "Need a second pair of hands to move the patient in bay 5.", "Pending",
         _hours_ago(now, 0.25)),
    )

    conn.commit()

    # --- alerts: only real operational conditions -----------------------
    from services import fatigue as fatigue_service

    tired = conn.execute(
        "SELECT * FROM staff WHERE id = ?", (staff_ids["Youssef Adel"],)
    ).fetchone()
    picture = fatigue_service.compute_fatigue(tired, now)
    conn.execute(
        "INSERT INTO alert (alert_type, message, staff_id, task_id, is_read, created_at)"
        " VALUES ('High Fatigue Risk', ?, ?, NULL, 0, ?)",
        ("{} reached an estimated fatigue risk of {:.0f}/100 ({}). Working hours {:.1f}h, "
         "break delay {:.1f}h, workload {} points.".format(
             tired["full_name"], picture["index"], picture["level"], picture["working_hours"],
             picture["hours_since_break"], picture["workload_points"]),
         tired["id"], _hours_ago(now, 0.4)),
    )

    # --- notifications: information for one user ------------------------
    notifications = [
        (user_ids["nurse3"], "Assignment", "'Medication round - beds 1-5' was assigned to you.",
         "/me/tasks", 0, _hours_ago(now, 3.0)),
        (user_ids["nurse3"], "Task update", "'Triage walk-in queue' moved to In Progress.",
         "/me/tasks", 0, _hours_ago(now, 2.2)),
        (user_ids["nurse5"], "Request decision", "Your break request was approved. Start it when "
         "you are ready.", "/me/breaks", 1, _hours_ago(now, 0.45)),
        (user_ids["nurse6"], "Request submitted", "Your break request is waiting for the "
         "supervisor.", "/me/breaks", 1, _hours_ago(now, 0.3)),
    ]
    for entry in notifications:
        conn.execute(
            "INSERT INTO notification (user_id, notification_type, message, link, is_read,"
            " created_at) VALUES (?,?,?,?,?,?)", entry,
        )

    audit = [
        (supervisor_id, "supervisor", "Shift created", "shift", current_shift_id,
         "Evening shift opened", _hours_ago(now, 8)),
        (supervisor_id, "supervisor", "Assignment approved", "task", task_ids[4],
         "Task #5 assigned to Youssef Adel (top-ranked candidate)", _hours_ago(now, 3)),
        (supervisor_id, "supervisor", "Break approved", "break_request", 2,
         "Omar Samir: 15 minute break", _hours_ago(now, 0.45)),
        (supervisor_id, "supervisor", "Break request rejected", "break_request", 3,
         "Karim Nabil: patient movement in bay 5", _hours_ago(now, 1.1)),
    ]
    for entry in audit:
        conn.execute(
            "INSERT INTO audit_log (actor_id, actor_name, action, entity_type, entity_id, detail,"
            " created_at) VALUES (?,?,?,?,?,?,?)", entry,
        )

    conn.commit()
    conn.close()
    print("CareShift-Lite demo data seeded: 8 staff, 3 shifts, 13 tasks, 10 accounts.")


if __name__ == "__main__":
    init_db()
    if is_seeded():
        print("Database already contains data - delete careshift.db to reseed.")
    else:
        seed_database()
