"""Staff (medical staff) pages."""

from security import fmt
from services import breaks as break_service
from services import fatigue
from ui import (
    availability_badges,
    badge,
    button,
    card,
    empty_state,
    esc,
    metric_row,
    page_head,
    priority_badge,
    progress,
    risk_ring,
    status_badge,
    table,
    workload_badge,
)


def _status_tone(status):
    return {
        "Pending": "orange", "Approved": "blue", "Active": "purple",
        "Completed": "green", "Rejected": "grey", "Resolved": "green",
        "Under Review": "blue",
    }.get(status, "grey")


def dashboard(staff, picture, shift, active_tasks, finished_tasks, notifications,
              break_requests, assistance_requests, active_break, now):
    task_rows = [
        ['<td><a href="/me/tasks/{id}">{title}</a><div class="sub">{skill}</div></td>'.format(
            id=task["id"], title=esc(task["title"]), skill=esc(task["skill_name"] or "")),
         "<td>{}</td>".format(priority_badge(task["priority"])),
         "<td>{}</td>".format(workload_badge(task["workload_level"])),
         "<td>{}</td>".format(status_badge(task["status"])),
         '<td><div class="row-actions">'
         '<form method="post" action="/me/tasks/{id}/status" style="display:flex;gap:6px">'
         '<select class="input" name="status" style="width:auto;padding:6px 8px">'
         '<option value="In Progress"{p}>In Progress</option>'
         '<option value="Completed"{c}>Completed</option></select>'
         '<button class="btn btn-primary btn-sm">Save</button></form></div></td>'.format(
             id=task["id"],
             p=" selected" if task["status"] == "In Progress" else "",
             c=" selected" if task["status"] == "Completed" else "")]
        for task in active_tasks
    ]

    if active_break:
        minutes = break_service.elapsed_minutes(active_break)
        break_panel = """
          <div class="alert alert-info" style="margin-bottom:14px">
            You are on a break since {start} ({minutes} min).
          </div>
          <form method="post" action="/me/breaks/{id}/end">
            <button class="btn btn-primary btn-block">End my break</button>
          </form>""".format(
            start=fmt(active_break["actual_start_at"], "%H:%M"),
            minutes=minutes if minutes is not None else 0,
            id=active_break["id"])
    else:
        approved = [r for r in break_requests if r["status"] == "Approved"]
        pending = [r for r in break_requests if r["status"] == "Pending"]
        if approved:
            break_panel = """
              <div class="alert alert-success" style="margin-bottom:14px">
                Your break was approved. Start it when the department allows.
              </div>
              <form method="post" action="/me/breaks/{id}/start">
                <button class="btn btn-primary btn-block">Start my break</button>
              </form>""".format(id=approved[0]["id"])
        elif pending:
            break_panel = ('<div class="alert alert-warning">Your break request is waiting for '
                           "the supervisor.</div>")
        else:
            break_panel = """
              <form method="post" action="/me/breaks/request">
                <div class="field" style="margin-bottom:12px">
                  <label class="lbl" for="reason">Reason</label>
                  <input class="input" id="reason" name="reason" placeholder="Why do you need a break?" required>
                </div>
                <div class="field" style="margin-bottom:14px">
                  <label class="lbl" for="minutes">Duration (minutes)</label>
                  <input class="input" id="minutes" name="minutes" type="number" min="5" max="60"
                         value="15" required>
                </div>
                <button class="btn btn-primary btn-block">Request a break</button>
              </form>"""

    notification_items = "".join(
        '<div class="list-item{unread}"><div class="grow">'
        '<div class="who">{type}</div><div class="sub">{message}</div>'
        '<div class="meta">{when}</div></div></div>'.format(
            unread="" if row["is_read"] else " unread",
            type=esc(row["notification_type"]), message=esc(row["message"]),
            when=fmt(row["created_at"], "%d %b %H:%M"))
        for row in notifications[:5]
    ) or empty_state("No notifications", "Assignments and decisions appear here.", "bell")

    body = page_head(
        "Hello, {}".format(staff["full_name"].split(" ")[0]),
        "{} &middot; {}".format(now.strftime("%A %d %B %Y, %H:%M"), staff["job_title"]),
        availability_badges(staff),
    )
    body += """
    <div class="grid grid-2-1">
      <div>
        {tasks}
        {requests}
      </div>
      <div>
        {shift}
        {fri}
        {break_card}
        {notifications}
      </div>
    </div>""".format(
        tasks=card("My tasks", table(
            ["Task", "Priority", "Workload", "Status", "Update"], task_rows,
            "No active tasks", "Your supervisor assigns work through the recommendation page.",
            "tasks"),
            actions=button("All my tasks", "/me/tasks", "secondary", small=True)),
        requests=card("My requests", table(
            ["Type", "Reason", "Status", "When"],
        [["<td>{}</td>".format(esc(row["request_type"])),
              '<td class="sub">{}</td>'.format(esc(row["reason"] or "")),
              "<td>{}</td>".format(badge(row["status"], _status_tone(row["status"]))),
              '<td class="sub">{}</td>'.format(fmt(row["created_at"], "%d %b %H:%M"))]
             for row in list(break_requests)[:4] + list(assistance_requests)[:4]],
            "No requests yet", "Request a break or assistance from the panels here.", "help")),
        shift=card("My shift", """
          <div style="font-weight:600;font-size:15px">{shift_name}</div>
          <div class="sub">{shift_time}</div>
          <div style="margin-top:14px">{duty}</div>
          <dl class="kv" style="margin-top:14px">
            <dt>Shift started</dt><dd>{start}</dd>
            <dt>Last break</dt><dd>{last_break}</dd>
            <dt>Active tasks</dt><dd>{tasks}</dd>
            <dt>Workload</dt><dd>{points} points</dd>
          </dl>""".format(
            shift_name=esc(shift["name"]) if shift else "No shift right now",
            shift_time=("{} &rarr; {}".format(fmt(shift["start"], "%a %d %b %H:%M"),
                                              fmt(shift["end"])) if shift else ""),
            duty=availability_badges(staff),
            start=fmt(staff["shift_started_at"]) if staff["shift_started_at"] else "&mdash;",
            last_break=fmt(staff["last_break_at"]) if staff["last_break_at"] else "&mdash;",
            tasks=len(active_tasks), points=picture["workload_points"])),
        fri=card(
            fatigue.FRI_LABEL,
            risk_ring(picture["index"], picture["level"])
            + '<div style="margin-top:16px">'
            + metric_row("Working hours", "{:.0f}".format(picture["working_hours_score"]),
                         progress(picture["working_hours_score"], 100, "blue"))
            + metric_row("Break delay", "{:.0f}".format(picture["break_interval_score"]),
                         progress(picture["break_interval_score"], 100, "orange"))
            + metric_row("Workload", "{:.0f}".format(picture["workload_score"]),
                         progress(picture["workload_score"], 100, "purple"))
            + "</div>"
            + '<div class="help" style="margin-top:12px">{}</div>'.format(
                esc(fatigue.DISCLAIMER)),
            hint="FRI = 0.40H + 0.30B + 0.30W"),
        break_card=card("My break", break_panel,
                        actions='<a class="btn btn-secondary btn-sm" '
                                'href="/me/breaks">All</a>'),
        notifications=card("Notifications", notification_items,
                           actions='<a class="btn btn-secondary btn-sm" '
                                   'href="/me/notifications">All</a>'),
    )
    return body


def tasks_page(staff, tasks):
    rows = [
        ['<td><a href="/me/tasks/{id}">{title}</a><div class="sub">{desc}</div></td>'.format(
            id=task["id"], title=esc(task["title"]),
            desc=esc((task["description"] or "")[:80])),
         "<td>{}</td>".format(priority_badge(task["priority"])),
         "<td>{}</td>".format(workload_badge(task["workload_level"])),
         "<td>{}</td>".format(status_badge(task["status"])),
         '<td class="sub">{}</td>'.format(fmt(task["assigned_at"], "%d %b %H:%M")
                                          if task["assigned_at"] else "&mdash;")]
        for task in tasks
    ]
    body = page_head("My tasks", "Work assigned to you, newest first.")
    body += card("All my tasks",
                 table(["Task", "Priority", "Workload", "Status", "Assigned"], rows,
                       "No tasks yet", "Tasks assigned by your supervisor appear here.", "tasks"))
    return body


def task_detail(task, skill, statuses, assignment):
    options = "".join(
        '<option value="{s}" {sel}>{s}</option>'.format(
            s=status, sel="selected" if status == task["status"] else "")
        for status in statuses
    )
    override = ""
    if assignment and assignment["override_justification"]:
        override = ('<div class="alert alert-info" style="margin-top:14px">'
                    "Assigned by supervisor override: {}</div>").format(
            esc(assignment["override_justification"]))
    body = page_head(
        task["title"],
        "Assigned {}".format(fmt(assignment["assigned_at"], "%d %b %Y %H:%M")
                              if assignment else "&mdash;"),
        button("Back to my tasks", "/me/tasks", "secondary", "arrow-left"),
    )
    body += """
    <div class="grid grid-2-1">
      <div>
        {details}
      </div>
      {update}
    </div>""".format(
        details=card("What needs doing", """
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px">
            {priority}{workload}{status}
          </div>
          <p>{description}</p>
          <dl class="kv" style="margin-top:16px">
            <dt>Required skill</dt><dd>{skill}</dd>
            <dt>Workload points</dt><dd>{points}</dd>
          </dl>
          {override}""".format(
            priority=priority_badge(task["priority"]),
            workload=workload_badge(task["workload_level"]),
            status=status_badge(task["status"]),
            description=esc(task["description"] or "No description recorded."),
            skill=esc(skill["name"]) if skill else "&mdash;",
            points=task["workload_points"],
            override=override,
        )),
        update=card("Update status", """
          <form method="post" action="/me/tasks/{id}/status">
            <div class="field" style="margin-bottom:14px">
              <label class="lbl" for="status">Status</label>
              <select class="input" id="status" name="status">{options}</select>
            </div>
            <button class="btn btn-primary btn-block">Update status</button>
          </form>
          <div class="help" style="margin-top:12px">
            You can only update tasks assigned to you (BR-10). Completing a task removes its
            points from your workload immediately (BR-12).
          </div>""".format(id=task["id"], options=options)),
    )
    return body


def breaks_page(staff, requests, active_break, approved):
    rows = []
    for row in requests:
        actions = ""
        if row["status"] == "Approved":
            actions = ('<form method="post" action="/me/breaks/{}/start">'
                       '<button class="btn btn-primary btn-sm">Start</button></form>'.format(
                           row["id"]))
        elif row["status"] == "Active":
            actions = ('<form method="post" action="/me/breaks/{}/end">'
                       '<button class="btn btn-primary btn-sm">End</button></form>'.format(
                           row["id"]))
        rows.append([
            '<td class="sub">{}</td>'.format(fmt(row["created_at"], "%d %b %H:%M")),
            '<td class="num">{} min</td>'.format(row["requested_minutes"] or 0),
            "<td>{}</td>".format(badge(row["status"], _status_tone(row["status"]))),
            '<td class="sub">{}</td>'.format(fmt(row["actual_start_at"], "%H:%M")
                                             if row["actual_start_at"] else "&mdash;"),
            '<td class="sub">{}</td>'.format(fmt(row["actual_end_at"], "%H:%M")
                                             if row["actual_end_at"] else "&mdash;"),
            '<td class="sub">{}</td>'.format(esc(row["reason"] or "")),
            '<td><div class="row-actions">{}</div></td>'.format(actions),
        ])

    if active_break:
        minutes = break_service.elapsed_minutes(active_break)
        panel = ('<div class="alert alert-info">You are on a break since {} ({} min).</div>'
                 '<form method="post" action="/me/breaks/{}/end">'
                 '<button class="btn btn-primary btn-block">End my break</button></form>').format(
            fmt(active_break["actual_start_at"], "%H:%M"), minutes or 0, active_break["id"])
    elif approved:
        panel = ('<div class="alert alert-success">Your break was approved. Start it when the '
                 "department allows.</div>"
                 '<form method="post" action="/me/breaks/{}/start">'
                 '<button class="btn btn-primary btn-block">Start my break</button></form>').format(
            approved[0]["id"])
    else:
        panel = """
          <form method="post" action="/me/breaks/request">
            <div class="field" style="margin-bottom:12px">
              <label class="lbl" for="reason">Reason</label>
              <input class="input" id="reason" name="reason" placeholder="Why do you need a break?" required>
            </div>
            <div class="field" style="margin-bottom:14px">
              <label class="lbl" for="minutes">Duration (minutes)</label>
              <input class="input" id="minutes" name="minutes" type="number" min="5" max="60"
                     value="15" required>
            </div>
            <button class="btn btn-primary btn-block">Request a break</button>
          </form>
          <div class="help" style="margin-top:10px">
            Approving a request does not change your availability. Your break starts when you
            start it (BR-11).
          </div>"""

    body = page_head("My breaks", "Request a break, start it, and end it when you are back.")
    body += """
    <div class="grid grid-2-1">
      {list}
      {panel}
    </div>""".format(
        list=card("Break history",
                  table(["Requested", "Duration", "Status", "Started", "Ended", "Reason", ""],
                        rows, "No breaks yet", "Request your first break on the right.", "coffee")),
        panel=card("Request or manage a break", panel),
    )
    return body


def assistance_page(staff, requests, task_options):
    rows = [
        ['<td class="sub">{}</td>'.format(fmt(row["created_at"], "%d %b %H:%M")),
         '<td class="sub">{}</td>'.format(esc(row["task_title"] or "&mdash;")),
         '<td class="sub">{}</td>'.format(esc(row["reason"] or "")),
         "<td>{}</td>".format(badge(row["status"], _status_tone(row["status"]))),
         '<td class="sub">{}</td>'.format(esc(row["resolution_notes"] or "&mdash;"))]
        for row in requests
    ]
    options = "".join(
        '<option value="{id}">{title}</option>'.format(id=task["id"], title=esc(task["title"]))
        for task in task_options
    )
    body = page_head("Request assistance",
                     "Ask the supervisor for a second pair of hands.")
    body += """
    <div class="grid grid-2-1">
      {list}
      {form}
    </div>""".format(
        list=card("My assistance requests",
                  table(["Requested", "Related task", "Description", "Status", "Resolution"],
                        rows, "No assistance requests", "Your requests appear here.", "help")),
        form=card("New request", """
          <form method="post" action="/me/assistance">
            <div class="field" style="margin-bottom:12px">
              <label class="lbl" for="task_id">Related task (optional)</label>
              <select class="input" id="task_id" name="task_id">
                <option value="">No specific task</option>{options}
              </select>
            </div>
            <div class="field" style="margin-bottom:14px">
              <label class="lbl" for="reason">What help do you need?</label>
              <textarea class="input" id="reason" name="reason" rows="3" required></textarea>
            </div>
            <button class="btn btn-primary btn-block">Send request</button>
          </form>""".format(options=options)),
    )
    return body


def notifications_page(staff, notifications):
    rows = [
        ['<td><div class="who">{}</div><div class="sub">{}</div></td>'.format(
            esc(row["notification_type"]), esc(row["message"])),
         '<td class="sub">{}</td>'.format(fmt(row["created_at"], "%d %b %Y %H:%M")),
         '<td>{}</td>'.format(badge("Unread", "orange") if not row["is_read"]
                              else '<span class="sub">Read</span>'),
         '<td><div class="row-actions">' + (
             '<form method="post" action="/me/notifications/{}/read">'
             '<button class="btn btn-secondary btn-sm">Mark read</button></form>'.format(
                 row["id"]) if not row["is_read"] else "") + "</div></td>"]
        for row in notifications
    ]
    body = page_head("Notifications", "Assignment, task and request notices for you.")
    body += card("All notifications",
                 table(["Notification", "When", "State", ""], rows,
                       "No notifications", "You will be notified when work is assigned to you.",
                       "bell"))
    return body
