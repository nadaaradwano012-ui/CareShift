"""HTML for the staff (nurse) screens (mirrors templates/staff/*)."""

from security import fmt
from views_common import (
    alert_type_badge,
    duty_badges,
    esc,
    fatigue_badge,
    fatigue_bars,
    priority_badge,
    status_badge,
)


def dashboard_body(staff, picture, shift, active_tasks, finished_tasks, notifications,
                   break_requests, assistance_requests, now, note):
    task_rows = "".join(
        """
            <tr>
              <td><a class="text-decoration-none" href="/me/tasks/{id}">{title}</a></td>
              <td>{priority}</td>
              <td>{status}</td>
              <td class="text-center">{points}</td>
              <td>
                <form method="post" action="/me/tasks/{id}/status" class="d-flex gap-2">
                  <select class="form-select form-select-sm" name="status">
                    <option value="In Progress" {sel_progress}>In Progress</option>
                    <option value="Completed" {sel_done}>Completed</option>
                  </select>
                  <button class="btn btn-sm btn-outline-primary text-nowrap">Save</button>
                </form>
              </td>
            </tr>""".format(
            id=task["id"],
            title=esc(task["title"]),
            priority=priority_badge(task),
            status=status_badge(task),
            points=task["workload_points"],
            sel_progress="selected" if task["status"] == "In Progress" else "",
            sel_done="selected" if task["status"] == "Completed" else "",
        )
        for task in active_tasks
    ) or ('<tr><td colspan="5" class="small text-body-secondary">No active tasks. Your supervisor '
          'assigns work through the recommendation page.</td></tr>')

    finished = ""
    if finished_tasks:
        finished = """
      <div class="card-footer bg-white">
        <div class="small text-body-secondary mb-1">Recently finished</div>
        {badges}
      </div>""".format(badges="".join(
            '<span class="badge bg-light text-dark border me-1 mb-1">{} &middot; {}</span>'.format(
                esc(task["title"]), esc(task["status"]))
            for task in finished_tasks
        ))

    request_rows = "".join(
        """
        <li class="list-group-item small d-flex justify-content-between">
          <span><span class="badge bg-info">Break</span> {reason}</span>
          <span class="badge bg-{css}">{status}</span>
        </li>""".format(
            reason=esc(row["reason"] or "No reason given"),
            css="warning" if row["status"] == "Pending" else (
                "success" if row["status"] == "Approved" else "danger"),
            status=esc(row["status"]),
        )
        for row in break_requests
    ) + "".join(
        """
        <li class="list-group-item small d-flex justify-content-between">
          <span><span class="badge bg-secondary">Assistance</span> {reason}</span>
          <span class="badge bg-{css}">{status}</span>
        </li>""".format(
            reason=esc(row["reason"] or "No reason given"),
            css="warning" if row["status"] == "Pending" else (
                "success" if row["status"] == "Approved" else "danger"),
            status=esc(row["status"]),
        )
        for row in assistance_requests
    ) or '<li class="list-group-item small text-body-secondary">You have not submitted any requests.</li>'

    shift_block = (
        '<div class="fs-5 fw-semibold">{name}</div>'
        '<div class="text-body-secondary small">{start} &rarr; {end}</div>'.format(
            name=esc(shift["name"]), start=fmt(shift["start"], "%a %d %b %H:%M"),
            end=fmt(shift["end"]))
        if shift else
        '<p class="mb-0 text-body-secondary small">You have no shift scheduled right now.</p>'
    )

    return """
<div class="d-flex justify-content-between align-items-end mb-3 flex-wrap gap-2">
  <div>
    <h1 class="h3 mb-1">Hello, {first_name}</h1>
    <p class="text-body-secondary small mb-0">{today} &middot; {title}</p>
  </div>
  <div>{duty}</div>
</div>

<div class="row g-4">
  <div class="col-lg-4">
    <div class="card mb-4">
      <div class="card-header bg-white section-title">My shift</div>
      <div class="card-body">
        {shift_block}
        <hr>
        <dl class="row small mb-0">
          <dt class="col-6">Shift started</dt><dd class="col-6">{started}</dd>
          <dt class="col-6">Last break</dt><dd class="col-6">{last_break}</dd>
          <dt class="col-6">Active tasks</dt><dd class="col-6">{task_count}</dd>
          <dt class="col-6">Workload</dt><dd class="col-6">{points} pts</dd>
        </dl>
      </div>
    </div>

    <div class="card mb-4">
      <div class="card-header bg-white d-flex justify-content-between align-items-center">
        <span class="section-title">My fatigue risk</span>{fatigue_badge}
      </div>
      <div class="card-body">
        {bars}
        <div class="small text-body-secondary mt-3"><i class="bi bi-info-circle"></i> {note}</div>
      </div>
    </div>
  </div>

  <div class="col-lg-8">
    <div class="card mb-4">
      <div class="card-header bg-white section-title">My tasks</div>
      <div class="table-responsive">
        <table class="table table-sm align-middle mb-0">
          <thead class="table-light"><tr><th>Task</th><th>Priority</th><th>Status</th>
            <th class="text-center">Pts</th><th style="width: 260px">Update</th></tr></thead>
          <tbody>{task_rows}</tbody>
        </table>
      </div>
      {finished}
    </div>

    <div class="row g-4">
      <div class="col-md-6">
        <div class="card h-100">
          <div class="card-header bg-white section-title">Request a break</div>
          <div class="card-body">
            <form method="post" action="/me/break-request">
              <textarea class="form-control mb-2" name="reason" rows="2" placeholder="Why do you need a break?" required></textarea>
              <button class="btn btn-sm btn-primary">Send break request</button>
            </form>
            <p class="small text-body-secondary mt-2 mb-0">A break request never cancels your tasks (BR-11).</p>
          </div>
        </div>
      </div>
      <div class="col-md-6">
        <div class="card h-100">
          <div class="card-header bg-white section-title">Request assistance</div>
          <div class="card-body">
            <form method="post" action="/me/assistance-request">
              <textarea class="form-control mb-2" name="reason" rows="2" placeholder="What help do you need?" required></textarea>
              <button class="btn btn-sm btn-outline-primary">Send assistance request</button>
            </form>
            <p class="small text-body-secondary mt-2 mb-0">The supervisor sees it in the requests queue.</p>
          </div>
        </div>
      </div>
    </div>

    <div class="card mt-4">
      <div class="card-header bg-white d-flex justify-content-between">
        <span class="section-title">My requests</span>
        <a class="small" href="/me/notifications">Notifications &rarr;</a>
      </div>
      <ul class="list-group list-group-flush">{request_rows}</ul>
    </div>
  </div>
</div>""".format(
        first_name=esc(staff["full_name"].split(" ")[0]),
        today=now.strftime("%A %d %B %Y, %H:%M"),
        title=esc(staff["job_title"]),
        duty=duty_badges(staff),
        shift_block=shift_block,
        started=fmt(staff["shift_started_at"]) if staff["shift_started_at"] else "-",
        last_break=fmt(staff["last_break_at"]) if staff["last_break_at"] else "Not recorded",
        task_count=len(active_tasks),
        points=picture["workload_points"],
        fatigue_badge=fatigue_badge(picture),
        bars=fatigue_bars(picture),
        note=esc(note),
        task_rows=task_rows,
        finished=finished,
        request_rows=request_rows,
    )


def task_detail_body(task, skill, statuses):
    options = "".join(
        '<option value="{s}" {sel}>{s}</option>'.format(
            s=status, sel="selected" if status == task["status"] else "")
        for status in statuses
    )
    return """
<div class="row justify-content-center">
  <div class="col-xl-9">
    <div class="d-flex justify-content-between align-items-start mb-3 flex-wrap gap-2">
      <div>
        <h1 class="h3 mb-1">{title}</h1>
        <p class="mb-0">{priority} {status}
          <span class="text-body-secondary small ms-2">Assigned {assigned}</span></p>
      </div>
      <a class="btn btn-outline-secondary btn-sm" href="/me/dashboard">Back to my dashboard</a>
    </div>

    <div class="card mb-4">
      <div class="card-header bg-white section-title">What needs doing</div>
      <div class="card-body">
        <p class="mb-4">{description}</p>
        <dl class="row small mb-0">
          <dt class="col-sm-3">Required skill</dt><dd class="col-sm-9">{skill}</dd>
          <dt class="col-sm-3">Workload points</dt><dd class="col-sm-9">{points}</dd>
          <dt class="col-sm-3">Priority</dt><dd class="col-sm-9">{priority_text}</dd>
          <dt class="col-sm-3">Status</dt><dd class="col-sm-9">{status_text}</dd>
        </dl>
      </div>
    </div>

    <div class="card">
      <div class="card-header bg-white section-title">Update the status</div>
      <div class="card-body">
        <form method="post" action="/me/tasks/{id}/status" class="d-flex gap-2">
          <select class="form-select" name="status" style="max-width: 240px">{options}</select>
          <button class="btn btn-primary">Update status</button>
        </form>
        <p class="small text-body-secondary mt-2 mb-0">You can only update tasks assigned to you (BR-10). Completing a task removes its points from your workload straight away (BR-12).</p>
      </div>
    </div>
  </div>
</div>""".format(
        title=esc(task["title"]),
        priority=priority_badge(task),
        status=status_badge(task),
        assigned=fmt(task["assigned_at"], "%d %b %H:%M") if task["assigned_at"] else "-",
        description=esc(task["description"] or "No description was recorded."),
        skill=esc(skill["name"]) if skill else "",
        points=task["workload_points"],
        priority_text=esc(task["priority"]),
        status_text=esc(task["status"]),
        id=task["id"],
        options=options,
    )


def notifications_body(staff, notifications):
    items = "".join(
        """
    <li class="list-group-item {unread_class}">
      <div class="d-flex justify-content-between gap-3">
        <div>
          {type_badge}
          <div class="small mt-1">{message}</div>
          <div class="text-body-secondary" style="font-size:.75rem">{when}</div>
        </div>
        {read_button}
      </div>
    </li>""".format(
            unread_class="" if alert["is_read"] else "bg-warning-subtle",
            type_badge=alert_type_badge(alert["alert_type"]),
            message=esc(alert["message"]),
            when=fmt(alert["created_at"], "%d %b %Y %H:%M"),
            read_button=("" if alert["is_read"] else
                         '<form method="post" action="/me/notifications/{}/read">'
                         '<button class="btn btn-sm btn-outline-secondary text-nowrap">Mark read</button>'
                         "</form>".format(alert["id"])),
        )
        for alert in notifications
    ) or '<li class="list-group-item small text-body-secondary">No notifications yet.</li>'

    return """
<div class="d-flex justify-content-between align-items-end mb-3">
  <div>
    <h1 class="h3 mb-1">My notifications</h1>
    <p class="text-body-secondary small mb-0">Assignments, request decisions and fatigue alerts about you.</p>
  </div>
  <a class="btn btn-outline-secondary btn-sm" href="/me/dashboard">Back to dashboard</a>
</div>

<div class="card">
  <ul class="list-group list-group-flush">{items}</ul>
</div>""".format(items=items)
