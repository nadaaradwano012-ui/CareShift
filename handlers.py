"""Route handlers for CareShift-Lite.

Handlers validate input, call a service, then render a page from views_*.py.
Business rules live in services/; SQL lives in data.py.
"""

from datetime import date, datetime, time as dtime, timedelta

import data
import ui
import views_admin
import views_auth
import views_staff
import views_supervisor
import web
from security import hash_password, parse_dt, to_str, verify_password
from services import alerts, breaks, fatigue, forecast, recommendation

WORKLOAD_POINTS = data.WORKLOAD_LEVEL_POINTS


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
    if row is None or not row["is_active"]:
        return None
    user = dict(row)
    staff = data.user_staff(row)
    user["display_name"] = staff["full_name"] if staff else user["username"]
    user["staff"] = staff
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


def nav_counts(user):
    if user is None:
        return {}
    counts = {"notifications": data.unread_notifications(user["id"])}
    if user["role"] == "supervisor":
        counts["alerts"] = data.unread_alerts_total()
    return counts


def render(req, user, title, body, active=""):
    return web.Response(
        ui.layout(user, title, body, active, nav_counts(user), req.take_flash())
    )


def forbidden(req, message):
    user = current_user(req)
    page = ui.standalone("Not allowed", '<div style="padding:48px;text-align:center">'
                         "<h1>403</h1><p>{}</p><p><a href='/'>Back to my dashboard</a></p>"
                         "</div>".format(ui.esc(message)))
    return web.Response(page, status=403)


def not_found(req, message="That page or record does not exist."):
    user = current_user(req)
    page = ui.standalone("Not found", '<div style="padding:48px;text-align:center">'
                         "<h1>404</h1><p>{}</p><p><a href='/'>Back to my dashboard</a></p>"
                         "</div>".format(ui.esc(message)))
    return web.Response(page, status=404)


def _int(value, default=None):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def task_view(task):
    view = dict(task)
    skill = data.skill_of_task(task)
    view["skill_name"] = skill["name"] if skill else ""
    assignee = data.current_staff_of_task(task["id"])
    view["assignee"] = assignee["full_name"] if assignee else None
    return view


def staff_tasks(staff_id):
    """Tasks owned by a staff member, with skill name and assignment time."""
    rows = []
    for task in data.all_tasks_for_staff(staff_id):
        view = task_view(task)
        assignment = data.query_one(
            "SELECT assigned_at FROM task_assignment WHERE task_id = ? AND staff_id = ?"
            " AND active = 1 ORDER BY assigned_at DESC LIMIT 1", (task["id"], staff_id))
        view["assigned_at"] = assignment["assigned_at"] if assignment else None
        rows.append(view)
    return rows


def refresh_alerts():
    alerts.refresh_condition_alerts()


# ---------------------------------------------------------------------------
# authentication and shared account pages
# ---------------------------------------------------------------------------
def health(req):
    """Health check for hosting platforms. Never touches the database."""
    return web.Response("ok", content_type="text/plain; charset=utf-8")


def home(req):
    user = current_user(req)
    if user is None:
        return web.redirect("/login")
    return web.redirect({
        "supervisor": "/supervisor/dashboard",
        "staff": "/me/dashboard",
        "admin": "/admin/dashboard",
    }.get(user["role"], "/login"))


def login_get(req):
    if current_user(req) is not None:
        return web.redirect("/")
    return web.Response(views_auth.login_page(req.take_flash()))


def login_post(req):
    username = (req.form.get("username") or "").strip()
    password = req.form.get("password") or ""
    row = data.user_by_username(username)
    if row is None or not verify_password(password, row["password_hash"]):
        return web.Response(
            views_auth.login_page([("danger", "Incorrect username or password.")]), status=401)
    if not row["is_active"]:
        return web.Response(
            views_auth.login_page([("danger", "That account is deactivated. Ask the "
                                             "administrator to activate it.")]), status=403)
    token = web.new_session(row["id"])
    data.log_audit(dict(row), "Login", "user", row["id"],
                   "{} signed in as {}".format(username, row["role"]))
    response = web.redirect("/")
    response.headers["Set-Cookie"] = web.session_cookie(token, secure=req.secure)
    return response


def logout(req):
    user = current_user(req)
    if user:
        data.log_audit(user, "Logout", "user", user["id"], "{} signed out".format(user["username"]))
    web.drop_session(req.token)
    response = web.redirect("/login")
    response.headers["Set-Cookie"] = web.clear_cookie(secure=req.secure)
    return response


def profile_password(req):
    user = current_user(req)
    if user is None:
        return web.redirect("/login")
    current = req.form.get("current_password") or ""
    new = req.form.get("new_password") or ""
    confirm = req.form.get("confirm_password") or ""
    row = data.user_by_id(user["id"])
    if not verify_password(current, row["password_hash"]):
        req.flash("danger", "Your current password is not correct.")
    elif len(new) < 6:
        req.flash("danger", "The new password must be at least 6 characters.")
    elif new != confirm:
        req.flash("danger", "The new passwords do not match.")
    else:
        data.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                     (hash_password(new), user["id"]))
        data.log_audit(user, "Password changed", "user", user["id"], "password updated")
        req.flash("success", "Your password was updated.")
    return web.redirect(profile_href(user))


def profile_href(user):
    return {
        "supervisor": "/supervisor/profile",
        "staff": "/me/profile",
        "admin": "/admin/profile",
    }.get(user["role"], "/")


def _profile(req, user, summary):
    staff = user.get("staff")
    body = views_supervisor.profile_page(user, staff, summary)
    return render(req, user, "Profile", body, "profile")


# ---------------------------------------------------------------------------
# supervisor: dashboard
# ---------------------------------------------------------------------------
def supervisor_dashboard(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    user = current_user(req)
    refresh_alerts()
    now = datetime.now()
    staff_members = data.all_staff()
    rows = []
    for staff in staff_members:
        rows.append((staff, fatigue.compute_fatigue(staff, now),
                     data.current_shift(staff["id"], now), data.staff_skills(staff["id"])))
    rows.sort(key=lambda row: row[1]["index"], reverse=True)

    active = [staff for staff in staff_members if staff["on_duty"]]
    available = [staff for staff in active if staff["available"] and not staff["on_break"]]
    on_break = [staff for staff in staff_members if staff["on_break"]]
    pending_breaks = [r for r in data.break_requests() if r["status"] == "Pending"]
    stats = {
        "total": len(staff_members),
        "active": len(active),
        "available": len(available),
        "on_break": len(on_break),
        "off_duty": len(staff_members) - len(active),
        "high_fatigue": len([row for row in rows if row[1]["level"] == "High"]),
        "pending_breaks": len(pending_breaks),
    }
    pending_assistance = [r for r in data.assistance_requests()
                          if r["status"] in ("Pending", "Under Review")]
    # Workload & Surge Forecasting (FR-10): forecast from the staff on duty now.
    surge = forecast.forecast(now, len(active))
    body = views_supervisor.dashboard(stats, rows, pending_breaks, pending_assistance,
                                      data.alerts(limit=10, unread_only=True), now, surge)
    return render(req, user, "Dashboard", body, "dashboard")


# ---------------------------------------------------------------------------
# supervisor: staff
# ---------------------------------------------------------------------------
def staff_list(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    user = current_user(req)
    now = datetime.now()
    rows = [(staff, fatigue.compute_fatigue(staff, now), data.current_shift(staff["id"], now),
             data.staff_skills(staff["id"])) for staff in data.all_staff()]
    body = views_supervisor.staff_list(rows, fatigue.DISCLAIMER)
    return render(req, user, "Staff management", body, "staff")


def _staff_payload(req):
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
    body = views_supervisor.staff_form(data.all_skills(), None, None)
    return render(req, current_user(req), "Add staff", body, "staff")


def staff_new_post(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    user = current_user(req)
    values = _staff_payload(req)
    if not values["full_name"]:
        req.flash("danger", "Full name is required.")
        return render(req, user, "Add staff",
                      views_supervisor.staff_form(data.all_skills(), None, req.form), "staff")
    now = datetime.now()
    staff_id = data.execute(
        "INSERT INTO staff (full_name, job_title, phone, on_duty, available, on_break,"
        " last_break_at, shift_started_at, created_at) VALUES (?,?,?,?,?,0,NULL,?,?)",
        (values["full_name"], values["job_title"], values["phone"],
         1 if values["on_duty"] else 0, 1 if values["available"] else 0,
         to_str(now) if values["on_duty"] else None, to_str(now)))
    for skill_id in values["skill_ids"]:
        data.execute("INSERT OR IGNORE INTO staff_skills (staff_id, skill_id) VALUES (?,?)",
                     (staff_id, skill_id))
    data.log_audit(user, "Staff created", "staff", staff_id, values["full_name"])
    req.flash("success", "{} was added.".format(values["full_name"]))
    return web.redirect("/supervisor/staff")


def _staff_record(staff_id):
    staff = data.get_staff(staff_id)
    if staff is None:
        return None
    record = dict(staff)
    record["skills"] = data.staff_skills(staff["id"])
    return record


def staff_edit_get(req, staff_id):
    guard = require(req, "supervisor")
    if guard:
        return guard
    record = _staff_record(int(staff_id))
    if record is None:
        return not_found(req, "That staff member does not exist.")
    body = views_supervisor.staff_form(data.all_skills(), record, None)
    return render(req, current_user(req), "Edit staff", body, "staff")


def staff_edit_post(req, staff_id):
    guard = require(req, "supervisor")
    if guard:
        return guard
    user = current_user(req)
    staff = data.get_staff(int(staff_id))
    if staff is None:
        return not_found(req, "That staff member does not exist.")
    values = _staff_payload(req)
    if not values["full_name"]:
        req.flash("danger", "Full name is required.")
        return render(req, user, "Edit staff",
                      views_supervisor.staff_form(data.all_skills(), _staff_record(staff["id"]),
                                                  req.form), "staff")
    shift_started = staff["shift_started_at"]
    if values["on_duty"] and not staff["on_duty"]:
        shift_started = to_str(datetime.now())
    if not values["on_duty"]:
        shift_started = None
    data.execute(
        "UPDATE staff SET full_name = ?, job_title = ?, phone = ?, on_duty = ?, available = ?,"
        " on_break = ?, shift_started_at = ? WHERE id = ?",
        (values["full_name"], values["job_title"], values["phone"],
         1 if values["on_duty"] else 0, 1 if values["available"] else 0,
         0 if not values["on_duty"] else staff["on_break"], shift_started, staff["id"]))
    data.execute("DELETE FROM staff_skills WHERE staff_id = ?", (staff["id"],))
    for skill_id in values["skill_ids"]:
        data.execute("INSERT OR IGNORE INTO staff_skills (staff_id, skill_id) VALUES (?,?)",
                     (staff["id"], skill_id))
    data.log_audit(user, "Staff updated", "staff", staff["id"], values["full_name"])
    req.flash("success", "{} was updated.".format(values["full_name"]))
    return web.redirect("/supervisor/staff/{}".format(staff["id"]))


def staff_detail(req, staff_id):
    guard = require(req, "supervisor")
    if guard:
        return guard
    staff = data.get_staff(int(staff_id))
    if staff is None:
        return not_found(req, "That staff member does not exist.")
    now = datetime.now()
    body = views_supervisor.staff_detail(
        staff, fatigue.compute_fatigue(staff, now),
        data.sort_by_priority(data.active_tasks_for_staff(staff["id"])),
        data.current_shift(staff["id"], now), data.staff_skills(staff["id"]),
        data.staff_account_active(staff["id"]))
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
    if field == "on_duty":
        value = 0 if staff["on_duty"] else 1
        if value:
            data.execute("UPDATE staff SET on_duty = 1, shift_started_at = ? WHERE id = ?",
                         (to_str(datetime.now()), staff["id"]))
        else:
            data.execute("UPDATE staff SET on_duty = 0, on_break = 0, shift_started_at = NULL"
                         " WHERE id = ?", (staff["id"],))
    elif field == "available":
        value = 0 if staff["available"] else 1
        data.execute("UPDATE staff SET available = ? WHERE id = ?", (value, staff["id"]))
    else:
        req.flash("danger", "Unknown staff field.")
        return web.redirect("/supervisor/staff")
    data.log_audit(user, "Staff status changed", "staff", staff["id"],
                   "{} {} -> {}".format(staff["full_name"], field, value))
    req.flash("success", "{} updated.".format(staff["full_name"]))
    return web.redirect(req.form.get("next") or "/supervisor/staff")


# ---------------------------------------------------------------------------
# supervisor: shifts
# ---------------------------------------------------------------------------
SCHEDULE_BANDS = (
    {"label": "Morning 05:00-12:00", "tone": "blue"},
    {"label": "Evening 12:00-18:00", "tone": "purple"},
    {"label": "Night 18:00-05:00", "tone": "pink"},
)


def _band_index(hour):
    if 5 <= hour < 12:
        return 0
    if 12 <= hour < 18:
        return 1
    return 2


def _anchor_date(req, now):
    raw = req.query_value("date") or ""
    try:
        return datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError:
        return now.date()


def _build_schedule(req, now):
    view = "day" if req.query_value("view") == "day" else "week"
    anchor = _anchor_date(req, now)
    if view == "day":
        days = [anchor]
    else:
        monday = anchor - timedelta(days=anchor.weekday())
        days = [monday + timedelta(days=offset) for offset in range(7)]

    start_stamp = to_str(datetime.combine(days[0], dtime.min))
    end_stamp = to_str(datetime.combine(days[-1], dtime(23, 59, 59)))
    shifts = data.query(
        "SELECT * FROM shift WHERE end >= ? AND start <= ? ORDER BY start", (start_stamp, end_stamp))

    cells = {}
    shift_rows = []
    for shift in shifts:
        record = dict(shift)
        record["members"] = data.shift_members(shift["id"])
        record["staff_count"] = len(record["members"])
        record["short_name"] = shift["name"].split(" (")[0]
        shift_rows.append(record)

        start_dt = parse_dt(shift["start"])
        if start_dt is None:
            continue
        index = (start_dt.date() - days[0]).days
        if 0 <= index < len(days):
            cells.setdefault((_band_index(start_dt.hour), index), []).append(record)

    def url(view_name, day):
        return "/supervisor/shifts?view={}&date={}".format(view_name, day.strftime("%Y-%m-%d"))

    step = timedelta(days=1) if view == "day" else timedelta(days=7)
    if view == "day":
        label = anchor.strftime("%A %d %B %Y")
    elif days[0].month == days[-1].month:
        label = "{} - {}".format(days[0].strftime("%d"), days[-1].strftime("%d %B %Y"))
    else:
        label = "{} - {}".format(days[0].strftime("%d %b"), days[-1].strftime("%d %b %Y"))

    schedule = {
        "view": view,
        "days": [{"date": day, "label": day.strftime("%a %d"),
                  "is_today": day == now.date()} for day in days],
        "bands": [{"label": band["label"], "tone": band["tone"]} for band in SCHEDULE_BANDS],
        "cells": cells,
        "label": label,
        "prev_url": url(view, anchor - step),
        "next_url": url(view, anchor + step),
        "today_url": url(view, now.date()),
        "day_url": url("day", anchor),
        "week_url": url("week", anchor),
    }
    return schedule, shift_rows


def shifts_get(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    now = datetime.now()
    schedule, shifts = _build_schedule(req, now)
    staff_members = []
    for staff in data.all_staff():
        record = dict(staff)
        shift = data.current_shift(staff["id"], now)
        record["shift_name"] = shift["name"] if shift else None
        staff_members.append(record)
    body = views_supervisor.shifts(shifts, staff_members, now, now.strftime("%Y-%m-%d"), schedule)
    return render(req, current_user(req), "Shifts", body, "shifts")


def shifts_post(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    user = current_user(req)
    name = (req.form.get("name") or "").strip() or "Shift"
    start = parse_dt(req.form.get("start") or "")
    end = parse_dt(req.form.get("end") or "")
    if start is None or end is None:
        req.flash("danger", "Please give a valid start and end date/time.")
        return web.redirect("/supervisor/shifts")
    if end <= start:
        req.flash("danger", "The shift end must be after its start.")
        return web.redirect("/supervisor/shifts")
    shift_id = data.execute(
        "INSERT INTO shift (name, start, end, created_at) VALUES (?,?,?,?)",
        (name, to_str(start), to_str(end), to_str(datetime.now())))
    data.log_audit(user, "Shift created", "shift", shift_id,
                   "{} {} - {}".format(name, start.strftime("%Y-%m-%d %H:%M"), end.strftime("%H:%M")))
    req.flash("success", "Shift '{}' created.".format(name))
    return web.redirect("/supervisor/shifts")


def shift_assign(req, shift_id):
    guard = require(req, "supervisor")
    if guard:
        return guard
    user = current_user(req)
    shift = data.query_one("SELECT * FROM shift WHERE id = ?", (int(shift_id),))
    staff = data.get_staff(_int(req.form.get("staff_id")) or 0)
    if shift is None or staff is None:
        req.flash("danger", "Choose a staff member to assign.")
        return web.redirect("/supervisor/shifts")
    if data.query_one("SELECT 1 AS ok FROM shift_assignment WHERE shift_id = ? AND staff_id = ?",
                      (shift["id"], staff["id"])):
        req.flash("warning", "{} is already on {}.".format(staff["full_name"], shift["name"]))
        return web.redirect("/supervisor/shifts")
    data.execute("INSERT INTO shift_assignment (shift_id, staff_id, created_at) VALUES (?,?,?)",
                 (shift["id"], staff["id"], to_str(datetime.now())))
    now = datetime.now()
    if shift["start"] <= to_str(now) <= shift["end"]:
        data.execute("UPDATE staff SET on_duty = 1, shift_started_at = COALESCE("
                     "shift_started_at, ?) WHERE id = ?", (shift["start"], staff["id"]))
    data.log_audit(user, "Shift assignment", "shift", shift["id"],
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
        data.log_audit(current_user(req), "Shift unassignment", "shift", int(shift_id),
                       "{} removed".format(staff["full_name"]))
        req.flash("success", "{} removed from the shift.".format(staff["full_name"]))
    return web.redirect("/supervisor/shifts")


# ---------------------------------------------------------------------------
# supervisor: tasks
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
    body = views_supervisor.tasks([task_view(task) for task in tasks], counts, status_filter,
                                  sum(counts.values()))
    return render(req, current_user(req), "Tasks", body, "tasks")


def task_new_get(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    body = views_supervisor.task_form(data.all_skills(), data.TASK_PRIORITIES,
                                      data.WORKLOAD_LEVELS, WORKLOAD_POINTS, None)
    return render(req, current_user(req), "New task", body, "tasks")


def task_new_post(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    user = current_user(req)
    title = (req.form.get("title") or "").strip()
    description = (req.form.get("description") or "").strip()
    priority = req.form.get("priority")
    level = req.form.get("workload_level")
    skill_id = _int(req.form.get("required_skill_id"))
    errors = []
    if not title:
        errors.append("Title is required.")
    if priority not in data.TASK_PRIORITIES:
        errors.append("Choose a valid priority (BR-04).")
    if level not in data.WORKLOAD_LEVELS:
        errors.append("Choose a valid workload level (BR-04).")
    if not skill_id:
        errors.append("A required skill must be selected (BR-04).")
    if errors:
        for message in errors:
            req.flash("danger", message)
        return render(req, user, "New task",
                      views_supervisor.task_form(data.all_skills(), data.TASK_PRIORITIES,
                                                 data.WORKLOAD_LEVELS, WORKLOAD_POINTS,
                                                 req.form), "tasks")
    now = to_str(datetime.now())
    task_id = data.execute(
        "INSERT INTO task (title, description, priority, workload_level, required_skill_id,"
        " workload_points, status, created_at, updated_at) VALUES (?,?,?,?,?,?, 'Pending',?,?)",
        (title, description, priority, level, skill_id, WORKLOAD_POINTS[level], now, now))
    data.log_audit(user, "Task created", "task", task_id,
                   "{} (priority {}, workload {}, {} points)".format(
                       title, priority, level, WORKLOAD_POINTS[level]))
    req.flash("success", "Task '{}' created as Pending.".format(title))
    return web.redirect("/supervisor/tasks/{}/assign".format(task_id))


def task_detail(req, task_id):
    guard = require(req, "supervisor")
    if guard:
        return guard
    task = data.get_task(int(task_id))
    if task is None:
        return not_found(req, "That task does not exist.")
    body = views_supervisor.task_detail(
        task, data.task_history(task["id"]), data.current_staff_of_task(task["id"]),
        data.skill_of_task(task), data.TASK_STATUSES)
    return render(req, current_user(req), "Task {}".format(task["id"]), body, "tasks")


def task_status(req, task_id):
    guard = require(req, "supervisor")
    if guard:
        return guard
    user = current_user(req)
    task = data.get_task(int(task_id))
    if task is None:
        return not_found(req, "That task does not exist.")
    status = req.form.get("status")
    if status not in data.TASK_STATUSES:
        req.flash("danger", "Unknown status.")
        return web.redirect("/supervisor/tasks/{}".format(task["id"]))
    old = task["status"]
    data.execute("UPDATE task SET status = ?, updated_at = ? WHERE id = ?",
                 (status, to_str(datetime.now()), task["id"]))
    data.log_audit(user, "Task status changed", "task", task["id"],
                   "{}: {} -> {}".format(task["title"], old, status))
    staff = data.current_staff_of_task(task["id"])
    if staff:
        data.create_notification(
            data.user_id_for_staff(staff["id"]), "Task update",
            "'{}' moved from {} to {}.".format(task["title"], old, status), "/me/tasks")
        refresh_alerts()
    req.flash("success", "Task status changed from {} to {}.".format(old, status))
    return web.redirect("/supervisor/tasks/{}".format(task["id"]))


def task_assign_page(req, task_id):
    guard = require(req, "supervisor")
    if guard:
        return guard
    task = data.get_task(int(task_id))
    if task is None:
        return not_found(req, "That task does not exist.")
    result = recommendation.evaluate(task)
    if result["warning"]:
        alerts.raise_no_eligible_staff(task, result["warning"])
    if result["all_high_risk"]:
        alerts.raise_all_high_risk(task, result["candidates"])
    body = views_supervisor.assignment(task, result, data.skill_of_task(task))
    return render(req, current_user(req), "Assign task", body, "assignments")


def task_assign(req, task_id):
    """Save an assignment: revalidate, require justification for overrides,
    require a second confirmation when every candidate is high risk."""
    guard = require(req, "supervisor")
    if guard:
        return guard
    user = current_user(req)
    task = data.get_task(int(task_id))
    if task is None:
        return not_found(req, "That task does not exist.")
    if task["status"] not in ("Pending", "Assigned"):
        alerts.raise_assignment_conflict(
            task, data.get_staff(_int(req.form.get("staff_id")) or 0) or
            {"full_name": "unknown staff", "id": 0},
            "the task is no longer open for assignment")
        req.flash("danger", "This task is no longer open for assignment.")
        return web.redirect("/supervisor/tasks/{}".format(task["id"]))

    staff_id = _int(req.form.get("staff_id"))
    staff = data.get_staff(staff_id) if staff_id else None
    if staff is None:
        req.flash("danger", "Choose a staff member first.")
        return web.redirect("/supervisor/tasks/{}/assign".format(task["id"]))

    # Revalidate eligibility at the moment of saving.
    candidate, error = recommendation.revalidate(task, staff["id"])
    if error:
        alerts.raise_assignment_conflict(task, staff, error)
        req.flash("danger", error)
        return web.redirect("/supervisor/tasks/{}/assign".format(task["id"]))

    result = recommendation.evaluate(task)
    top_id = result["top"]["staff"]["id"] if result["top"] else None
    justification = (req.form.get("override_justification") or "").strip()
    if top_id and staff["id"] != top_id and not justification:
        req.flash("danger", "You picked a candidate who is not ranked first. A written override "
                            "justification is required.")
        body = views_supervisor.assignment(task, result, data.skill_of_task(task),
                                           values=req.form)
        return render(req, user, "Assign task", body, "assignments")

    high_risk_confirmed = req.form.get("high_risk_confirmed") == "1"
    if result["all_high_risk"] and not high_risk_confirmed:
        body = views_supervisor.assignment(task, result, data.skill_of_task(task),
                                           confirmation=candidate, values=req.form)
        return render(req, user, "Confirm assignment", body, "assignments")

    data.execute("UPDATE task_assignment SET active = 0 WHERE task_id = ? AND active = 1",
                 (task["id"],))
    data.execute(
        "INSERT INTO task_assignment (task_id, staff_id, assigned_by_id, assigned_at, active,"
        " shift_assignment_id, override_justification, high_risk_confirmed)"
        " VALUES (?,?,?,?,1,?,?,?)",
        (task["id"], staff["id"], user["id"], to_str(datetime.now()),
         candidate["shift_assignment_id"], justification or None,
         1 if high_risk_confirmed else 0))
    data.execute("UPDATE task SET status = 'Assigned', updated_at = ? WHERE id = ?",
                 (to_str(datetime.now()), task["id"]))
    data.log_audit(user, "Assignment approved", "task", task["id"],
                   "{} assigned to {} (rank {}, FRI {:.0f}{})".format(
                       task["title"], staff["full_name"], candidate["rank"],
                       candidate["fatigue"]["index"],
                       ", override: " + justification if justification else ""))
    data.create_notification(
        data.user_id_for_staff(staff["id"]), "Assignment",
        "'{}' was assigned to you (priority {}, workload {}).".format(
            task["title"], task["priority"], task["workload_level"]), "/me/tasks")
    if result["all_high_risk"]:
        alerts.raise_all_high_risk(task, result["candidates"])
    refresh_alerts()
    req.flash("success", "Task assigned to {}. Their workload and FRI were recalculated.".format(
        staff["full_name"]))
    return web.redirect("/supervisor/tasks/{}".format(task["id"]))


def task_reject(req, task_id):
    guard = require(req, "supervisor")
    if guard:
        return guard
    user = current_user(req)
    task = data.get_task(int(task_id))
    if task is None:
        return not_found(req, "That task does not exist.")
    reason = (req.form.get("reason") or "").strip()
    data.log_audit(user, "Recommendation rejected", "task", task["id"],
                   "{}: {}".format(task["title"], reason or "no reason given"))
    req.flash("info", "Recommendation rejected. The task stays Pending (BR-08).")
    return web.redirect("/supervisor/tasks/{}".format(task["id"]))


def assignments_page(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    pending = [task_view(task) for task in data.sort_by_priority(
        [task for task in data.all_tasks() if task["status"] in ("Pending", "Assigned")])]
    body = views_supervisor.assignments_page(pending, data.assignment_feed(20))
    return render(req, current_user(req), "Task assignments", body, "assignments")


# ---------------------------------------------------------------------------
# supervisor: breaks and assistance
# ---------------------------------------------------------------------------
def breaks_page(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    rows = data.break_requests()
    groups = {}
    for status in data.BREAK_STATUSES:
        groups[status] = [row for row in rows if row["status"] == status]
    body = views_supervisor.breaks_page(groups, data.break_status_counts())
    return render(req, current_user(req), "Break management", body, "breaks")


def break_action(req, request_id, action):
    guard = require(req, "supervisor")
    if guard:
        return guard
    user = current_user(req)
    try:
        if action == "approve":
            row = breaks.approve(int(request_id), user)
            req.flash("success", "Break request for {} approved. They start it themselves.".format(
                row["staff_name"]))
        elif action == "reject":
            row = breaks.reject(int(request_id), user, req.form.get("reason", ""))
            req.flash("success", "Break request for {} rejected.".format(row["staff_name"]))
        elif action == "start":
            row = breaks.start(int(request_id), user)
            req.flash("success", "{} is now on a break.".format(row["staff_name"]))
        elif action == "end":
            row = breaks.end(int(request_id), user)
            req.flash("success", "Break for {} ended.".format(row["staff_name"]))
        else:
            req.flash("danger", "Unknown break action.")
    except breaks.BreakError as error:
        req.flash("danger", str(error))
    return web.redirect("/supervisor/breaks")


def assistance_page(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    body = views_supervisor.assistance_page(data.assistance_requests())
    return render(req, current_user(req), "Assistance requests", body, "assistance")


def assistance_action(req, request_id, action):
    guard = require(req, "supervisor")
    if guard:
        return guard
    user = current_user(req)
    row = data.get_assistance_request(int(request_id))
    if row is None:
        return not_found(req, "That request does not exist.")
    if action == "review":
        data.execute("UPDATE assistance_request SET status = 'Under Review', decided_by_id = ?,"
                     " decided_at = ? WHERE id = ?",
                     (user["id"], to_str(datetime.now()), row["id"]))
        data.log_audit(user, "Assistance under review", "assistance_request", row["id"],
                       row["staff_name"])
        req.flash("success", "Request marked as under review.")
    elif action == "resolve":
        notes = (req.form.get("resolution_notes") or "").strip() or "Resolved by supervisor"
        data.execute("UPDATE assistance_request SET status = 'Resolved', resolution_notes = ?,"
                     " decided_by_id = ?, decided_at = ? WHERE id = ?",
                     (notes, user["id"], to_str(datetime.now()), row["id"]))
        data.log_audit(user, "Assistance resolved", "assistance_request", row["id"],
                       "{}: {}".format(row["staff_name"], notes))
        data.create_notification(data.user_id_for_staff(row["staff_id"]), "Request decision",
                                 "Your assistance request was resolved: {}".format(notes),
                                 "/me/assistance")
        req.flash("success", "Request resolved.")
    elif action == "reject":
        data.execute("UPDATE assistance_request SET status = 'Rejected', decided_by_id = ?,"
                     " decided_at = ? WHERE id = ?",
                     (user["id"], to_str(datetime.now()), row["id"]))
        data.log_audit(user, "Assistance rejected", "assistance_request", row["id"],
                       row["staff_name"])
        req.flash("success", "Request rejected.")
    return web.redirect("/supervisor/assistance")


# ---------------------------------------------------------------------------
# supervisor: alerts, audit, profile
# ---------------------------------------------------------------------------
def alerts_page(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    user = current_user(req)
    refresh_alerts()
    body = views_supervisor.alerts_page(data.alerts(limit=40),
                                        data.notifications_for_user(user["id"], limit=20))
    return render(req, user, "Alerts & notifications", body, "alerts")


def alert_read(req, alert_id):
    guard = require(req, "supervisor")
    if guard:
        return guard
    data.execute("UPDATE alert SET is_read = 1 WHERE id = ?", (int(alert_id),))
    return web.redirect("/supervisor/alerts")


def alerts_read_all(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    data.execute("UPDATE alert SET is_read = 1 WHERE is_read = 0")
    req.flash("success", "All alerts marked as read.")
    return web.redirect("/supervisor/alerts")


def audit_page(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    body = views_supervisor.audit_page(data.audit_entries(200))
    return render(req, current_user(req), "Audit log", body, "audit")


def supervisor_profile(req):
    guard = require(req, "supervisor")
    if guard:
        return guard
    return _profile(req, current_user(req),
                    "Your account and password. Operational settings are managed on the other pages.")


# ---------------------------------------------------------------------------
# staff pages
# ---------------------------------------------------------------------------
def _my_staff(req):
    user = current_user(req)
    if user is None:
        return None
    return data.get_staff(user["staff_id"]) if user["staff_id"] else None


def staff_dashboard(req):
    guard = require(req, "staff")
    if guard:
        return guard
    user = current_user(req)
    staff = _my_staff(req)
    if staff is None:
        return forbidden(req, "Your account is not linked to a staff record.")
    now = datetime.now()
    tasks = staff_tasks(staff["id"])
    active = [task for task in tasks if task["status"] in ("Assigned", "In Progress")]
    finished = [task for task in tasks if task["status"] in ("Completed", "Cancelled")]
    break_rows = data.break_requests_for_staff(staff["id"])
    assistance_rows = data.assistance_for_staff(staff["id"])
    body = views_staff.dashboard(
        staff, fatigue.compute_fatigue(staff, now), data.current_shift(staff["id"], now),
        data.sort_by_priority(active), data.sort_by_priority(finished)[:5],
        data.notifications_for_user(user["id"], limit=6),
        break_rows, assistance_rows, data.active_break_for_staff(staff["id"]), now)
    return render(req, user, "My dashboard", body, "dashboard")


def staff_tasks_page(req):
    guard = require(req, "staff")
    if guard:
        return guard
    staff = _my_staff(req)
    if staff is None:
        return forbidden(req, "Your account is not linked to a staff record.")
    body = views_staff.tasks_page(staff, data.sort_by_priority(staff_tasks(staff["id"])))
    return render(req, current_user(req), "My tasks", body, "tasks")


def _my_task(req, task_id):
    staff = _my_staff(req)
    if staff is None:
        return None, None, forbidden(req, "Your account is not linked to a staff record.")
    task = data.get_task(int(task_id))
    if task is None:
        return None, None, not_found(req, "That task does not exist.")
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
    assignment = data.query_one(
        "SELECT * FROM task_assignment WHERE task_id = ? AND staff_id = ? AND active = 1"
        " ORDER BY assigned_at DESC LIMIT 1", (task["id"], staff["id"]))
    body = views_staff.task_detail(task, data.skill_of_task(task),
                                   ("In Progress", "Completed"), assignment)
    return render(req, current_user(req), task["title"], body, "tasks")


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
    old = task["status"]
    data.execute("UPDATE task SET status = ?, updated_at = ? WHERE id = ?",
                 (status, to_str(datetime.now()), task["id"]))
    data.log_audit(current_user(req), "Task status changed", "task", task["id"],
                   "{}: {} -> {} (by staff)".format(task["title"], old, status))
    refresh_alerts()
    req.flash("success", "'{}' moved from {} to {}.".format(task["title"], old, status))
    return web.redirect("/me/tasks/{}".format(task["id"]))


def staff_breaks_page(req):
    guard = require(req, "staff")
    if guard:
        return guard
    staff = _my_staff(req)
    if staff is None:
        return forbidden(req, "Your account is not linked to a staff record.")
    rows = data.break_requests_for_staff(staff["id"])
    approved = [row for row in rows if row["status"] == "Approved"]
    body = views_staff.breaks_page(staff, rows, data.active_break_for_staff(staff["id"]), approved)
    return render(req, current_user(req), "My breaks", body, "breaks")


def staff_break_request(req):
    guard = require(req, "staff")
    if guard:
        return guard
    staff = _my_staff(req)
    if staff is None:
        return forbidden(req, "Your account is not linked to a staff record.")
    if data.pending_break_for_staff(staff["id"]) or data.active_break_for_staff(staff["id"]):
        req.flash("warning", "You already have a break pending or active.")
        return web.redirect("/me/breaks")
    reason = (req.form.get("reason") or "").strip()
    minutes = _int(req.form.get("minutes")) or 15
    request_id = data.execute(
        "INSERT INTO break_request (staff_id, reason, status, requested_minutes, created_at)"
        " VALUES (?,?, 'Pending', ?, ?)",
        (staff["id"], reason, minutes, to_str(datetime.now())))
    data.log_audit(current_user(req), "Break requested", "break_request", request_id,
                   "{}: {} minutes".format(staff["full_name"], minutes))
    for supervisor_user in data.users_by_role("supervisor"):
        data.create_notification(
            supervisor_user["id"], "Request submitted",
            "{} requested a {} minute break.".format(staff["full_name"], minutes),
            "/supervisor/breaks")
    req.flash("success", "Break request sent. Your tasks are unchanged (BR-11).")
    return web.redirect("/me/breaks")


def staff_break_start(req, request_id):
    guard = require(req, "staff")
    if guard:
        return guard
    staff = _my_staff(req)
    row = data.get_break_request(int(request_id))
    if row is None or staff is None or row["staff_id"] != staff["id"]:
        return forbidden(req, "That break request is not yours.")
    try:
        breaks.start(row["id"], current_user(req))
        req.flash("success", "Your break has started. You are marked On Break.")
    except breaks.BreakError as error:
        req.flash("danger", str(error))
    return web.redirect("/me/breaks")


def staff_break_end(req, request_id):
    guard = require(req, "staff")
    if guard:
        return guard
    staff = _my_staff(req)
    row = data.get_break_request(int(request_id))
    if row is None or staff is None or row["staff_id"] != staff["id"]:
        return forbidden(req, "That break request is not yours.")
    try:
        breaks.end(row["id"], current_user(req))
        req.flash("success", "Welcome back. Your last-break time is recorded.")
    except breaks.BreakError as error:
        req.flash("danger", str(error))
    return web.redirect("/me/breaks")


def staff_assistance_page(req):
    guard = require(req, "staff")
    if guard:
        return guard
    staff = _my_staff(req)
    if staff is None:
        return forbidden(req, "Your account is not linked to a staff record.")
    body = views_staff.assistance_page(
        staff, data.assistance_for_staff(staff["id"]),
        data.active_tasks_for_staff(staff["id"]))
    return render(req, current_user(req), "Request assistance", body, "assistance")


def staff_assistance_request(req):
    guard = require(req, "staff")
    if guard:
        return guard
    staff = _my_staff(req)
    if staff is None:
        return forbidden(req, "Your account is not linked to a staff record.")
    if data.pending_assistance_for_staff(staff["id"]):
        req.flash("warning", "You already have an assistance request open.")
        return web.redirect("/me/assistance")
    reason = (req.form.get("reason") or "").strip()
    task_id = _int(req.form.get("task_id"))
    if not reason:
        req.flash("danger", "Describe the help you need.")
        return web.redirect("/me/assistance")
    request_id = data.execute(
        "INSERT INTO assistance_request (staff_id, task_id, reason, status, created_at)"
        " VALUES (?,?,?, 'Pending', ?)",
        (staff["id"], task_id or None, reason, to_str(datetime.now())))
    data.log_audit(current_user(req), "Assistance requested", "assistance_request", request_id,
                   staff["full_name"])
    for supervisor_user in data.users_by_role("supervisor"):
        data.create_notification(
            supervisor_user["id"], "Request submitted",
            "{} requested assistance.".format(staff["full_name"]), "/supervisor/assistance")
    req.flash("success", "Assistance request sent to the supervisor.")
    return web.redirect("/me/assistance")


def staff_notifications(req):
    guard = require(req, "staff")
    if guard:
        return guard
    user = current_user(req)
    staff = _my_staff(req)
    if staff is None:
        return forbidden(req, "Your account is not linked to a staff record.")
    body = views_staff.notifications_page(staff, data.notifications_for_user(user["id"]))
    return render(req, user, "Notifications", body, "notifications")


def staff_notification_read(req, notification_id):
    guard = require(req, "staff")
    if guard:
        return guard
    user = current_user(req)
    row = data.get_notification(int(notification_id))
    if row is None or row["user_id"] != user["id"]:
        return forbidden(req, "That notification is not yours.")
    data.mark_notification_read(row["id"])
    return web.redirect("/me/notifications")


def staff_profile(req):
    guard = require(req, "staff")
    if guard:
        return guard
    user = current_user(req)
    staff = _my_staff(req)
    summary = "Your staff record, availability and skills are managed by your supervisor."
    if staff:
        summary = "{} &middot; {}. Your staff record is managed by your supervisor.".format(
            staff["full_name"], staff["job_title"])
    return _profile(req, user, summary)


# ---------------------------------------------------------------------------
# administrator pages
# ---------------------------------------------------------------------------
def admin_dashboard(req):
    guard = require(req, "admin")
    if guard:
        return guard
    body = views_admin.dashboard(
        data.account_counts(), data.user_count_by_role(), data.audit_entries(10),
        data.staff_with_accounts())
    return render(req, current_user(req), "Administration", body, "dashboard")


def admin_users(req):
    guard = require(req, "admin")
    if guard:
        return guard
    body = views_admin.users(data.all_users(), data.all_staff())
    return render(req, current_user(req), "User management", body, "users")


def admin_user_new(req):
    guard = require(req, "admin")
    if guard:
        return guard
    user = current_user(req)
    username = (req.form.get("username") or "").strip()
    password = req.form.get("password") or ""
    role = req.form.get("role")
    staff_id = _int(req.form.get("staff_id"))
    if not username or len(password) < 6:
        req.flash("danger", "A username and a password of at least 6 characters are required.")
    elif role not in data.ROLES:
        req.flash("danger", "Choose a valid role.")
    elif data.user_by_username(username):
        req.flash("danger", "That username is already taken.")
    else:
        user_id = data.execute(
            "INSERT INTO users (username, password_hash, role, staff_id, is_active, created_at)"
            " VALUES (?,?,?,?,1,?)",
            (username, hash_password(password), role, staff_id or None,
             to_str(datetime.now())))
        data.log_audit(user, "Account created", "user", user_id, "{} ({})".format(username, role))
        req.flash("success", "Account '{}' created.".format(username))
    return web.redirect("/admin/users")


def admin_user_toggle(req, user_id):
    guard = require(req, "admin")
    if guard:
        return guard
    actor = current_user(req)
    target = data.user_by_id(int(user_id))
    if target is None:
        return not_found(req, "That account does not exist.")
    if target["id"] == actor["id"]:
        req.flash("danger", "You cannot deactivate your own account.")
        return web.redirect("/admin/users")
    new_state = not bool(target["is_active"])
    data.set_user_active(target["id"], new_state)
    data.log_audit(actor, "Account activated" if new_state else "Account deactivated",
                   "user", target["id"], target["username"])
    req.flash("success", "{} {}.".format(
        target["username"], "activated" if new_state else "deactivated"))
    return web.redirect("/admin/users")


def admin_staff(req):
    guard = require(req, "admin")
    if guard:
        return guard
    body = views_admin.staff_profiles(data.staff_with_accounts())
    return render(req, current_user(req), "Staff profiles", body, "staff")


def admin_roles(req):
    guard = require(req, "admin")
    if guard:
        return guard
    permissions = [
        ("supervisor", "Department oversight: staff, shifts, tasks, assignments, breaks, alerts."),
        ("staff", "Own work: tasks, break and assistance requests, notifications."),
        ("admin", "System configuration: accounts, roles, skills, audit trail."),
    ]
    body = views_admin.roles(data.user_count_by_role(), permissions)
    return render(req, current_user(req), "Role management", body, "roles")


def admin_skills(req):
    guard = require(req, "admin")
    if guard:
        return guard
    rows = data.query(
        "SELECT s.*, (SELECT COUNT(*) FROM staff_skills ss WHERE ss.skill_id = s.id) AS staff_count,"
        " (SELECT COUNT(*) FROM task t WHERE t.required_skill_id = s.id) AS task_count"
        " FROM skill s ORDER BY s.name")
    body = views_admin.skills(rows)
    return render(req, current_user(req), "Skills management", body, "skills")


def admin_skill_new(req):
    guard = require(req, "admin")
    if guard:
        return guard
    user = current_user(req)
    name = (req.form.get("name") or "").strip()
    if not name:
        req.flash("danger", "A skill name is required.")
    elif data.query_one("SELECT 1 AS ok FROM skill WHERE name = ?", (name,)):
        req.flash("warning", "That skill already exists.")
    else:
        skill_id = data.execute("INSERT INTO skill (name) VALUES (?)", (name,))
        data.log_audit(user, "Skill created", "skill", skill_id, name)
        req.flash("success", "Skill '{}' added.".format(name))
    return web.redirect("/admin/skills")


def admin_audit(req):
    guard = require(req, "admin")
    if guard:
        return guard
    body = views_supervisor.audit_page(data.audit_entries(200))
    return render(req, current_user(req), "Audit log", body, "audit")


def admin_profile(req):
    guard = require(req, "admin")
    if guard:
        return guard
    return _profile(req, current_user(req), "Your administrator account and password.")
