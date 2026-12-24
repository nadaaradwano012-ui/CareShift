"""SQLite schema and demo seed for CareShift-Lite.

Only the Python standard library is used: sqlite3, datetime, os.
"""

import os
from datetime import datetime, timedelta

from security import hash_password, to_str
import sqlite3

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "careshift.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL,
    staff_id INTEGER REFERENCES staff(id),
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
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS break_request (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    staff_id INTEGER NOT NULL REFERENCES staff(id),
    request_type TEXT NOT NULL DEFAULT 'Break',
    reason TEXT,
    status TEXT NOT NULL DEFAULT 'Pending',
    created_at TEXT NOT NULL,
    decided_by_id INTEGER REFERENCES users(id),
    decided_at TEXT
);
CREATE TABLE IF NOT EXISTS assistance_request (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    staff_id INTEGER NOT NULL REFERENCES staff(id),
    request_type TEXT NOT NULL DEFAULT 'Assistance',
    reason TEXT,
    status TEXT NOT NULL DEFAULT 'Pending',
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
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_id INTEGER REFERENCES users(id),
    actor_name TEXT,
    action TEXT NOT NULL,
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
    conn.commit()
    conn.close()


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

TASK_SPEC = [
    # title, description, priority, skill, points, status, assignee, hours_ago
    ("Triage incoming chest-pain patient",
     "New arrival in bay 1 with chest pain and shortness of breath. Needs immediate triage "
     "scoring and escalation to the duty physician.",
     "Critical", "Triage", 5, "Pending", None, 0.2),
    ("Administer IV antibiotics - bed 4",
     "Post-operative patient in bed 4 is due IV antibiotics. Check allergies, then administer "
     "and document the dose.",
     "High", "IV Insertion", 3, "In Progress", "Mona Khaled", 2.0),
    ("Wound dressing change - bay 2",
     "Road-traffic patient in bay 2 needs a dressing change and wound assessment.",
     "Medium", "Wound Care", 2, "Assigned", "Omar Samir", 1.5),
    ("Continuous monitoring - bay 6",
     "Bay 6 patient is on continuous cardiac monitoring; record observations hourly.",
     "High", "Patient Monitoring", 3, "Assigned", "Hana Mostafa", 1.2),
    ("Medication round - beds 1-5",
     "Evening medication round for beds 1 to 5, including controlled drugs witnessed by a "
     "second nurse.",
     "Critical", "Medication Administration", 5, "In Progress", "Youssef Adel", 3.0),
    ("Triage walk-in queue",
     "Work through the walk-in queue and assign triage categories.",
     "High", "Triage", 3, "Assigned", "Youssef Adel", 2.5),
    ("Documentation catch-up - shift log",
     "Complete the shift log entries for the afternoon admissions.",
     "Low", "Documentation", 1, "Pending", None, 0.8),
    ("Patient monitoring - bay 3",
     "Half-hourly observations for the elderly patient in bay 3.",
     "Medium", "Patient Monitoring", 2, "Assigned", "Hana Mostafa", 0.9),
    ("IV insertion - new admission",
     "New admission needs a large-bore IV line before fluids start.",
     "Medium", "IV Insertion", 2, "Pending", None, 0.4),
    ("Wound care follow-up - bay 5",
     "Review the sutured laceration in bay 5 and re-dress if needed.",
     "High", "Wound Care", 3, "Pending", None, 0.6),
    ("Emergency triage support",
     "Second triage nurse for the resuscitation area during the evening peak.",
     "Critical", "Triage", 5, "Assigned", "Youssef Adel", 3.5),
    ("Discharge paperwork - bed 8",
     "Discharge summary and take-home medication instructions for bed 8.",
     "Low", "Documentation", 1, "Completed", "Sara Ahmed", 4.0),
    ("Restock emergency trolley",
     "Restock the emergency trolley after the morning procedure.",
     "Low", "Documentation", 1, "Cancelled", "Nour Hassan", 5.0),
]


def _hours_ago(now, hours):
    return to_str(now - timedelta(hours=hours))


def seed_database():
    """Same demo data as the Flask version, so DEMO.md still matches."""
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

    accounts = [
        ("admin", "admin123", "admin", None),
        ("supervisor", "super123", "supervisor", None),
        ("nurse1", "nurse123", "staff", "Sara Ahmed"),
        ("nurse2", "nurse123", "staff", "Mona Khaled"),
        ("nurse3", "nurse123", "staff", "Youssef Adel"),
    ]
    user_ids = {}
    for username, password, role, staff_name in accounts:
        cur.execute(
            "INSERT INTO users (username, password_hash, role, staff_id, created_at)"
            " VALUES (?,?,?,?,?)",
            (username, hash_password(password), role,
             staff_ids[staff_name] if staff_name else None, to_str(now)),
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
        cur.execute(
            "SELECT start FROM shift WHERE id = ?", (current_shift_id,)
        )
        running_start = cur.fetchone()["start"]
        cur.execute(
            "UPDATE staff SET shift_started_at = ? WHERE on_duty = 1 AND shift_started_at IS NOT NULL"
            " AND shift_started_at < ?",
            (running_start, running_start),
        )

    # --- tasks ---------------------------------------------------------
    task_ids = []
    for (title, description, priority, skill_name, points, status, assignee,
         hours_ago) in TASK_SPEC:
        cur.execute(
            "INSERT INTO task (title, description, priority, required_skill_id, workload_points,"
            " status, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?)",
            (title, description, priority, skills[skill_name], points, status,
             _hours_ago(now, hours_ago), _hours_ago(now, hours_ago)),
        )
        task_id = cur.lastrowid
        task_ids.append(task_id)
        if assignee:
            cur.execute(
                "INSERT INTO task_assignment (task_id, staff_id, assigned_by_id, assigned_at, active)"
                " VALUES (?,?,?,?,1)",
                (task_id, staff_ids[assignee], supervisor_id,
                 _hours_ago(now, max(hours_ago - 0.3, 0.1))),
            )

    # --- requests ------------------------------------------------------
    cur.execute(
        "INSERT INTO break_request (staff_id, request_type, reason, status, created_at,"
        " decided_by_id, decided_at) VALUES (?,?,?,?,?,?,?)",
        (staff_ids["Omar Samir"], "Break", "Quick 15 minute break after the IV round.",
         "Approved", _hours_ago(now, 0.5), supervisor_id, _hours_ago(now, 0.4)),
    )
    cur.execute(
        "INSERT INTO break_request (staff_id, request_type, reason, status, created_at)"
        " VALUES (?,?,?,?,?)",
        (staff_ids["Nour Hassan"], "Break", "Six hours since my last break and I have not eaten.",
         "Pending", _hours_ago(now, 0.3)),
    )
    cur.execute(
        "INSERT INTO break_request (staff_id, request_type, reason, status, created_at)"
        " VALUES (?,?,?,?,?)",
        (staff_ids["Sara Ahmed"], "Break", "Back-to-back triage since the shift started.",
         "Pending", _hours_ago(now, 0.2)),
    )
    cur.execute(
        "INSERT INTO assistance_request (staff_id, request_type, reason, status, created_at)"
        " VALUES (?,?,?,?,?)",
        (staff_ids["Karim Nabil"], "Assistance",
         "Need a second pair of hands to move a patient in bay 5.", "Pending",
         _hours_ago(now, 0.25)),
    )

    conn.commit()

    # Fatigue alert uses the same model as the app, so the message is always true.
    from services import fatigue as fatigue_service

    tired = conn.execute(
        "SELECT * FROM staff WHERE id = ?", (staff_ids["Youssef Adel"],)
    ).fetchone()
    picture = fatigue_service.compute_fatigue(tired, now)
    alerts = [
        ("Fatigue",
         "High fatigue risk for {}: {:.0f}/100 ({}). Worked {:.1f}h since shift start, "
         "{:.1f}h since last break, {} active workload points.".format(
             tired["full_name"], picture["index"], picture["level"], picture["working_hours"],
             picture["hours_since_break"], picture["workload_points"]),
         staff_ids["Youssef Adel"], None, 0, _hours_ago(now, 0.4)),
        ("Unassigned Task",
         "New task 'Triage incoming chest-pain patient' (Critical, 5 points) is waiting for a "
         "supervisor decision.", None, task_ids[0], 0, _hours_ago(now, 0.2)),
        ("Unassigned Task",
         "Task 'IV insertion - new admission' (Medium, 2 points) has no assignee.",
         None, task_ids[8], 0, _hours_ago(now, 0.4)),
        ("Unassigned Task",
         "Task 'Wound care follow-up - bay 5' (High, 3 points) has no assignee.",
         None, task_ids[9], 0, _hours_ago(now, 0.6)),
        ("Break Request",
         "Nour Hassan requested a break. Reason: six hours since last break.",
         staff_ids["Nour Hassan"], None, 0, _hours_ago(now, 0.3)),
        ("Assistance Request",
         "Karim Nabil requested assistance. Reason: needs help moving a patient in bay 5.",
         staff_ids["Karim Nabil"], None, 0, _hours_ago(now, 0.25)),
        ("Assignment",
         "'Medication round - beds 1-5' was assigned to Youssef Adel by supervisor.",
         staff_ids["Youssef Adel"], task_ids[4], 1, _hours_ago(now, 3.0)),
        ("Request Decision",
         "Your break request was approved by supervisor.",
         staff_ids["Omar Samir"], None, 1, _hours_ago(now, 0.4)),
    ]
    for alert in alerts:
        conn.execute(
            "INSERT INTO alert (alert_type, message, staff_id, task_id, is_read, created_at)"
            " VALUES (?,?,?,?,?,?)",
            alert,
        )

    audit = [
        (supervisor_id, "supervisor", "Shift created", "Evening shift", _hours_ago(now, 8)),
        (supervisor_id, "supervisor", "Assignment approved", "Task #5 -> Youssef Adel",
         _hours_ago(now, 3)),
        (supervisor_id, "supervisor", "Break request Approved", "Omar Samir", _hours_ago(now, 0.4)),
    ]
    for entry in audit:
        conn.execute(
            "INSERT INTO audit_log (actor_id, actor_name, action, detail, created_at)"
            " VALUES (?,?,?,?,?)",
            entry,
        )

    conn.commit()
    conn.close()
    print("CareShift-Lite demo data seeded: 8 staff, 3 shifts, 13 tasks, 5 accounts.")


if __name__ == "__main__":
    init_db()
    if is_seeded():
        print("Database already contains data - delete careshift.db to reseed.")
    else:
        seed_database()
