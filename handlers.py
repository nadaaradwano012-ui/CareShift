"""Route handlers for CareShift-Lite.

Each handler returns a web.Response. Business rules live in services/ and data
access in data.py; this module only validates input and assembles pages.
"""

from datetime import datetime, timedelta

import data
import views_admin
import views_common
import views_staff
import views_supervisor
import web
from security import hash_password, parse_dt, to_str, verify_password
from services import fatigue, recommendation


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def current_user(req):
    if req.user is not None:
        return req.user
    session = req.session()
    if not session or not session.get("user_id"):
        return None
    row = data.user_by_id(session["user_id"])
    if row is None:
        return None
    user = dict(row)
    staff = data.user_staff(row)
    user["display_name"] = staff["full_name"] if staff else user["username"]
    req.user = user
    return user


def require(req, role):
    user = current_user(req)
    if user is None:
        return web.redirect("/login")
    if user["role"] != role:
        req.flash("danger", "You do not have permission to open that page.")
        return web.redirect("/")
    return None


def unread_for(user):
    if user is None:
        return 0
    if user["role"] == "staff" and user["staff_id"]:
        return data.unread_alerts_for_staff(user["staff_id"])
    return data.unread_alerts_total()


def render(req, user, title, body, active=""):
    return web.Response(
        views_common.page(user, title, body, active, unread_for(user), req.take_flash())
    )


def forbidden(req, message):
    user = current_user(req)
    return web.Response(views_common.error_page(user, 403, message, unread_for(user)), status=403)


def task_view(task):
    view = dict(task)
    skill = data.skill_of_task(task)
    view["skill_name"] = skill["name"] if skill else ""
    assignee = data.current_staff_of_task(task["id"])
    view["assignee"] = assignee["full_name"] if assignee else None
    return view


def check_fatigue_alert(staff):
    """Raise a High-fatigue alert when the index crosses the threshold (FR-15)."""
    picture = fatigue.compute_fatigue(staff)
    if not picture["is_high"]:
        return None
    cutoff = to_str(datetime.now() - timedelta(minutes=60))
    if data.recent_fatigue_alert(staff["id"], cutoff):
        return None
    return data.create_alert(
        "Fatigue",
        "High fatigue risk for {}: {:.0f}/100 ({}). Worked {:.1f}h since shift start, "
        "{:.1f}h since last break, {} active workload points.".format(
            staff["full_name"], picture["index"], picture["level"], picture["working_hours"],
            picture["hours_since_break"], picture["workload_points"]),
        staff_id=staff["id"],
    )


def _int(value, default=None):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------------------
# authentication (FR-01, FR-02)
# ---------------------------------------------------------------------------
def home(req):
    user = current_user(req)
    if user is None:
        return web.redirect("/login")
    if user["role"] == "supervisor":
        return web.redirect("/supervisor/dashboard")
    if user["role"] == "staff":
        return web.redirect("/me/dashboard")
    if user["role"] == "admin":
        return web.redirect("/admin/dashboard")
    return web.redirect("/login")


def login_get(req):
    if current_user(req) is not None:
        return web.redirect("/")
    return web.Response(views_common.login_page(req.take_flash(), ""))


def login_post(req):
    username = (req.form.get("username") or "").strip()
    password = req.form.get("password") or ""
    row = data.user_by_username(username)
    if row is None or not verify_password(password, row["password_hash"]):
        return web.Response(
            views_common.login_page([("danger", "Incorrect username or password.")], username),
            status=401,
        )
    token = web.new_session(row["id"])
    data.log_audit(dict(row), "Login", "{} signed in as {}".format(username, row["role"]))
    response = web.redirect("/")
    response.headers["Set-Cookie"] = "{}={}; Path=/; HttpOnly; SameSite=Lax".format(
        web.COOKIE_NAME, token
    )
    return response


def logout(req):
    user = current_user(req)
    if user:
        data.log_audit(user, "Logout", "{} signed out".format(user["username"]))
    web.drop_session(req.token)
    response = web.redirect("/login")
    response.headers["Set-Cookie"] = "{}=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax".format(
        web.COOKIE_NAME
    )
    return response


# ---------------------------------------------------------------------------
# supervisor: dashboard (FR-20)
# ---------------------------------------------------------------------------
def supervisor_dashboard(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    user = current_user(req)
    now = datetime.now()

    staff_members = data.all_staff()
    rows = fatigue.fatigue_for_all(staff_members, now)
    rows.sort(key=lambda row: row[1]["index"], reverse=True)

    on_duty = [staff for staff in staff_members if staff["on_duty"]]
    available = [staff for staff in on_duty if staff["available"] and not staff["on_break"]]
    on_break = [staff for staff in staff_members if staff["on_break"]]
    active = data.query(
        "SELECT * FROM task WHERE status IN ('Assigned', 'In Progress')"
    )
    pending = data.sort_by_priority(data.all_tasks("Pending"))

    stats = {
        "staff_total": len(staff_members),
        "on_duty": len(on_duty),
        "available": len(available),
        "on_break": len(on_break),
        "department_workload": data.department_workload(),
        "active_tasks": len(active),
        "pending_tasks": len(pending),
        "high_fatigue": len([row for row in rows if row[1]["level"] == "High"]),
    }

    body = views_supervisor.dashboard_body(
        stats,
        rows,
        [task_view(task) for task in pending[:6]],
        data.alerts(limit=10, unread_only=True),
        [row for row in data.break_requests() if row["status"] == "Pending"],
        [row for row in data.assistance_requests() if row["status"] == "Pending"],
        fatigue.PROTOTYPE_NOTE,
    )
    return render(req, user, "Supervisor dashboard", body, "dashboard")


# ---------------------------------------------------------------------------
# supervisor: staff (FR-04, FR-05)
# ---------------------------------------------------------------------------
def staff_list(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    now = datetime.now()
    rows = []
    for staff in data.all_staff():
        rows.append(
            (
                staff,
                fatigue.compute_fatigue(staff, now),
                data.current_shift(staff["id"], now),
                data.staff_skills(staff["id"]),
            )
        )
    body = views_supervisor.staff_list_body(rows, fatigue.PROTOTYPE_NOTE)
    return render(req, current_user(req), "Staff management", body, "staff")


def _staff_form_payload(req):
    return {
        "full_name": (req.form.get("full_name") or "").strip(),
        "job_title": (req.form.get("job_title") or "Nurse").strip(),
        "phone": (req.form.get("phone") or "").strip(),
        "on_duty": "on_duty" in req.form,
        "available": "available" in req.form,
        "skill_ids": [_int(v) for v in req.form_list.get("skill_ids", []) if _int(v)],
    }


def staff_new_get(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    body = views_supervisor.staff_form_body(data.all_skills(), None, None)
    return render(req, current_user(req), "Add staff", body, "staff")


def staff_new_post(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    user = current_user(req)
    values = _staff_form_payload(req)
    if not values["full_name"]:
        req.flash("danger", "Full name is required.")
        body = views_supervisor.staff_form_body(data.all_skills(), None, req.form)
        return render(req, user, "Add staff", body, "staff")

    now = datetime.now()
    staff_id = data.execute(
        "INSERT INTO staff (full_name, job_title, phone, on_duty, available, on_break,"
        " last_break_at, shift_started_at, created_at) VALUES (?,?,?,?,?,0,NULL,?,?)",
        (values["full_name"], values["job_title"] or "Nurse", values["phone"],
         1 if values["on_duty"] else 0, 1 if values["available"] else 0,
         to_str(now) if values["on_duty"] else None, to_str(now)),
    )
    for skill_id in values["skill_ids"]:
        data.execute(
            "INSERT OR IGNORE INTO staff_skills (staff_id, skill_id) VALUES (?,?)",
            (staff_id, skill_id),
        )
    data.log_audit(user, "Staff created",
                   "{} ({})".format(values["full_name"], values["job_title"]))
    req.flash("success", "{} was added to the staff list.".format(values["full_name"]))
    return web.redirect("/supervisor/staff")


def staff_edit_get(req, staff_id):
    guard = require(req, "supervisor")
    if guard:
        return guard
    staff = data.get_staff(int(staff_id))
    if staff is None:
        return web.Response(views_common.error_page(current_user(req), 404,
                                                    "That staff member does not exist."),
                            status=404)
    record = dict(staff)
    record["skills"] = data.staff_skills(staff["id"])
    body = views_supervisor.staff_form_body(data.all_skills(), record, None)
    return render(req, current_user(req), "Edit staff", body, "staff")


def staff_edit_post(req, staff_id):
    guard = require(req, "supervisor")
    if guard:
        return guard
    user = current_user(req)
    staff = data.get_staff(int(staff_id))
    if staff is None:
        return web.Response(views_common.error_page(user, 404, "That staff member does not exist."),
                            status=404)
    values = _staff_form_payload(req)
    if not values["full_name"]:
        req.flash("danger", "Full name is required.")
        record = dict(staff)
        record["skills"] = data.staff_skills(staff["id"])
        body = views_supervisor.staff_form_body(data.all_skills(), record, req.form)
        return render(req, user, "Edit staff", body, "staff")

    was_on_duty = bool(staff["on_duty"])
    on_duty = values["on_duty"]
    shift_started = staff["shift_started_at"]
    if on_duty and not was_on_duty:
        shift_started = to_str(datetime.now())
    if not on_duty:
        shift_started = None

    data.execute(
        "UPDATE staff SET full_name = ?, job_title = ?, phone = ?, on_duty = ?, available = ?,"
        " on_break = ?, shift_started_at = ? WHERE id = ?",
        (values["full_name"], values["job_title"] or "Nurse", values["phone"],
         1 if on_duty else 0, 1 if values["available"] else 0,
         0 if not on_duty else staff["on_break"], shift_started, staff["id"]),
    )
    data.execute("DELETE FROM staff_skills WHERE staff_id = ?", (staff["id"],))
    for skill_id in values["skill_ids"]:
        data.execute(
            "INSERT OR IGNORE INTO staff_skills (staff_id, skill_id) VALUES (?,?)",
            (staff["id"], skill_id),
        )
    data.log_audit(user, "Staff updated", "{} (#{})".format(values["full_name"], staff["id"]))
    req.flash("success", "{} was updated.".format(values["full_name"]))
    return web.redirect("/supervisor/staff/{}".format(staff["id"]))


def staff_detail(req, staff_id):
    guard = require(req, "supervisor")
    if guard:
        return guard
    staff = data.get_staff(int(staff_id))
    if staff is None:
        return web.Response(views_common.error_page(current_user(req), 404,
                                                    "That staff member does not exist."),
                            status=404)
    now = datetime.now()
    picture = fatigue.compute_fatigue(staff, now)
    tasks = data.sort_by_priority(data.active_tasks_for_staff(staff["id"]))
    body = views_supervisor.staff_detail_body(
        staff, picture, tasks, data.current_shift(staff["id"], now),
        data.staff_skills(staff["id"])
    )
    return render(req, current_user(req), staff["full_name"], body, "staff")


def staff_toggle(req, staff_id):
    guard = require(req, "supervisor")
    if guard:
        return guard
    user = current_user(req)
    staff = data.get_staff(int(staff_id))
    if staff is None:
        return web.redirect("/supervisor/staff")
    field = req.form.get("field")
    if field not in ("on_duty", "available", "on_break"):
        req.flash("danger", "Unknown staff field.")
        return web.redirect("/supervisor/staff")

    if field == "on_break":
        new_value = 0 if staff["on_break"] else 1
        if new_value:
            data.execute("UPDATE staff SET on_break = 1 WHERE id = ?", (staff["id"],))
        else:
            data.execute("UPDATE staff SET on_break = 0, last_break_at = ? WHERE id = ?",
                         (to_str(datetime.now()), staff["id"]))
    elif field == "on_duty":
        new_value = 0 if staff["on_duty"] else 1
        if new_value:
            data.execute("UPDATE staff SET on_duty = 1, shift_started_at = ? WHERE id = ?",
                         (to_str(datetime.now()), staff["id"]))
        else:
            data.execute(
                "UPDATE staff SET on_duty = 0, on_break = 0, shift_started_at = NULL"
                " WHERE id = ?", (staff["id"],))
    else:
        new_value = 0 if staff["available"] else 1
        data.execute("UPDATE staff SET available = ? WHERE id = ?", (new_value, staff["id"]))

    data.log_audit(user, "Staff status changed",
                   "{}: {} -> {}".format(staff["full_name"], field, new_value))
    req.flash("success", "{}: {} is now {}.".format(
        staff["full_name"], field.replace("_", " "), "yes" if new_value else "no"))
    return web.redirect("/supervisor/staff")


def staff_end_break(req, staff_id):
    guard = require(req, "supervisor")
    if guard:
        return guard
    staff = data.get_staff(int(staff_id))
    if staff is None:
        return web.redirect("/supervisor/staff")
    data.execute("UPDATE staff SET on_break = 0, last_break_at = ? WHERE id = ?",
                 (to_str(datetime.now()), staff["id"]))
    data.log_audit(current_user(req), "Break ended",
                   "{} returned from break".format(staff["full_name"]))
    req.flash("success", "{} is back from break. Break timer reset.".format(staff["full_name"]))
    return web.redirect("/supervisor/staff")


# ---------------------------------------------------------------------------
# supervisor: shifts (FR-06, FR-07)
# ---------------------------------------------------------------------------
def shifts_get(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    now = datetime.now()
    shifts = []
    for shift in data.shifts_for_day(now):
        record = dict(shift)
        record["members"] = data.shift_members(shift["id"])
        shifts.append(record)

    staff_members = []
    for staff in data.all_staff():
        record = dict(staff)
        shift = data.current_shift(staff["id"], now)
        record["shift_name"] = shift["name"] if shift else None
        staff_members.append(record)

    body = views_supervisor.shifts_body(shifts, staff_members, now, now.strftime("%Y-%m-%d"))
    return render(req, current_user(req), "Shifts", body, "shifts")


def shifts_post(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    user = current_user(req)
    name = (req.form.get("name") or "").strip()
    start = parse_dt(req.form.get("start") or "")
    end = parse_dt(req.form.get("end") or "")
    if start is None or end is None:
        req.flash("danger", "Please give a valid start and end date/time.")
        return web.redirect("/supervisor/shifts")
    if end <= start:
        req.flash("danger", "The shift end must be after its start.")
        return web.redirect("/supervisor/shifts")
    data.execute(
        "INSERT INTO shift (name, start, end, created_at) VALUES (?,?,?,?)",
        (name or "Shift", to_str(start), to_str(end), to_str(datetime.now())),
    )
    data.log_audit(user, "Shift created", "{} {} - {}".format(
        name or "Shift", start.strftime("%Y-%m-%d %H:%M"), end.strftime("%H:%M")))
    req.flash("success", "Shift '{}' created.".format(name or "Shift"))
    return web.redirect("/supervisor/shifts")


def shift_assign(req, shift_id):
    guard = require(req, "supervisor")
    if guard:
        return guard
    shift = data.query_one("SELECT * FROM shift WHERE id = ?", (int(shift_id),))
    staff_id = _int(req.form.get("staff_id"))
    staff = data.get_staff(staff_id) if staff_id else None
    if shift is None or staff is None:
        req.flash("danger", "Choose a staff member to assign.")
        return web.redirect("/supervisor/shifts")
    existing = data.query_one(
        "SELECT 1 AS ok FROM shift_assignment WHERE shift_id = ? AND staff_id = ?",
        (shift["id"], staff["id"]))
    if existing:
        req.flash("warning", "{} is already on {}.".format(staff["full_name"], shift["name"]))
        return web.redirect("/supervisor/shifts")

    data.execute(
        "INSERT INTO shift_assignment (shift_id, staff_id, created_at) VALUES (?,?,?)",
        (shift["id"], staff["id"], to_str(datetime.now())),
    )
    now = datetime.now()
    if shift["start"] <= to_str(now) <= shift["end"]:
        data.execute(
            "UPDATE staff SET on_duty = 1, shift_started_at = COALESCE(shift_started_at, ?)"
            " WHERE id = ?", (shift["start"], staff["id"]))
    data.log_audit(current_user(req), "Shift assignment",
                   "{} assigned to {}".format(staff["full_name"], shift["name"]))
    req.flash("success", "{} added to {}.".format(staff["full_name"], shift["name"]))
    return web.redirect("/supervisor/shifts")


def shift_remove(req, shift_id, staff_id):
    guard = require(req, "supervisor")
    if guard:
        return guard
    staff = data.get_staff(int(staff_id))
    data.execute("DELETE FROM shift_assignment WHERE shift_id = ? AND staff_id = ?",
                 (int(shift_id), int(staff_id)))
    if staff:
        data.log_audit(current_user(req), "Shift unassignment",
                       "{} removed from shift".format(staff["full_name"]))
        req.flash("success", "{} removed from the shift.".format(staff["full_name"]))
    return web.redirect("/supervisor/shifts")


# ---------------------------------------------------------------------------
# supervisor: tasks (FR-08, FR-09)
# ---------------------------------------------------------------------------
def tasks_get(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    status_filter = req.query_value("status")
    if status_filter not in data.TASK_STATUSES:
        status_filter = ""
    tasks = data.sort_by_priority(data.all_tasks(status_filter or None))
    counts = data.task_counts()
    body = views_supervisor.tasks_body(
        [task_view(task) for task in tasks], counts, status_filter, sum(counts.values())
    )
    return render(req, current_user(req), "Tasks", body, "tasks")


def task_new_get(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    body = views_supervisor.task_form_body(
        data.all_skills(), data.TASK_PRIORITIES, data.DEFAULT_WORKLOAD_POINTS, None
    )
    return render(req, current_user(req), "New task", body, "tasks")


def task_new_post(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    user = current_user(req)
    title = (req.form.get("title") or "").strip()
    description = (req.form.get("description") or "").strip()
    priority = req.form.get("priority")
    skill_id = _int(req.form.get("required_skill_id"))
    points = _int(req.form.get("workload_points"))

    errors = []
    if not title:
        errors.append("Title is required.")
    if priority not in data.TASK_PRIORITIES:
        errors.append("Choose a valid priority (BR-04).")
    if not skill_id:
        errors.append("A required skill must be selected (BR-04).")
    if errors:
        for message in errors:
            req.flash("danger", message)
        body = views_supervisor.task_form_body(
            data.all_skills(), data.TASK_PRIORITIES, data.DEFAULT_WORKLOAD_POINTS, req.form
        )
        return render(req, user, "New task", body, "tasks")

    if not points or points < 1:
        points = data.DEFAULT_WORKLOAD_POINTS[priority]
    now = to_str(datetime.now())
    task_id = data.execute(
        "INSERT INTO task (title, description, priority, required_skill_id, workload_points,"
        " status, created_at, updated_at) VALUES (?,?,?,?,?,'Pending',?,?)",
        (title, description, priority, skill_id, points, now, now),
    )
    data.log_audit(user, "Task created", "#{} {} ({})".format(task_id, title, priority))
    data.create_alert(
        "Unassigned Task",
        "New task '{}' ({}, {} points) is waiting for a supervisor decision.".format(
            title, priority, points),
        task_id=task_id,
    )
    req.flash("success", "Task '{}' created and left Pending for recommendation.".format(title))
    return web.redirect("/supervisor/tasks/{}/recommend".format(task_id))


def task_detail(req, task_id):
    guard = require(req, "supervisor")
    if guard:
        return guard
    task = data.get_task(int(task_id))
    if task is None:
        return web.Response(views_common.error_page(current_user(req), 404,
                                                    "That task does not exist."), status=404)
    view = task_view(task)
    body = views_supervisor.task_detail_body(
        view, data.task_history(task["id"]), data.current_staff_of_task(task["id"]),
        data.TASK_STATUSES,
    )
    return render(req, current_user(req), "Task {}".format(task["id"]), body, "tasks")


def task_recommend(req, task_id):
    guard = require(req, "supervisor")
    if guard:
        return guard
    task = data.get_task(int(task_id))
    if task is None:
        return web.Response(views_common.error_page(current_user(req), 404,
                                                    "That task does not exist."), status=404)
    result = recommendation.evaluate(task)
    body = views_supervisor.recommend_body(
        task, result, data.skill_of_task(task), fatigue.PROTOTYPE_NOTE
    )
    return render(req, current_user(req), "Recommendation for task {}".format(task["id"]),
                  body, "tasks")


def _apply_assignment(task, staff, actor):
    data.execute("UPDATE task_assignment SET active = 0 WHERE task_id = ? AND active = 1",
                 (task["id"],))
    data.execute(
        "INSERT INTO task_assignment (task_id, staff_id, assigned_by_id, assigned_at, active)"
        " VALUES (?,?,?,?,1)",
        (task["id"], staff["id"], actor["id"], to_str(datetime.now())),
    )
    data.execute("UPDATE task SET status = 'Assigned', updated_at = ? WHERE id = ?",
                 (to_str(datetime.now()), task["id"]))
    data.create_alert(
        "Assignment",
        "'{}' was assigned to {} by {}.".format(task["title"], staff["full_name"],
                                                actor["display_name"]),
        staff_id=staff["id"], task_id=task["id"],
    )
    data.log_audit(actor, "Assignment approved",
                   "Task #{} -> {}".format(task["id"], staff["full_name"]))
    check_fatigue_alert(staff)


def task_assign(req, task_id):
    guard = require(req, "supervisor")
    if guard:
        return guard
    actor = current_user(req)
    task = data.get_task(int(task_id))
    if task is None:
        return web.Response(views_common.error_page(actor, 404, "That task does not exist."),
                            status=404)
    if task["status"] not in ("Pending", "Assigned"):
        req.flash("danger", "This task is no longer open for assignment.")
        return web.redirect("/supervisor/tasks/{}".format(task["id"]))
    if not task["required_skill_id"] or task["priority"] not in data.TASK_PRIORITIES:
        req.flash("danger", "A task needs a priority and a required skill before assignment (BR-04).")
        return web.redirect("/supervisor/tasks/{}/recommend".format(task["id"]))

    staff_id = _int(req.form.get("staff_id"))
    staff = data.get_staff(staff_id) if staff_id else None
    if staff is None:
        req.flash("danger", "Choose a staff member first.")
        return web.redirect("/supervisor/tasks/{}/recommend".format(task["id"]))

    # BR-05 / BR-06 are re-checked on the server, never trusted from the form.
    result = recommendation.evaluate(task)
    eligible = {candidate["staff"]["id"] for candidate in result["candidates"]}
    if staff["id"] not in eligible:
        req.flash(
            "danger",
            "{} is not eligible for this task right now (on duty, available, not on break, "
            "holds the skill, below the task cap).".format(staff["full_name"]),
        )
        return web.redirect("/supervisor/tasks/{}/recommend".format(task["id"]))

    _apply_assignment(task, staff, actor)
    req.flash("success", "Task assigned to {}. Their workload and fatigue score were "
                         "recalculated.".format(staff["full_name"]))
    return web.redirect("/supervisor/tasks/{}".format(task["id"]))


def task_reject(req, task_id):
    guard = require(req, "supervisor")
    if guard:
        return guard
    actor = current_user(req)
    task = data.get_task(int(task_id))
    if task is None:
        return web.redirect("/supervisor/tasks")
    reason = (req.form.get("reason") or "").strip()
    data.log_audit(actor, "Recommendation rejected",
                   "Task #{} {}. Reason: {}".format(task["id"], task["title"],
                                                    reason or "not given"))
    data.create_alert(
        "Unassigned Task",
        "Recommendation for '{}' was rejected. The task stays Pending ({}).".format(
            task["title"], reason or "no reason given"),
        task_id=task["id"],
    )
    req.flash("info", "Recommendation rejected. The task remains Pending (BR-08).")
    return web.redirect("/supervisor/tasks/{}".format(task["id"]))


def task_status(req, task_id):
    guard = require(req, "supervisor")
    if guard:
        return guard
    actor = current_user(req)
    task = data.get_task(int(task_id))
    if task is None:
        return web.redirect("/supervisor/tasks")
    status = req.form.get("status")
    if status not in data.TASK_STATUSES:
        req.flash("danger", "Unknown status.")
        return web.redirect("/supervisor/tasks/{}".format(task["id"]))

    old_status = task["status"]
    data.execute("UPDATE task SET status = ?, updated_at = ? WHERE id = ?",
                 (status, to_str(datetime.now()), task["id"]))
    data.log_audit(actor, "Task status changed",
                   "Task #{}: {} -> {}".format(task["id"], old_status, status))
    staff = data.current_staff_of_task(task["id"])
    if staff:
        # FR-18: the nurse is notified when their task is updated.
        data.create_alert(
            "Task Update",
            "'{}' was updated from {} to {} by {}.".format(
                task["title"], old_status, status, actor["display_name"]),
            staff_id=staff["id"], task_id=task["id"],
        )
        check_fatigue_alert(staff)
    req.flash("success", "Task status changed from {} to {}.".format(old_status, status))
    return web.redirect("/supervisor/tasks/{}".format(task["id"]))


# ---------------------------------------------------------------------------
# supervisor: alerts and requests (FR-15, FR-17)
# ---------------------------------------------------------------------------
def requests_page(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    breaks = data.break_requests()
    assistance = data.assistance_requests()
    body = views_supervisor.requests_body(
        data.alerts(limit=40), breaks, assistance,
        [row for row in breaks if row["status"] == "Pending"],
        [row for row in assistance if row["status"] == "Pending"],
    )
    return render(req, current_user(req), "Alerts and requests", body, "requests")


def alert_read(req, alert_id):
    guard = require(req, "supervisor")
    if guard:
        return guard
    data.execute("UPDATE alert SET is_read = 1 WHERE id = ?", (int(alert_id),))
    return web.redirect("/supervisor/requests")


def alerts_read_all(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    data.execute("UPDATE alert SET is_read = 1 WHERE is_read = 0")
    req.flash("success", "All alerts marked as read.")
    return web.redirect("/supervisor/requests")


def _decide(req, kind, request_id, decision):
    actor = current_user(req)
    row = data.get_request(kind, int(request_id))
    if row is None:
        return web.redirect("/supervisor/requests")
    if row["status"] != "Pending":
        req.flash("warning", "That request was already decided.")
        return web.redirect("/supervisor/requests")

    status = "Approved" if decision == "approve" else "Rejected"
    table = "break_request" if kind == "break" else "assistance_request"
    data.execute(
        "UPDATE {} SET status = ?, decided_by_id = ?, decided_at = ? WHERE id = ?".format(table),
        (status, actor["id"], to_str(datetime.now()), row["id"]),
    )
    if kind == "break" and status == "Approved":
        # BR-11: approving a break never cancels or interrupts existing tasks.
        data.execute("UPDATE staff SET on_break = 1 WHERE id = ?", (row["staff_id"],))
    data.create_alert(
        "Request Decision",
        "Your {} request was {} by {}.".format(kind, status.lower(), actor["display_name"]),
        staff_id=row["staff_id"],
    )
    data.log_audit(actor, "{} request {}".format(kind.title(), status),
                   "{} (#{})".format(row["staff_name"], row["id"]))
    req.flash("success", "{} request for {} {}.".format(
        kind.title(), row["staff_name"], status.lower()))
    return web.redirect("/supervisor/requests")


def decide_break(req, request_id, decision):
    guard = require(req, "supervisor")
    if guard:
        return guard
    return _decide(req, "break", request_id, decision)


def decide_assistance(req, request_id, decision):
    guard = require(req, "supervisor")
    if guard:
        return guard
    return _decide(req, "assistance", request_id, decision)


# ---------------------------------------------------------------------------
# staff screens (FR-16, FR-18, FR-19)
# ---------------------------------------------------------------------------
def _my_staff(req):
    user = current_user(req)
    if user is None or not user["staff_id"]:
        return None
    return data.get_staff(user["staff_id"])


def staff_dashboard(req):
    guard = require(req, "staff")
    if guard:
        return guard
    staff = _my_staff(req)
    if staff is None:
        return forbidden(req, "Your account is not linked to a staff record.")
    now = datetime.now()
    tasks = data.all_tasks_for_staff(staff["id"])
    active = [task for task in tasks if task["status"] in ("Assigned", "In Progress")]
    finished = [task for task in tasks if task["status"] in ("Completed", "Cancelled")]
    breaks, assistance = data.requests_for_staff(staff["id"])
    body = views_staff.dashboard_body(
        staff,
        fatigue.compute_fatigue(staff, now),
        data.current_shift(staff["id"], now),
        data.sort_by_priority(active),
        data.sort_by_priority(finished)[:5],
        data.alerts_for_staff(staff["id"], limit=8),
        breaks,
        assistance,
        now,
        fatigue.PROTOTYPE_NOTE,
    )
    return render(req, current_user(req), "My dashboard", body, "dashboard")


def _my_task(req, task_id):
    """BR-10: a staff member can only touch tasks assigned to them."""
    staff = _my_staff(req)
    if staff is None:
        return None, None, forbidden(req, "Your account is not linked to a staff record.")
    task = data.get_task(int(task_id))
    if task is None:
        return None, None, web.Response(
            views_common.error_page(current_user(req), 404, "That task does not exist."), status=404)
    owner = data.current_staff_of_task(task["id"])
    if owner is None or owner["id"] != staff["id"]:
        return None, None, forbidden(req, "You can only open tasks assigned to you (BR-10).")
    return staff, task, None


def staff_task_detail(req, task_id):
    guard = require(req, "staff")
    if guard:
        return guard
    staff, task, error = _my_task(req, task_id)
    if error:
        return error
    view = dict(task)
    assignment = data.query_one(
        "SELECT * FROM task_assignment WHERE task_id = ? AND staff_id = ? AND active = 1"
        " ORDER BY assigned_at DESC LIMIT 1", (task["id"], staff["id"]))
    view["assigned_at"] = assignment["assigned_at"] if assignment else None
    body = views_staff.task_detail_body(view, data.skill_of_task(task), ("In Progress", "Completed"))
    return render(req, current_user(req), task["title"], body, "dashboard")


def staff_task_status(req, task_id):
    guard = require(req, "staff")
    if guard:
        return guard
    staff, task, error = _my_task(req, task_id)
    if error:
        return error
    status = req.form.get("status")
    if status not in ("In Progress", "Completed"):
        req.flash("danger", "You can only set a task to In Progress or Completed.")
        return web.redirect("/me/tasks/{}".format(task["id"]))
    old_status = task["status"]
    data.execute("UPDATE task SET status = ?, updated_at = ? WHERE id = ?",
                 (status, to_str(datetime.now()), task["id"]))
    data.log_audit(current_user(req), "Task status changed",
                   "Task #{}: {} -> {}".format(task["id"], old_status, status))
    check_fatigue_alert(staff)
    req.flash("success", "'{}' moved from {} to {}. Your workload and fatigue score were "
                         "recalculated.".format(task["title"], old_status, status))
    return web.redirect("/me/tasks/{}".format(task["id"]))


def staff_break_request(req):
    guard = require(req, "staff")
    if guard:
        return guard
    staff = _my_staff(req)
    if staff is None:
        return forbidden(req, "Your account is not linked to a staff record.")
    if data.pending_break_request_for(staff["id"]):
        req.flash("warning", "You already have a break request waiting for a supervisor.")
        return web.redirect("/me/dashboard")
    reason = (req.form.get("reason") or "").strip()
    data.execute(
        "INSERT INTO break_request (staff_id, request_type, reason, status, created_at)"
        " VALUES (?, 'Break', ?, 'Pending', ?)",
        (staff["id"], reason, to_str(datetime.now())),
    )
    data.create_alert(
        "Break Request",
        "{} requested a break. Reason: {}".format(staff["full_name"], reason or "not given"),
        staff_id=staff["id"],
    )
    data.log_audit(current_user(req), "Break request submitted", staff["full_name"])
    req.flash("success", "Break request sent to the supervisor. Your current tasks are "
                         "unchanged (BR-11).")
    return web.redirect("/me/dashboard")


def staff_assistance_request(req):
    guard = require(req, "staff")
    if guard:
        return guard
    staff = _my_staff(req)
    if staff is None:
        return forbidden(req, "Your account is not linked to a staff record.")
    if data.pending_assistance_request_for(staff["id"]):
        req.flash("warning", "You already have an assistance request waiting for a supervisor.")
        return web.redirect("/me/dashboard")
    reason = (req.form.get("reason") or "").strip()
    data.execute(
        "INSERT INTO assistance_request (staff_id, request_type, reason, status, created_at)"
        " VALUES (?, 'Assistance', ?, 'Pending', ?)",
        (staff["id"], reason, to_str(datetime.now())),
    )
    data.create_alert(
        "Assistance Request",
        "{} requested assistance. Reason: {}".format(staff["full_name"], reason or "not given"),
        staff_id=staff["id"],
    )
    data.log_audit(current_user(req), "Assistance request submitted", staff["full_name"])
    req.flash("success", "Assistance request sent to the supervisor.")
    return web.redirect("/me/dashboard")


def staff_notifications(req):
    guard = require(req, "staff")
    if guard:
        return guard
    staff = _my_staff(req)
    if staff is None:
        return forbidden(req, "Your account is not linked to a staff record.")
    body = views_staff.notifications_body(staff, data.alerts_for_staff(staff["id"]))
    return render(req, current_user(req), "My notifications", body, "notifications")


def staff_notification_read(req, alert_id):
    guard = require(req, "staff")
    if guard:
        return guard
    staff = _my_staff(req)
    alert = data.get_alert(int(alert_id))
    if staff is None or alert is None or alert["staff_id"] != staff["id"]:
        return forbidden(req, "That notification is not yours.")
    data.execute("UPDATE alert SET is_read = 1 WHERE id = ?", (alert["id"],))
    return web.redirect("/me/notifications")


# ---------------------------------------------------------------------------
# admin (FR-03)
# ---------------------------------------------------------------------------
def admin_dashboard(req):
    guard = require(req, "admin")
    if guard:
        return guard
    users = []
    for row in data.all_users():
        record = dict(row)
        staff = data.user_staff(row)
        record["staff_name"] = staff["full_name"] if staff else None
        users.append(record)
    body = views_admin.dashboard_body(
        users, data.all_staff(), data.all_skills(), data.audit_entries(25), data.ROLES
    )
    return render(req, current_user(req), "Administration", body, "admin")


def admin_user_new(req):
    guard = require(req, "admin")
    if guard:
        return guard
    username = (req.form.get("username") or "").strip()
    password = req.form.get("password") or ""
    role = req.form.get("role")
    staff_id = _int(req.form.get("staff_id"))
    if not username or not password:
        req.flash("danger", "Username and password are required.")
        return web.redirect("/admin/dashboard")
    if role not in data.ROLES:
        req.flash("danger", "Choose a valid role.")
        return web.redirect("/admin/dashboard")
    if data.user_by_username(username):
        req.flash("danger", "That username is already taken.")
        return web.redirect("/admin/dashboard")
    data.execute(
        "INSERT INTO users (username, password_hash, role, staff_id, created_at)"
        " VALUES (?,?,?,?,?)",
        (username, hash_password(password), role, staff_id, to_str(datetime.now())),
    )
    data.log_audit(current_user(req), "User created", "{} ({})".format(username, role))
    req.flash("success", "Account '{}' created.".format(username))
    return web.redirect("/admin/dashboard")


def admin_skill_new(req):
    guard = require(req, "admin")
    if guard:
        return guard
    name = (req.form.get("name") or "").strip()
    if not name:
        req.flash("danger", "Skill name is required.")
    elif data.query_one("SELECT 1 AS ok FROM skill WHERE name = ?", (name,)):
        req.flash("warning", "That skill already exists.")
    else:
        data.execute("INSERT INTO skill (name) VALUES (?)", (name,))
        data.log_audit(current_user(req), "Skill created", name)
        req.flash("success", "Skill '{}' added.".format(name))
    return web.redirect("/admin/dashboard")
