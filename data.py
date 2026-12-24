"""Database queries used by the services, views and handlers.

Every function opens its own SQLite connection, so the threaded server needs no
connection pooling and no ORM.
"""

from datetime import datetime

from db import get_conn
from security import parse_dt, to_str

ACTIVE_TASK_STATUSES = ("Assigned", "In Progress")
TASK_STATUSES = ("Pending", "Assigned", "In Progress", "Completed", "Cancelled")
TASK_PRIORITIES = ("Low", "Medium", "High", "Critical")
DEFAULT_WORKLOAD_POINTS = {"Low": 1, "Medium": 2, "High": 3, "Critical": 5}
PRIORITY_ORDER = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
ROLES = ("admin", "supervisor", "staff")


def query(sql, params=()):
    conn = get_conn()
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def query_one(sql, params=()):
    conn = get_conn()
    try:
        return conn.execute(sql, params).fetchone()
    finally:
        conn.close()


def execute(sql, params=()):
    conn = get_conn()
    try:
        cursor = conn.execute(sql, params)
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def sort_by_priority(tasks):
    return sorted(tasks, key=lambda t: (PRIORITY_ORDER.get(t["priority"], 9), -t["id"]))


# --- users -----------------------------------------------------------------
def user_by_username(username):
    return query_one("SELECT * FROM users WHERE username = ?", (username,))


def user_by_id(user_id):
    return query_one("SELECT * FROM users WHERE id = ?", (user_id,))


def all_users():
    return query("SELECT * FROM users ORDER BY username")


def user_staff(user):
    if user is None or user["staff_id"] is None:
        return None
    return get_staff(user["staff_id"])


# --- staff -----------------------------------------------------------------
def all_staff():
    return query("SELECT * FROM staff ORDER BY full_name")


def get_staff(staff_id):
    return query_one("SELECT * FROM staff WHERE id = ?", (staff_id,))


def staff_skills(staff_id):
    return query(
        "SELECT s.* FROM skill s JOIN staff_skills ss ON ss.skill_id = s.id"
        " WHERE ss.staff_id = ? ORDER BY s.name",
        (staff_id,),
    )


def staff_has_skill(staff_id, skill_id):
    return query_one(
        "SELECT 1 AS ok FROM staff_skills WHERE staff_id = ? AND skill_id = ?",
        (staff_id, skill_id),
    ) is not None


def all_skills():
    return query("SELECT * FROM skill ORDER BY name")


# --- shifts ----------------------------------------------------------------
def current_shift(staff_id, now=None):
    now = now or datetime.now()
    stamp = to_str(now)
    return query_one(
        "SELECT sh.* FROM shift sh JOIN shift_assignment sa ON sa.shift_id = sh.id"
        " WHERE sa.staff_id = ? AND sh.start <= ? AND sh.end >= ?"
        " ORDER BY sh.start DESC LIMIT 1",
        (staff_id, stamp, stamp),
    )


def shifts_for_day(day=None):
    day = day or datetime.now()
    start_of_day = to_str(day.replace(hour=0, minute=0, second=0, microsecond=0))
    end_of_day = to_str(day.replace(hour=23, minute=59, second=59))
    return query(
        "SELECT * FROM shift WHERE start <= ? AND end >= ? ORDER BY start",
        (end_of_day, start_of_day),
    )


def all_shifts():
    return query("SELECT * FROM shift ORDER BY start")


def shift_members(shift_id):
    return query(
        "SELECT st.* FROM staff st JOIN shift_assignment sa ON sa.staff_id = st.id"
        " WHERE sa.shift_id = ? ORDER BY st.full_name",
        (shift_id,),
    )


# --- tasks -----------------------------------------------------------------
def all_tasks(status=None):
    if status:
        return query("SELECT * FROM task WHERE status = ? ORDER BY id", (status,))
    return query("SELECT * FROM task ORDER BY id")


def get_task(task_id):
    return query_one("SELECT * FROM task WHERE id = ?", (task_id,))


def skill_of_task(task):
    return query_one("SELECT * FROM skill WHERE id = ?", (task["required_skill_id"],))


def task_counts():
    counts = {status: 0 for status in TASK_STATUSES}
    for row in query("SELECT status, COUNT(*) AS c FROM task GROUP BY status"):
        counts[row["status"]] = row["c"]
    return counts


def active_tasks_for_staff(staff_id):
    """Tasks in Assigned / In Progress that this staff member currently owns."""
    return query(
        "SELECT t.* FROM task t JOIN task_assignment ta ON ta.task_id = t.id"
        " WHERE ta.staff_id = ? AND ta.active = 1 AND t.status IN (?, ?) ORDER BY t.id",
        (staff_id, ACTIVE_TASK_STATUSES[0], ACTIVE_TASK_STATUSES[1]),
    )


def all_tasks_for_staff(staff_id):
    return query(
        "SELECT t.* FROM task t JOIN task_assignment ta ON ta.task_id = t.id"
        " WHERE ta.staff_id = ? AND ta.active = 1 ORDER BY t.id",
        (staff_id,),
    )


def active_workload_points(staff_id):
    return sum(task["workload_points"] or 0 for task in active_tasks_for_staff(staff_id))


def current_staff_of_task(task_id):
    return query_one(
        "SELECT st.* FROM staff st JOIN task_assignment ta ON ta.staff_id = st.id"
        " WHERE ta.task_id = ? AND ta.active = 1 ORDER BY ta.assigned_at DESC LIMIT 1",
        (task_id,),
    )


def task_history(task_id):
    return query(
        "SELECT ta.*, st.full_name AS staff_name, u.username AS assigned_by_name"
        " FROM task_assignment ta JOIN staff st ON st.id = ta.staff_id"
        " LEFT JOIN users u ON u.id = ta.assigned_by_id"
        " WHERE ta.task_id = ? ORDER BY ta.assigned_at DESC",
        (task_id,),
    )


def department_workload():
    return query_one(
        "SELECT COALESCE(SUM(workload_points), 0) AS points FROM task WHERE status IN (?, ?)",
        ACTIVE_TASK_STATUSES,
    )["points"]


# --- alerts ----------------------------------------------------------------
def alerts(limit=40, unread_only=False):
    sql = "SELECT * FROM alert"
    if unread_only:
        sql += " WHERE is_read = 0"
    sql += " ORDER BY is_read ASC, created_at DESC LIMIT ?"
    return query(sql, (limit,))


def alerts_for_staff(staff_id, limit=50):
    return query(
        "SELECT * FROM alert WHERE staff_id = ? ORDER BY created_at DESC LIMIT ?",
        (staff_id, limit),
    )


def unread_alerts_for_staff(staff_id):
    return query_one(
        "SELECT COUNT(*) AS c FROM alert WHERE staff_id = ? AND is_read = 0", (staff_id,)
    )["c"]


def unread_alerts_total():
    return query_one("SELECT COUNT(*) AS c FROM alert WHERE is_read = 0")["c"]


def get_alert(alert_id):
    return query_one("SELECT * FROM alert WHERE id = ?", (alert_id,))


def create_alert(alert_type, message, staff_id=None, task_id=None):
    return execute(
        "INSERT INTO alert (alert_type, message, staff_id, task_id, is_read, created_at)"
        " VALUES (?,?,?,?,0,?)",
        (alert_type, message, staff_id, task_id, to_str(datetime.now())),
    )


def recent_fatigue_alert(staff_id, cutoff):
    return query_one(
        "SELECT * FROM alert WHERE alert_type = 'Fatigue' AND staff_id = ? AND created_at >= ?"
        " ORDER BY created_at DESC LIMIT 1",
        (staff_id, cutoff),
    )


# --- requests --------------------------------------------------------------
def break_requests():
    return query(
        "SELECT r.*, st.full_name AS staff_name, u.username AS decided_by_name"
        " FROM break_request r JOIN staff st ON st.id = r.staff_id"
        " LEFT JOIN users u ON u.id = r.decided_by_id ORDER BY r.created_at DESC"
    )


def assistance_requests():
    return query(
        "SELECT r.*, st.full_name AS staff_name, u.username AS decided_by_name"
        " FROM assistance_request r JOIN staff st ON st.id = r.staff_id"
        " LEFT JOIN users u ON u.id = r.decided_by_id ORDER BY r.created_at DESC"
    )


def get_request(kind, request_id):
    table = "break_request" if kind == "break" else "assistance_request"
    return query_one(
        "SELECT r.*, st.full_name AS staff_name FROM {} r JOIN staff st ON st.id = r.staff_id"
        " WHERE r.id = ?".format(table),
        (request_id,),
    )


def pending_break_request_for(staff_id):
    return query_one(
        "SELECT * FROM break_request WHERE staff_id = ? AND status = 'Pending'", (staff_id,)
    )


def pending_assistance_request_for(staff_id):
    return query_one(
        "SELECT * FROM assistance_request WHERE staff_id = ? AND status = 'Pending'", (staff_id,)
    )


def requests_for_staff(staff_id, limit=5):
    breaks = query(
        "SELECT * FROM break_request WHERE staff_id = ? ORDER BY created_at DESC LIMIT ?",
        (staff_id, limit),
    )
    assistance = query(
        "SELECT * FROM assistance_request WHERE staff_id = ? ORDER BY created_at DESC LIMIT ?",
        (staff_id, limit),
    )
    return breaks, assistance


# --- audit -----------------------------------------------------------------
def audit_entries(limit=25):
    return query("SELECT * FROM audit_log ORDER BY created_at DESC LIMIT ?", (limit,))


def log_audit(actor, action, detail=""):
    execute(
        "INSERT INTO audit_log (actor_id, actor_name, action, detail, created_at)"
        " VALUES (?,?,?,?,?)",
        (
            actor["id"] if actor else None,
            (actor["username"] if actor else "system"),
            action,
            detail,
            to_str(datetime.now()),
        ),
    )


def parse_or_none(value):
    return parse_dt(value)
