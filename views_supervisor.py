"""HTML for the supervisor screens (mirrors templates/supervisor/*)."""

from security import fmt
from views_common import (
    alert_type_badge,
    badge,
    duty_badges,
    esc,
    fatigue_badge,
    fatigue_bars,
    priority_badge,
    stat_card,
    status_badge,
)


def dashboard_body(stats, rows, pending_tasks, alerts, break_requests, assistance_requests, note):
    cards = "".join(
        [
            stat_card("On duty", stats["on_duty"], "of {} staff".format(stats["staff_total"]),
                      "people", "primary"),
            stat_card("Available now", stats["available"],
                      "of {} staff".format(stats["staff_total"]), "person-check", "success"),
            stat_card("On break", stats["on_break"], "of {} staff".format(stats["staff_total"]),
                      "cup-hot", "info"),
            stat_card("High fatigue", stats["high_fatigue"],
                      "of {} staff".format(stats["staff_total"]), "activity", "danger"),
            stat_card("Department workload", stats["department_workload"],
                      "points over {} active tasks".format(stats["active_tasks"]),
                      "clipboard2-data", "warning"),
            stat_card("Pending tasks", stats["pending_tasks"], "waiting for assignment",
                      "hourglass-split", "secondary"),
        ]
    )

    staff_rows = "".join(
        """
            <tr>
              <td>
                <a href="/supervisor/staff/{id}" class="fw-semibold text-decoration-none">{name}</a>
                <div class="small text-body-secondary">{title}</div>
              </td>
              <td>{duty}</td>
              <td class="text-center">{tasks}</td>
              <td class="text-center">{points}</td>
              <td>{fatigue}</td>
              <td class="small text-body-secondary">{h} / {b} / {w}</td>
            </tr>""".format(
            id=staff["id"],
            name=esc(staff["full_name"]),
            title=esc(staff["job_title"]),
            duty=duty_badges(staff),
            tasks=picture["active_task_count"],
            points=picture["workload_points"],
            fatigue=fatigue_badge(picture),
            h="{:.0f}".format(picture["working_hours_score"]),
            b="{:.0f}".format(picture["break_interval_score"]),
            w="{:.0f}".format(picture["workload_score"]),
        )
        for staff, picture in rows
    )

    pending_rows = "".join(
        """
            <tr>
              <td>{title}</td>
              <td>{priority}</td>
              <td class="small">{skill}</td>
              <td class="text-center">{points}</td>
              <td class="text-end"><a class="btn btn-sm btn-outline-primary" href="/supervisor/tasks/{id}/recommend">Recommend</a></td>
            </tr>""".format(
            title=esc(task["title"]),
            priority=priority_badge(task),
            skill=esc(task["skill_name"]),
            points=task["workload_points"],
            id=task["id"],
        )
        for task in pending_tasks
    ) or '<tr><td colspan="5" class="text-body-secondary small">No pending tasks. Every task has an owner.</td></tr>'

    alert_items = "".join(
        """
        <li class="list-group-item">
          <div class="d-flex justify-content-between gap-2">
            <div>
              {type_badge}
              <div class="small mt-1">{message}</div>
              <div class="text-body-secondary" style="font-size:.75rem">{when}</div>
            </div>
            <form method="post" action="/supervisor/alerts/{id}/read">
              <button class="btn btn-sm btn-outline-secondary" title="Mark as read"><i class="bi bi-check2"></i></button>
            </form>
          </div>
        </li>""".format(
            type_badge=alert_type_badge(alert["alert_type"]),
            message=esc(alert["message"]),
            when=fmt(alert["created_at"], "%H:%M"),
            id=alert["id"],
        )
        for alert in alerts
    ) or '<li class="list-group-item small text-body-secondary">No unread alerts.</li>'

    request_items = "".join(
        """
        <div class="list-group-item">
          <div class="d-flex justify-content-between">
            <div><span class="badge bg-info">Break</span> <strong class="small">{name}</strong>
              <div class="small text-body-secondary">{reason}</div></div>
            <div class="text-nowrap">
              <form method="post" action="/supervisor/requests/break/{id}/approve" class="d-inline">
                <button class="btn btn-sm btn-success">Approve</button>
              </form>
              <form method="post" action="/supervisor/requests/break/{id}/reject" class="d-inline">
                <button class="btn btn-sm btn-outline-danger">Reject</button>
              </form>
            </div>
          </div>
        </div>""".format(name=esc(row["staff_name"]), reason=esc(row["reason"] or "No reason given"),
                          id=row["id"])
        for row in break_requests
    ) + "".join(
        """
        <div class="list-group-item">
          <div class="d-flex justify-content-between">
            <div><span class="badge bg-secondary">Assistance</span> <strong class="small">{name}</strong>
              <div class="small text-body-secondary">{reason}</div></div>
            <div class="text-nowrap">
              <form method="post" action="/supervisor/requests/assistance/{id}/approve" class="d-inline">
                <button class="btn btn-sm btn-success">Approve</button>
              </form>
              <form method="post" action="/supervisor/requests/assistance/{id}/reject" class="d-inline">
                <button class="btn btn-sm btn-outline-danger">Reject</button>
              </form>
            </div>
          </div>
        </div>""".format(name=esc(row["staff_name"]), reason=esc(row["reason"] or "No reason given"),
                          id=row["id"])
        for row in assistance_requests
    )
    if not request_items:
        request_items = '<div class="list-group-item small text-body-secondary">No open requests.</div>'

    return """
<div class="d-flex justify-content-between align-items-end mb-3 flex-wrap gap-2">
  <div>
    <h1 class="h3 mb-1">Department overview</h1>
    <p class="text-body-secondary mb-0 small">Live workload, fatigue risk and open decisions for the emergency department.</p>
  </div>
  <div class="d-flex gap-2">
    <a class="btn btn-outline-primary btn-sm" href="/supervisor/tasks/new"><i class="bi bi-plus-lg"></i> New task</a>
    <a class="btn btn-outline-secondary btn-sm" href="/supervisor/shifts"><i class="bi bi-calendar-week"></i> Shifts</a>
  </div>
</div>

<div class="row g-3 mb-4">{cards}</div>

<div class="row g-4">
  <div class="col-xl-8">
    <div class="card mb-4">
      <div class="card-header bg-white d-flex justify-content-between align-items-center">
        <span class="section-title">Staff workload &amp; fatigue risk</span>
        <a class="small" href="/supervisor/staff">Manage staff &rarr;</a>
      </div>
      <div class="table-responsive">
        <table class="table table-sm table-hover mb-0 align-middle">
          <thead class="table-light">
            <tr><th>Staff</th><th>Status</th><th class="text-center">Active tasks</th>
              <th class="text-center">Workload pts</th><th>Fatigue risk</th>
              <th>Sub-scores (h / break / work)</th></tr>
          </thead>
          <tbody>{staff_rows}</tbody>
        </table>
      </div>
      <div class="card-footer bg-white small text-body-secondary"><i class="bi bi-info-circle"></i> {note}</div>
    </div>

    <div class="card">
      <div class="card-header bg-white d-flex justify-content-between align-items-center">
        <span class="section-title">Pending tasks needing assignment</span>
        <a class="small" href="/supervisor/tasks?status=Pending">All pending &rarr;</a>
      </div>
      <div class="table-responsive">
        <table class="table table-sm mb-0 align-middle">
          <thead class="table-light"><tr><th>Task</th><th>Priority</th><th>Required skill</th>
            <th class="text-center">Points</th><th></th></tr></thead>
          <tbody>{pending_rows}</tbody>
        </table>
      </div>
    </div>
  </div>

  <div class="col-xl-4">
    <div class="card mb-4">
      <div class="card-header bg-white d-flex justify-content-between align-items-center">
        <span class="section-title">Unread alerts</span>
        <form method="post" action="/supervisor/alerts/read-all">
          <button class="btn btn-sm btn-link p-0" type="submit">Mark all read</button>
        </form>
      </div>
      <ul class="list-group list-group-flush">{alert_items}</ul>
      <div class="card-footer bg-white"><a class="small" href="/supervisor/requests">Open alerts &amp; requests &rarr;</a></div>
    </div>

    <div class="card">
      <div class="card-header bg-white section-title">Open requests</div>
      <div class="list-group list-group-flush">{request_items}</div>
    </div>
  </div>
</div>""".format(cards=cards, staff_rows=staff_rows, note=esc(note),
                 pending_rows=pending_rows, alert_items=alert_items,
                 request_items=request_items)


def staff_list_body(rows, note):
    body_rows = "".join(
        """
        <tr>
          <td>
            <a class="fw-semibold text-decoration-none" href="/supervisor/staff/{id}">{name}</a>
            <div class="small text-body-secondary">{title}{phone}</div>
          </td>
          <td class="small">{skills}</td>
          <td class="small">{shift}</td>
          <td>{duty}</td>
          <td class="text-center">{tasks}</td>
          <td>{fatigue}</td>
          <td class="text-end text-nowrap">
            <form method="post" action="/supervisor/staff/{id}/toggle" class="d-inline">
              <input type="hidden" name="field" value="on_duty">
              <button class="btn btn-sm btn-outline-secondary">{duty_action}</button>
            </form>
            <form method="post" action="/supervisor/staff/{id}/toggle" class="d-inline">
              <input type="hidden" name="field" value="available">
              <button class="btn btn-sm btn-outline-secondary">{av_action}</button>
            </form>
            {end_break}
            <a class="btn btn-sm btn-outline-primary" href="/supervisor/staff/{id}/edit">Edit</a>
          </td>
        </tr>""".format(
            id=staff["id"],
            name=esc(staff["full_name"]),
            title=esc(staff["job_title"]),
            phone=" &middot; {}".format(esc(staff["phone"])) if staff["phone"] else "",
            skills="".join(
                '<span class="badge bg-light text-dark border me-1">{}</span>'.format(esc(s["name"]))
                for s in skills
            ) or '<span class="text-body-secondary">No skills recorded</span>',
            shift=esc(shift["name"]) if shift else '<span class="text-body-secondary">No shift today</span>',
            duty=duty_badges(staff),
            tasks=picture["active_task_count"],
            fatigue=fatigue_badge(picture),
            duty_action="Set off duty" if staff["on_duty"] else "Set on duty",
            av_action="Make unavailable" if staff["available"] else "Make available",
            end_break=(
                '<form method="post" action="/supervisor/staff/{}/end-break" class="d-inline">'
                '<button class="btn btn-sm btn-info">End break</button></form>'.format(staff["id"])
                if staff["on_break"] else ""
            ),
        )
        for staff, picture, shift, skills in rows
    )

    return """
<div class="d-flex justify-content-between align-items-end mb-3 flex-wrap gap-2">
  <div>
    <h1 class="h3 mb-1">Staff management</h1>
    <p class="text-body-secondary small mb-0">Duty status, availability, skills and current fatigue risk. Changes recalculate workload everywhere immediately.</p>
  </div>
  <a class="btn btn-primary" href="/supervisor/staff/new"><i class="bi bi-person-plus"></i> Add staff</a>
</div>

<div class="card">
  <div class="table-responsive">
    <table class="table table-hover align-middle mb-0">
      <thead class="table-light">
        <tr><th>Staff</th><th>Skills</th><th>Current shift</th><th>Status</th>
          <th class="text-center">Active tasks</th><th>Fatigue risk</th><th class="text-end">Actions</th></tr>
      </thead>
      <tbody>{rows}</tbody>
    </table>
  </div>
  <div class="card-footer bg-white small text-body-secondary"><i class="bi bi-info-circle"></i> {note}</div>
</div>""".format(rows=body_rows, note=esc(note))


def staff_form_body(skills, staff, values):
    values = values or {}
    name = values.get("full_name", staff["full_name"] if staff else "")
    title = values.get("job_title", staff["job_title"] if staff else "Nurse")
    phone = values.get("phone", (staff["phone"] or "") if staff else "")
    if values:
        on_duty = "on_duty" in values
        available = "available" in values
    elif staff:
        on_duty = bool(staff["on_duty"])
        available = bool(staff["available"])
    else:
        on_duty = available = True
    selected = values.get("skill_ids")
    if selected is None:
        selected = [str(s["id"]) for s in (staff["skills"] if staff else [])]

    skill_boxes = "".join(
        """
                <div class="col-md-4">
                  <div class="form-check">
                    <input class="form-check-input" type="checkbox" name="skill_ids" value="{id}"
                           id="skill{id}" {checked}>
                    <label class="form-check-label" for="skill{id}">{name}</label>
                  </div>
                </div>""".format(
            id=skill["id"],
            name=esc(skill["name"]),
            checked="checked" if str(skill["id"]) in selected else "",
        )
        for skill in skills
    )

    return """
<div class="row justify-content-center">
  <div class="col-xl-8">
    <div class="card">
      <div class="card-header bg-white section-title">{heading}</div>
      <div class="card-body">
        <form method="post">
          <div class="row g-3">
            <div class="col-md-6">
              <label class="form-label" for="full_name">Full name</label>
              <input class="form-control" id="full_name" name="full_name" required value="{name}">
            </div>
            <div class="col-md-6">
              <label class="form-label" for="job_title">Job title</label>
              <input class="form-control" id="job_title" name="job_title" value="{title}">
            </div>
            <div class="col-md-6">
              <label class="form-label" for="phone">Phone</label>
              <input class="form-control" id="phone" name="phone" value="{phone}">
            </div>
            <div class="col-md-6 d-flex align-items-end gap-4">
              <div class="form-check">
                <input class="form-check-input" type="checkbox" id="on_duty" name="on_duty" {on_duty}>
                <label class="form-check-label" for="on_duty">On duty now</label>
              </div>
              <div class="form-check">
                <input class="form-check-input" type="checkbox" id="available" name="available" {available}>
                <label class="form-check-label" for="available">Available for tasks</label>
              </div>
            </div>
            <div class="col-12">
              <label class="form-label">Skills</label>
              <div class="row g-2">{skill_boxes}</div>
              <div class="form-text">A staff member can only be recommended for a task when they hold its required skill (BR-05).</div>
            </div>
          </div>
          <div class="mt-4 d-flex gap-2">
            <button class="btn btn-primary" type="submit">{submit}</button>
            <a class="btn btn-outline-secondary" href="/supervisor/staff">Cancel</a>
          </div>
        </form>
      </div>
    </div>
  </div>
</div>""".format(
        heading="Edit staff member" if staff else "Add a staff member",
        name=esc(name),
        title=esc(title),
        phone=esc(phone),
        on_duty="checked" if on_duty else "",
        available="checked" if available else "",
        skill_boxes=skill_boxes,
        submit="Save changes" if staff else "Add staff member",
    )


def staff_detail_body(staff, picture, tasks, shift, skills):
    task_items = "".join(
        """
        <li class="list-group-item d-flex justify-content-between align-items-start">
          <div>
            <a class="text-decoration-none" href="/supervisor/tasks/{id}">{title}</a>
            <div class="small">{priority} {status}</div>
          </div>
          <span class="badge bg-light text-dark border">{points} pts</span>
        </li>""".format(
            id=task["id"], title=esc(task["title"]), priority=priority_badge(task),
            status=status_badge(task), points=task["workload_points"],
        )
        for task in tasks
    ) or '<li class="list-group-item small text-body-secondary">No active tasks.</li>'

    return """
<div class="d-flex justify-content-between align-items-start mb-3 flex-wrap gap-2">
  <div>
    <h1 class="h3 mb-1">{name}</h1>
    <p class="text-body-secondary mb-0">{title}{phone}</p>
  </div>
  <div class="d-flex gap-2">
    <a class="btn btn-outline-secondary btn-sm" href="/supervisor/staff">Back to staff</a>
    <a class="btn btn-primary btn-sm" href="/supervisor/staff/{id}/edit">Edit</a>
  </div>
</div>

<div class="row g-4">
  <div class="col-lg-4">
    <div class="card mb-4">
      <div class="card-header bg-white section-title">Availability</div>
      <div class="card-body">
        <p class="mb-2">{duty}</p>
        <dl class="row small mb-0">
          <dt class="col-5">Current shift</dt><dd class="col-7">{shift}</dd>
          <dt class="col-5">Shift started</dt><dd class="col-7">{started}</dd>
          <dt class="col-5">Last break</dt><dd class="col-7">{last_break}</dd>
          <dt class="col-5">Skills</dt><dd class="col-7">{skill_badges}</dd>
        </dl>
        <div class="d-flex gap-2 mt-3">
          <form method="post" action="/supervisor/staff/{id}/toggle">
            <input type="hidden" name="field" value="on_duty">
            <button class="btn btn-sm btn-outline-secondary">{duty_action}</button>
          </form>
          {end_break}
        </div>
      </div>
    </div>
  </div>

  <div class="col-lg-4">
    <div class="card mb-4">
      <div class="card-header bg-white d-flex justify-content-between align-items-center">
        <span class="section-title">Fatigue risk</span>{fatigue_badge}
      </div>
      <div class="card-body">
        {bars}
        <div class="small text-body-secondary mt-3"><i class="bi bi-info-circle"></i> {note}</div>
      </div>
    </div>
  </div>

  <div class="col-lg-4">
    <div class="card">
      <div class="card-header bg-white section-title">Current tasks</div>
      <ul class="list-group list-group-flush">{task_items}</ul>
    </div>
  </div>
</div>""".format(
        name=esc(staff["full_name"]),
        title=esc(staff["job_title"]),
        phone=" &middot; {}".format(esc(staff["phone"])) if staff["phone"] else "",
        id=staff["id"],
        duty=duty_badges(staff),
        shift=(
            '{}<div class="text-body-secondary">{}-{}</div>'.format(
                esc(shift["name"]), fmt(shift["start"]), fmt(shift["end"]))
            if shift else "Not on a shift today"
        ),
        started=fmt(staff["shift_started_at"]) if staff["shift_started_at"] else "-",
        last_break=fmt(staff["last_break_at"]) if staff["last_break_at"] else "Not recorded",
        skill_badges="".join(
            '<span class="badge bg-light text-dark border me-1 mb-1">{}</span>'.format(esc(s["name"]))
            for s in skills
        ) or '<span class="text-body-secondary">None</span>',
        duty_action="Set off duty" if staff["on_duty"] else "Set on duty",
        end_break=(
            '<form method="post" action="/supervisor/staff/{}/end-break">'
            '<button class="btn btn-sm btn-info">End break</button></form>'.format(staff["id"])
            if staff["on_break"] else ""
        ),
        fatigue_badge=fatigue_badge(picture),
        bars=fatigue_bars(picture),
        note=esc(picture["note"]),
        task_items=task_items,
    )


def shifts_body(shifts, staff_members, now, default_date):
    blocks = []
    for shift in shifts:
        running = shift["start"] <= now.strftime("%Y-%m-%d %H:%M:%S") <= shift["end"]
        members = "".join(
            """
            <span class="badge bg-white text-dark border me-2 mb-2 py-2 px-3">
              {name}
              <form method="post" action="/supervisor/shifts/{shift_id}/remove/{staff_id}" class="d-inline">
                <button class="btn btn-sm btn-link text-danger p-0 ms-1" title="Remove from shift">&times;</button>
              </form>
            </span>""".format(
                name=esc(member["full_name"]), shift_id=shift["id"], staff_id=member["id"]
            )
            for member in shift["members"]
        ) or '<span class="small text-body-secondary">Nobody assigned yet.</span>'

        options = "".join(
            '<option value="{id}">{name}{suffix}</option>'.format(
                id=staff["id"], name=esc(staff["full_name"]),
                suffix="" if staff["on_duty"] else " (off duty)",
            )
            for staff in staff_members
        )

        blocks.append(
            """
        <div class="border rounded p-3 mb-3 {running_class}">
          <div class="d-flex justify-content-between align-items-start flex-wrap gap-2">
            <div>
              <div class="fw-semibold">{name} {running_badge}</div>
              <div class="small text-body-secondary">{start} &rarr; {end}</div>
            </div>
            <form method="post" action="/supervisor/shifts/{id}/assign" class="d-flex gap-2">
              <select class="form-select form-select-sm" name="staff_id" required>
                <option value="">Assign staff&hellip;</option>{options}
              </select>
              <button class="btn btn-sm btn-primary text-nowrap">Add</button>
            </form>
          </div>
          <div class="mt-3">{members}</div>
        </div>""".format(
                running_class="border-primary bg-primary-subtle" if running else "",
                name=esc(shift["name"]),
                running_badge='<span class="badge bg-primary ms-1">Running now</span>' if running else "",
                start=fmt(shift["start"], "%a %d %b %H:%M"),
                end=fmt(shift["end"]),
                id=shift["id"],
                options=options,
                members=members,
            )
        )
    shift_blocks = "".join(blocks) or '<p class="text-body-secondary small mb-0">No shifts recorded for today. Create one on the right.</p>'

    on_duty_rows = "".join(
        """
            <tr>
              <td>{name}</td>
              <td class="small">{shift}</td>
              <td>{duty}</td>
            </tr>""".format(
            name=esc(staff["full_name"]),
            shift=esc(staff["shift_name"]) if staff["shift_name"] else "",
            duty=duty_badges(staff),
        )
        for staff in staff_members if staff["on_duty"]
    ) or '<tr><td colspan="3" class="small text-body-secondary">Nobody is on duty.</td></tr>'

    return """
<div class="d-flex justify-content-between align-items-end mb-3 flex-wrap gap-2">
  <div>
    <h1 class="h3 mb-1">Shift management</h1>
    <p class="text-body-secondary small mb-0">Today is {today}. Shifts overlapping today are listed below.</p>
  </div>
</div>

<div class="row g-4">
  <div class="col-xl-8">
    <div class="card">
      <div class="card-header bg-white section-title">Today's shifts</div>
      <div class="card-body">{shift_blocks}</div>
    </div>

    <div class="card mt-4">
      <div class="card-header bg-white section-title">Who is on duty now</div>
      <div class="table-responsive">
        <table class="table table-sm mb-0 align-middle">
          <thead class="table-light"><tr><th>Staff</th><th>Shift</th><th>Status</th></tr></thead>
          <tbody>{on_duty_rows}</tbody>
        </table>
      </div>
    </div>
  </div>

  <div class="col-xl-4">
    <div class="card">
      <div class="card-header bg-white section-title">Create a shift</div>
      <div class="card-body">
        <form method="post" action="/supervisor/shifts">
          <div class="mb-3">
            <label class="form-label" for="name">Shift name</label>
            <input class="form-control" id="name" name="name" placeholder="Evening (15:00-23:00)" required>
          </div>
          <div class="mb-3">
            <label class="form-label" for="start">Start</label>
            <input class="form-control" id="start" name="start" type="datetime-local" value="{date}T15:00" required>
          </div>
          <div class="mb-3">
            <label class="form-label" for="end">End</label>
            <input class="form-control" id="end" name="end" type="datetime-local" value="{date}T23:00" required>
          </div>
          <button class="btn btn-primary w-100">Create shift</button>
        </form>
      </div>
    </div>
  </div>
</div>""".format(
        today=now.strftime("%A %d %B %Y"),
        shift_blocks=shift_blocks,
        on_duty_rows=on_duty_rows,
        date=default_date,
    )


def tasks_body(tasks, counts, active_status, total):
    rows = "".join(
        """
        <tr>
          <td class="text-body-secondary small">{id}</td>
          <td>
            <a class="fw-semibold text-decoration-none" href="/supervisor/tasks/{id}">{title}</a>
            <div class="small text-body-secondary text-truncate" style="max-width: 420px">{description}</div>
          </td>
          <td>{priority}</td>
          <td class="small">{skill}</td>
          <td class="text-center">{points}</td>
          <td>{status}</td>
          <td class="small">{assignee}</td>
          <td class="text-end text-nowrap">{actions}
            <a class="btn btn-sm btn-outline-secondary" href="/supervisor/tasks/{id}">Open</a>
          </td>
        </tr>""".format(
            id=task["id"],
            title=esc(task["title"]),
            description=esc(task["description"] or ""),
            priority=priority_badge(task),
            skill=esc(task["skill_name"]),
            points=task["workload_points"],
            status=status_badge(task),
            assignee=esc(task["assignee"]) if task["assignee"] else "&mdash;",
            actions=(
                '<a class="btn btn-sm btn-outline-primary" href="/supervisor/tasks/{}/recommend">{}</a>'
                .format(task["id"], "Recommend" if task["status"] == "Pending" else "Reassign")
                if task["status"] in ("Pending", "Assigned") else ""
            ),
        )
        for task in tasks
    ) or '<tr><td colspan="8" class="text-body-secondary small">No tasks with this status.</td></tr>'

    tabs = ['<li class="nav-item"><a class="nav-link {c}" href="/supervisor/tasks">All '
            '<span class="badge bg-light text-dark">{n}</span></a></li>'.format(
                c="" if active_status else "active", n=total)]
    for status in ("Pending", "Assigned", "In Progress", "Completed", "Cancelled"):
        tabs.append(
            '<li class="nav-item"><a class="nav-link {c}" href="/supervisor/tasks?status={s}">{s} '
            '<span class="badge bg-light text-dark">{n}</span></a></li>'.format(
                c="active" if active_status == status else "", s=status, n=counts[status]
            )
        )

    return """
<div class="d-flex justify-content-between align-items-end mb-3 flex-wrap gap-2">
  <div>
    <h1 class="h3 mb-1">Task management</h1>
    <p class="text-body-secondary small mb-0">{total} tasks in the department. Every task needs a priority and a required skill (BR-04).</p>
  </div>
  <a class="btn btn-primary" href="/supervisor/tasks/new"><i class="bi bi-plus-lg"></i> New task</a>
</div>

<ul class="nav nav-pills mb-3 gap-1">{tabs}</ul>

<div class="card">
  <div class="table-responsive">
    <table class="table table-hover align-middle mb-0">
      <thead class="table-light">
        <tr><th>#</th><th>Task</th><th>Priority</th><th>Required skill</th>
          <th class="text-center">Points</th><th>Status</th><th>Assigned to</th><th class="text-end">Actions</th></tr>
      </thead>
      <tbody>{rows}</tbody>
    </table>
  </div>
</div>""".format(total=total, tabs="".join(tabs), rows=rows)


def task_form_body(skills, priorities, defaults, values):
    values = values or {}
    title = values.get("title", "")
    description = values.get("description", "")
    options = "".join(
        '<option value="{p}" {sel}>{p} ({d} pts)</option>'.format(
            p=p, d=defaults[p], sel="selected" if values.get("priority") == p else ""
        )
        for p in priorities
    )
    skill_options = "".join(
        '<option value="{id}" {sel}>{name}</option>'.format(
            id=skill["id"], name=esc(skill["name"]),
            sel="selected" if str(values.get("required_skill_id", "")) == str(skill["id"]) else "",
        )
        for skill in skills
    )
    return """
<div class="row justify-content-center">
  <div class="col-xl-8">
    <div class="card">
      <div class="card-header bg-white section-title">Create a task</div>
      <div class="card-body">
        <form method="post" action="/supervisor/tasks/new">
          <div class="mb-3">
            <label class="form-label" for="title">Title</label>
            <input class="form-control" id="title" name="title" required value="{title}">
          </div>
          <div class="mb-3">
            <label class="form-label" for="description">Description</label>
            <textarea class="form-control" id="description" name="description" rows="3">{description}</textarea>
          </div>
          <div class="row g-3">
            <div class="col-md-4">
              <label class="form-label" for="priority">Priority</label>
              <select class="form-select" id="priority" name="priority" required>{options}</select>
            </div>
            <div class="col-md-4">
              <label class="form-label" for="required_skill_id">Required skill</label>
              <select class="form-select" id="required_skill_id" name="required_skill_id" required>
                <option value="">Choose a skill&hellip;</option>{skill_options}
              </select>
            </div>
            <div class="col-md-4">
              <label class="form-label" for="workload_points">Workload points</label>
              <input class="form-control" id="workload_points" name="workload_points" type="number" min="1" max="20" placeholder="Default by priority">
              <div class="form-text">Leave empty to use the priority default (Low 1, Medium 2, High 3, Critical 5).</div>
            </div>
          </div>
          <div class="alert alert-info small mt-4 mb-0">
            The task is created as <strong>Pending</strong>. CareShift never assigns automatically: you review the
            recommendation, then approve, choose another eligible nurse, or reject (BR-08).
          </div>
          <div class="mt-4 d-flex gap-2">
            <button class="btn btn-primary">Create task</button>
            <a class="btn btn-outline-secondary" href="/supervisor/tasks">Cancel</a>
          </div>
        </form>
      </div>
    </div>
  </div>
</div>""".format(title=esc(title), description=esc(description), options=options,
                 skill_options=skill_options)


def task_detail_body(task, history, assignee, statuses):
    history_rows = "".join(
        """
            <tr>
              <td class="small">{when}</td>
              <td>{name}</td>
              <td class="small">{by}</td>
              <td>{state}</td>
            </tr>""".format(
            when=fmt(row["assigned_at"], "%d %b %H:%M"),
            name=esc(row["staff_name"]),
            by=esc(row["assigned_by_name"] or "system"),
            state=('<span class="badge bg-primary">Current</span>' if row["active"]
                   else '<span class="badge bg-light text-dark border">Replaced</span>'),
        )
        for row in history
    ) or '<tr><td colspan="4" class="small text-body-secondary">No assignment has been approved yet.</td></tr>'

    status_options = "".join(
        '<option value="{s}" {sel}>{s}</option>'.format(
            s=status, sel="selected" if status == task["status"] else ""
        )
        for status in statuses
    )

    return """
<div class="d-flex justify-content-between align-items-start mb-3 flex-wrap gap-2">
  <div>
    <h1 class="h3 mb-1">{title}</h1>
    <p class="mb-0">{priority} {status}
      <span class="text-body-secondary small ms-2">Created {created}</span></p>
  </div>
  <div class="d-flex gap-2">
    <a class="btn btn-outline-secondary btn-sm" href="/supervisor/tasks">Back to tasks</a>
    {recommend_button}
  </div>
</div>

<div class="row g-4">
  <div class="col-lg-8">
    <div class="card mb-4">
      <div class="card-header bg-white section-title">Task details</div>
      <div class="card-body">
        <p>{description}</p>
        <dl class="row small mb-0">
          <dt class="col-sm-3">Required skill</dt><dd class="col-sm-9">{skill}</dd>
          <dt class="col-sm-3">Workload points</dt><dd class="col-sm-9">{points}</dd>
          <dt class="col-sm-3">Assigned to</dt><dd class="col-sm-9">{assignee}</dd>
          <dt class="col-sm-3">Last update</dt><dd class="col-sm-9">{updated}</dd>
        </dl>
      </div>
    </div>

    <div class="card">
      <div class="card-header bg-white section-title">Assignment history</div>
      <div class="table-responsive">
        <table class="table table-sm mb-0">
          <thead class="table-light"><tr><th>When</th><th>Staff</th><th>Approved by</th><th>State</th></tr></thead>
          <tbody>{history_rows}</tbody>
        </table>
      </div>
    </div>
  </div>

  <div class="col-lg-4">
    <div class="card">
      <div class="card-header bg-white section-title">Supervisor actions</div>
      <div class="card-body">
        <form method="post" action="/supervisor/tasks/{id}/status">
          <label class="form-label small" for="status">Set task status</label>
          <div class="d-flex gap-2">
            <select class="form-select form-select-sm" id="status" name="status">{status_options}</select>
            <button class="btn btn-sm btn-primary">Update</button>
          </div>
          <div class="form-text">Changing the status recalculates workload and fatigue for the assigned nurse (BR-12).</div>
        </form>
        <hr>
        <p class="small text-body-secondary mb-0">Only supervisors create tasks and approve assignments (BR-03). Staff can move their own tasks to In Progress or Completed (BR-10).</p>
      </div>
    </div>
  </div>
</div>""".format(
        title=esc(task["title"]),
        priority=priority_badge(task),
        status=status_badge(task),
        created=fmt(task["created_at"], "%d %b %Y %H:%M"),
        recommend_button=(
            '<a class="btn btn-primary btn-sm" href="/supervisor/tasks/{}/recommend">'
            '<i class="bi bi-magic"></i> {}</a>'.format(
                task["id"], "Get recommendation" if task["status"] == "Pending"
                else "Reassign with recommendation")
            if task["status"] in ("Pending", "Assigned") else ""
        ),
        description=esc(task["description"] or "No description was recorded for this task."),
        skill=esc(task["skill_name"]),
        points=task["workload_points"],
        assignee=(
            '{} <span class="text-body-secondary">({})</span>'.format(
                esc(assignee["full_name"]), esc(assignee["job_title"]))
            if assignee else
            '<span class="text-body-secondary">Nobody yet &mdash; the task is unassigned.</span>'
        ),
        updated=fmt(task["updated_at"], "%d %b %Y %H:%M"),
        history_rows=history_rows,
        id=task["id"],
        status_options=status_options,
    )


def recommend_body(task, result, skill, note):
    if result["warning"]:
        top_block = """
<div class="alert alert-warning">
  <h2 class="h6 alert-heading"><i class="bi bi-exclamation-triangle"></i> No eligible staff member (BR-09)</h2>
  <p class="mb-0">{warning}</p>
</div>""".format(warning=esc(result["warning"]))
    else:
        top = result["top"]
        reasons = "".join("<li>{}</li>".format(esc(r)) for r in result["reasons"])
        top_block = """
<div class="card mb-4 border-success">
  <div class="card-header bg-white d-flex justify-content-between align-items-center">
    <span class="section-title"><i class="bi bi-star-fill text-warning"></i> Recommended: {name}</span>
    {fatigue}
  </div>
  <div class="card-body">
    <div class="row g-3 mb-3">
      <div class="col-md-3"><div class="small text-body-secondary">Fatigue risk index</div>
        <div class="fs-5 fw-semibold">{index:.0f}/100 <span class="badge bg-{css}">{level}</span></div></div>
      <div class="col-md-3"><div class="small text-body-secondary">Active workload</div>
        <div class="fs-5 fw-semibold">{points} pts</div></div>
      <div class="col-md-3"><div class="small text-body-secondary">Active tasks</div>
        <div class="fs-5 fw-semibold">{tasks}</div></div>
      <div class="col-md-3"><div class="small text-body-secondary">Job title</div>
        <div class="fs-5 fw-semibold">{title}</div></div>
    </div>

    <h2 class="h6">Why this candidate</h2>
    <ul class="reason-list small mb-4">{reasons}</ul>

    <div class="d-flex gap-2 flex-wrap">
      <form method="post" action="/supervisor/tasks/{task_id}/assign">
        <input type="hidden" name="staff_id" value="{staff_id}">
        <button class="btn btn-success"><i class="bi bi-check2-circle"></i> Approve assignment to {name}</button>
      </form>
      <form method="post" action="/supervisor/tasks/{task_id}/reject" class="d-flex gap-2">
        <input class="form-control form-control-sm" name="reason" placeholder="Reason for rejecting">
        <button class="btn btn-outline-danger text-nowrap">Reject recommendation</button>
      </form>
    </div>
    <p class="small text-body-secondary mt-3 mb-0">Nothing is assigned until you approve (BR-08).</p>
  </div>
</div>""".format(
            name=esc(top["staff"]["full_name"]),
            fatigue=fatigue_badge(top["fatigue"]),
            index=top["fatigue"]["index"],
            css=top["fatigue"]["level_css"],
            level=esc(top["fatigue"]["level"]),
            points=top["workload_points"],
            tasks=top["active_task_count"],
            title=esc(top["staff"]["job_title"]),
            reasons=reasons,
            task_id=task["id"],
            staff_id=top["staff"]["id"],
        )

    candidate_rows = "".join(
        """
        <tr class="{row_class}">
          <td>{n}</td>
          <td><span class="fw-semibold">{name}</span><div class="small text-body-secondary">{title}</div></td>
          <td>{fatigue}</td>
          <td class="text-center">{points}</td>
          <td class="text-center">{tasks}</td>
          <td class="small">{skill}</td>
          <td class="text-end">
            <form method="post" action="/supervisor/tasks/{task_id}/assign">
              <input type="hidden" name="staff_id" value="{staff_id}">
              <button class="btn btn-sm btn-outline-primary">Assign</button>
            </form>
          </td>
        </tr>""".format(
            row_class=("table-success" if result["top"] and
                       c["staff"]["id"] == result["top"]["staff"]["id"] else ""),
            n=index,
            name=esc(c["staff"]["full_name"]),
            title=esc(c["staff"]["job_title"]),
            fatigue=fatigue_badge(c["fatigue"]),
            points=c["workload_points"],
            tasks=c["active_task_count"],
            skill=esc(skill["name"]) if skill else "",
            task_id=task["id"],
            staff_id=c["staff"]["id"],
        )
        for index, c in enumerate(result["candidates"], start=1)
    ) or '<tr><td colspan="7" class="small text-body-secondary">No eligible candidates.</td></tr>'

    excluded_rows = "".join(
        """
        <tr>
          <td>{name}</td>
          <td class="small text-body-secondary">{reasons}</td>
          <td class="text-center">{fatigue}</td>
        </tr>""".format(
            name=esc(row["staff"]["full_name"]),
            reasons=esc("; ".join(row["reasons"])),
            fatigue=fatigue_badge(row["fatigue"]),
        )
        for row in result["excluded"]
    ) or '<tr><td colspan="3" class="small text-body-secondary">Every staff member is eligible.</td></tr>'

    return """
<div class="d-flex justify-content-between align-items-start mb-3 flex-wrap gap-2">
  <div>
    <h1 class="h3 mb-1">Recommendation</h1>
    <p class="text-body-secondary mb-0">{title} &middot; {priority} &middot; requires
      <strong>{skill}</strong> &middot; {points} workload points</p>
  </div>
  <a class="btn btn-outline-secondary btn-sm" href="/supervisor/tasks/{id}">Back to task</a>
</div>

{top_block}

<div class="card mb-4">
  <div class="card-header bg-white section-title">Eligible candidates, ranked</div>
  <div class="table-responsive">
    <table class="table table-sm align-middle mb-0">
      <thead class="table-light">
        <tr><th>#</th><th>Staff</th><th>Fatigue risk</th><th class="text-center">Workload pts</th>
          <th class="text-center">Active tasks</th><th>Skill</th><th class="text-end">Choose</th></tr>
      </thead>
      <tbody>{candidate_rows}</tbody>
    </table>
  </div>
</div>

<div class="card">
  <div class="card-header bg-white section-title">Not eligible, and why</div>
  <div class="table-responsive">
    <table class="table table-sm mb-0">
      <thead class="table-light"><tr><th>Staff</th><th>Reason</th><th class="text-center">Fatigue risk</th></tr></thead>
      <tbody>{excluded_rows}</tbody>
    </table>
  </div>
  <div class="card-footer bg-white small text-body-secondary">
    Eligibility: on duty, available, not on a break, holds the required skill, and below {max_tasks} active tasks (BR-05, BR-06). Ranking: lowest fatigue risk, then lowest workload points, then fewest active tasks (BR-07). {note}
  </div>
</div>""".format(
        title=esc(task["title"]),
        priority=priority_badge(task),
        skill=esc(skill["name"]) if skill else "",
        points=task["workload_points"],
        id=task["id"],
        top_block=top_block,
        candidate_rows=candidate_rows,
        excluded_rows=excluded_rows,
        max_tasks=result["max_active_tasks"],
        note=esc(note),
    )


def requests_body(alerts, break_requests, assistance_requests, pending_breaks, pending_assistance):
    alert_items = "".join(
        """
        <li class="list-group-item {unread_class}">
          <div class="d-flex justify-content-between gap-3">
            <div>
              {type_badge} {unread_badge}
              <div class="small mt-1">{message}</div>
              <div class="text-body-secondary" style="font-size:.75rem">{when}</div>
            </div>
            {read_button}
          </div>
        </li>""".format(
            unread_class="" if alert["is_read"] else "bg-warning-subtle",
            type_badge=alert_type_badge(alert["alert_type"]),
            unread_badge=("" if alert["is_read"] else
                          '<span class="badge bg-danger-subtle text-danger-emphasis border '
                          'border-danger-subtle">Unread</span>'),
            message=esc(alert["message"]),
            when=fmt(alert["created_at"], "%d %b %H:%M"),
            read_button=("" if alert["is_read"] else
                         '<form method="post" action="/supervisor/alerts/{}/read">'
                         '<button class="btn btn-sm btn-outline-secondary text-nowrap">Mark read</button>'
                         "</form>".format(alert["id"])),
        )
        for alert in alerts
    ) or '<li class="list-group-item small text-body-secondary">No alerts yet.</li>'

    def request_item(row, kind):
        css = "warning" if row["status"] == "Pending" else (
            "success" if row["status"] == "Approved" else "danger")
        actions = ""
        if row["status"] == "Pending":
            actions = (
                '<div class="text-nowrap">'
                '<form method="post" action="/supervisor/requests/{k}/{id}/approve" class="d-inline">'
                '<button class="btn btn-sm btn-success">Approve</button></form> '
                '<form method="post" action="/supervisor/requests/{k}/{id}/reject" class="d-inline">'
                '<button class="btn btn-sm btn-outline-danger">Reject</button></form></div>'
            ).format(k=kind, id=row["id"])
        return """
        <li class="list-group-item">
          <div class="d-flex justify-content-between gap-2">
            <div>
              <strong class="small">{name}</strong>
              <span class="badge bg-{css}">{status}</span>
              <div class="small text-body-secondary">{reason}</div>
              <div class="text-body-secondary" style="font-size:.75rem">{when}{by}</div>
            </div>
            {actions}
          </div>
        </li>""".format(
            name=esc(row["staff_name"]),
            css=css,
            status=esc(row["status"]),
            reason=esc(row["reason"] or "No reason given"),
            when=fmt(row["created_at"], "%d %b %H:%M"),
            by=" &middot; decided by {}".format(esc(row["decided_by_name"]))
            if row["decided_by_name"] else "",
            actions=actions,
        )

    break_items = "".join(request_item(row, "break") for row in break_requests) or (
        '<li class="list-group-item small text-body-secondary">No break requests.</li>')
    assistance_items = "".join(request_item(row, "assistance") for row in assistance_requests) or (
        '<li class="list-group-item small text-body-secondary">No assistance requests.</li>')

    return """
<div class="d-flex justify-content-between align-items-end mb-3 flex-wrap gap-2">
  <div>
    <h1 class="h3 mb-1">Alerts &amp; requests</h1>
    <p class="text-body-secondary small mb-0">Fatigue alerts, unassigned tasks, break and assistance requests.</p>
  </div>
  <form method="post" action="/supervisor/alerts/read-all">
    <button class="btn btn-sm btn-outline-secondary">Mark all alerts read</button>
  </form>
</div>

<div class="row g-4">
  <div class="col-xl-7">
    <div class="card mb-4">
      <div class="card-header bg-white section-title">System alerts</div>
      <ul class="list-group list-group-flush">{alert_items}</ul>
    </div>
  </div>

  <div class="col-xl-5">
    <div class="card mb-4">
      <div class="card-header bg-white section-title">Break requests <span class="badge bg-secondary">{pb} pending</span></div>
      <ul class="list-group list-group-flush">{break_items}</ul>
      <div class="card-footer bg-white small text-body-secondary">Approving a break marks the nurse on break and never cancels their tasks (BR-11).</div>
    </div>

    <div class="card">
      <div class="card-header bg-white section-title">Assistance requests <span class="badge bg-secondary">{pa} pending</span></div>
      <ul class="list-group list-group-flush">{assistance_items}</ul>
    </div>
  </div>
</div>""".format(alert_items=alert_items, break_items=break_items,
                 assistance_items=assistance_items,
                 pb=len(pending_breaks), pa=len(pending_assistance))
