"""Database queries used by the services, views and handlers.

Every function opens its own SQLite connection, so the threaded server needs no
connection pooling and no ORM.
"""

from datetime import date, datetime

from db import get_conn
from security import parse_dt, to_str

ACTIVE_TASK_STATUSES = ("Assigned", "In Progress")
TASK_STATUSES = ("Pending", "Assigned", "In Progress", "Completed", "Cancelled")
TASK_PRIORITIES = ("Low", "Medium", "High", "Critical")
WORKLOAD_LEVELS = ("Low", "Medium", "High")
WORKLOAD_LEVEL_POINTS = {"Low": 1, "Medium": 3, "High": 5}
PRIORITY_ORDER = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
ROLES = ("admin", "supervisor", "staff")
BREAK_STATUSES = ("Pending", "Approved", "Rejected", "Active", "Completed")
ASSISTANCE_STATUSES = ("Pending", "Under Review", "Resolved", "Rejected")

ALERT_TYPES = (
    "High Fatigue Risk",
    "No Eligible Staff",
    "All Eligible Staff High Risk",
    "Delayed Break",
    "Assignment Conflict",
)


def _adapt(params):
    """Convert Python values to types sqlite3 can bind on every Python version.

    Python 3.12 deprecated the implicit date/datetime adapters and later versions
    remove them, so timestamps are always bound as text and booleans as integers.
    """
    adapted = []
    for value in params:
        if isinstance(value, datetime):
            adapted.append(to_str(value))
        elif isinstance(value, date):
            adapted.append(value.isoformat())
        elif isinstance(value, bool):
            adapted.append(1 if value else 0)
        else:
            adapted.append(value)
    return tuple(adapted)


def query(sql, params=()):
    conn = get_conn()
    try:
        return conn.execute(sql, _adapt(params)).fetchall()
    finally:
        conn.close()


def query_one(sql, params=()):
    conn = get_conn()
    try:
        return conn.execute(sql, _adapt(params)).fetchone()
    finally:
        conn.close()


def execute(sql, params=()):
    conn = get_conn()
    try:
        cursor = conn.execute(sql, _adapt(params))
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def scalar(sql, params=(), default=0):
    row = query_one(sql, params)
    if row is None:
        return default
    return row[0]


def sort_by_priority(tasks):
    return sorted(tasks, key=lambda t: (PRIORITY_ORDER.get(t["priority"], 9), -t["id"]))


# --- users -----------------------------------------------------------------
def user_by_username(username):
    return query_one("SELECT * FROM users WHERE username = ?", (username,))


def user_by_id(user_id):
    return query_one("SELECT * FROM users WHERE id = ?", (user_id,))


def all_users():
    return query(
        "SELECT u.*, st.full_name AS staff_name FROM users u"
        " LEFT JOIN staff st ON st.id = u.staff_id ORDER BY u.username"
    )


def user_staff(user):
    if user is None or user["staff_id"] is None:
        return None
    return get_staff(user["staff_id"])


def user_count_by_role():
    counts = {role: 0 for role in ROLES}
    for row in query("SELECT role, COUNT(*) AS c FROM users GROUP BY role"):
        counts[row["role"]] = row["c"]
    return counts


def account_counts():
    return {
        "total": scalar("SELECT COUNT(*) FROM users"),
        "active": scalar("SELECT COUNT(*) FROM users WHERE is_active = 1"),
        "inactive": scalar("SELECT COUNT(*) FROM users WHERE is_active = 0"),
        "staff": scalar("SELECT COUNT(*) FROM staff"),
        "skills": scalar("SELECT COUNT(*) FROM skill"),
    }


def set_user_active(user_id, is_active):
    execute("UPDATE users SET is_active = ? WHERE id = ?", (1 if is_active else 0, user_id))


def staff_account_active(staff_id):
    """False only when the staff member has a linked account and it is deactivated."""
    row = query_one("SELECT is_active FROM users WHERE staff_id = ?", (staff_id,))
    if row is None:
        return True
    return bool(row["is_active"])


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


def staff_with_accounts():
    return query(
        "SELECT st.*, u.username, u.is_active AS account_active FROM staff st"
        " LEFT JOIN users u ON u.staff_id = st.id ORDER BY st.full_name"
    )


# --- shifts ----------------------------------------------------------------
def current_shift(staff_id, now=None):
    now = now or datetime.now()
    stamp = to_str(now)
    return query_one(
        "SELECT sh.*, sa.id AS assignment_id FROM shift sh"
        " JOIN shift_assignment sa ON sa.shift_id = sh.id"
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
        "SELECT st.*, sa.id AS assignment_id FROM staff st"
        " JOIN shift_assignment sa ON sa.staff_id = st.id"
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


def current_assignment_of_task(task_id):
    return query_one(
        "SELECT * FROM task_assignment WHERE task_id = ? AND active = 1"
        " ORDER BY assigned_at DESC LIMIT 1",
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
    return scalar(
        "SELECT COALESCE(SUM(workload_points), 0) FROM task WHERE status IN (?, ?)",
        ACTIVE_TASK_STATUSES,
    )


def assignment_feed(limit=20):
    return query(
        "SELECT ta.*, t.title AS task_title, t.priority, st.full_name AS staff_name,"
        " u.username AS assigned_by_name FROM task_assignment ta"
        " JOIN task t ON t.id = ta.task_id JOIN staff st ON st.id = ta.staff_id"
        " LEFT JOIN users u ON u.id = ta.assigned_by_id"
        " ORDER BY ta.assigned_at DESC LIMIT ?",
        (limit,),
    )


# --- alerts ----------------------------------------------------------------
def alerts(limit=40, unread_only=False):
    sql = "SELECT a.*, st.full_name AS staff_name, t.title AS task_title FROM alert a" \
          " LEFT JOIN staff st ON st.id = a.staff_id LEFT JOIN task t ON t.id = a.task_id"
    if unread_only:
        sql += " WHERE a.is_read = 0"
    sql += " ORDER BY a.is_read ASC, a.created_at DESC LIMIT ?"
    return query(sql, (limit,))


def unread_alerts_total():
    return scalar("SELECT COUNT(*) FROM alert WHERE is_read = 0")


def get_alert(alert_id):
    return query_one("SELECT * FROM alert WHERE id = ?", (alert_id,))


def create_alert(alert_type, message, staff_id=None, task_id=None, created_at=None):
    return execute(
        "INSERT INTO alert (alert_type, message, staff_id, task_id, is_read, created_at)"
        " VALUES (?,?,?,?,0,?)",
        (alert_type, message, staff_id, task_id, created_at or to_str(datetime.now())),
    )


def recent_alert(alert_type, staff_id=None, task_id=None, since=None):
    sql = "SELECT * FROM alert WHERE alert_type = ? AND created_at >= ?"
    params = [alert_type, since]
    if staff_id is not None:
        sql += " AND staff_id = ?"
        params.append(staff_id)
    if task_id is not None:
        sql += " AND task_id = ?"
        params.append(task_id)
    return query_one(sql + " ORDER BY created_at DESC LIMIT 1", tuple(params))


# --- notifications ---------------------------------------------------------
def notifications_for_user(user_id, limit=50):
    return query(
        "SELECT * FROM notification WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
        (user_id, limit),
    )


def unread_notifications(user_id):
    return scalar(
        "SELECT COUNT(*) FROM notification WHERE user_id = ? AND is_read = 0", (user_id,)
    )


def create_notification(user_id, notification_type, message, link=None):
    if user_id is None:
        return None
    return execute(
        "INSERT INTO notification (user_id, notification_type, message, link, is_read, created_at)"
        " VALUES (?,?,?,?,0,?)",
        (user_id, notification_type, message, link, to_str(datetime.now())),
    )


def get_notification(notification_id):
    return query_one("SELECT * FROM notification WHERE id = ?", (notification_id,))


def mark_notification_read(notification_id):
    execute("UPDATE notification SET is_read = 1 WHERE id = ?", (notification_id,))


def user_id_for_staff(staff_id):
    row = query_one("SELECT id FROM users WHERE staff_id = ?", (staff_id,))
    return row["id"] if row else None


# --- break requests --------------------------------------------------------
def break_requests():
    return query(
        "SELECT r.*, st.full_name AS staff_name, st.job_title, u.username AS decided_by_name"
        " FROM break_request r JOIN staff st ON st.id = r.staff_id"
        " LEFT JOIN users u ON u.id = r.decided_by_id"
        " ORDER BY r.created_at DESC"
    )


def get_break_request(request_id):
    return query_one(
        "SELECT r.*, st.full_name AS staff_name FROM break_request r"
        " JOIN staff st ON st.id = r.staff_id WHERE r.id = ?",
        (request_id,),
    )


def break_requests_for_staff(staff_id, limit=20):
    return query(
        "SELECT * FROM break_request WHERE staff_id = ? ORDER BY created_at DESC LIMIT ?",
        (staff_id, limit),
    )


def pending_break_for_staff(staff_id):
    return query_one(
        "SELECT * FROM break_request WHERE staff_id = ? AND status = 'Pending'", (staff_id,)
    )


def active_break_for_staff(staff_id):
    return query_one(
        "SELECT * FROM break_request WHERE staff_id = ? AND status = 'Active'", (staff_id,)
    )


def break_status_counts():
    counts = {status: 0 for status in BREAK_STATUSES}
    for row in query("SELECT status, COUNT(*) AS c FROM break_request GROUP BY status"):
        counts[row["status"]] = row["c"]
    return counts


# --- assistance requests ---------------------------------------------------
def assistance_requests():
    return query(
        "SELECT r.*, st.full_name AS staff_name, t.title AS task_title,"
        " u.username AS decided_by_name FROM assistance_request r"
        " JOIN staff st ON st.id = r.staff_id"
        " LEFT JOIN task t ON t.id = r.task_id"
        " LEFT JOIN users u ON u.id = r.decided_by_id"
        " ORDER BY r.created_at DESC"
    )


def get_assistance_request(request_id):
    return query_one(
        "SELECT r.*, st.full_name AS staff_name FROM assistance_request r"
        " JOIN staff st ON st.id = r.staff_id WHERE r.id = ?",
        (request_id,),
    )


def assistance_for_staff(staff_id, limit=20):
    return query(
        "SELECT r.*, t.title AS task_title FROM assistance_request r"
        " LEFT JOIN task t ON t.id = r.task_id"
        " WHERE r.staff_id = ? ORDER BY r.created_at DESC LIMIT ?",
        (staff_id, limit),
    )


def pending_assistance_for_staff(staff_id):
    return query_one(
        "SELECT * FROM assistance_request WHERE staff_id = ? AND status IN ('Pending', 'Under Review')",
        (staff_id,),
    )


# --- audit -----------------------------------------------------------------
def audit_entries(limit=100):
    return query("SELECT * FROM audit_log ORDER BY created_at DESC LIMIT ?", (limit,))


def log_audit(actor, action, entity_type=None, entity_id=None, detail=""):
    execute(
        "INSERT INTO audit_log (actor_id, actor_name, action, entity_type, entity_id, detail,"
        " created_at) VALUES (?,?,?,?,?,?,?)",
        (
            actor["id"] if actor else None,
            (actor["username"] if actor else "system"),
            action,
            entity_type,
            entity_id,
            detail,
            to_str(datetime.now()),
        ),
    )


def parse_or_none(value):
    return parse_dt(value)


def users_by_role(role):
    return query("SELECT * FROM users WHERE role = ? AND is_active = 1 ORDER BY id", (role,))
