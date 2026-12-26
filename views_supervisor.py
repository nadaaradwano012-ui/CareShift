"""Supervisor pages, assembled from the design system in ui.py."""

from security import fmt
from services import fatigue, recommendation
from ui import (
    availability_badges,
    badge,
    button,
    card,
    chart_bars,
    donut,
    empty_state,
    esc,
    fatigue_breakdown,
    forecast_chart,
    icon,
    mini_ring,
    page_head,
    priority_badge,
    readiness_badge,
    risk_badge,
    risk_ring,
    stat_card,
    stat_card_ref,
    status_badge,
    table,
    tooltip,
    tooltip_list,
    workload_badge,
)


def _fmt(value, pattern="%H:%M"):
    return fmt(value, pattern) if value else "&mdash;"


def _staff_cell(staff, sub=None):
    sub = sub if sub is not None else staff["job_title"]
    return '<div class="who">{name}</div><div class="sub">{sub}</div>'.format(
        name=esc(staff["full_name"]), sub=esc(sub)
    )


# ---------------------------------------------------------------------------
# dashboard
# ---------------------------------------------------------------------------
def dashboard(stats, rows, pending_breaks, pending_assistance, alerts, now, surge):
    total = max(stats["total"], 1)

    def pct(value):
        return (value / float(total)) * 100.0

    cards = "".join([
        stat_card_ref("Staff on duty", stats["active"], stats["total"], pct(stats["active"]),
                      tone="blue", mode="bar",
                      foot_left="{} available now".format(stats["available"]),
                      foot_right="{} on break".format(stats["on_break"])),
        stat_card_ref("Available now", stats["available"], stats["total"],
                      pct(stats["available"]), tone="green", mode="ring",
                      foot_left="ready for a new task",
                      foot_right="{} at high FRI".format(stats["high_fatigue"])),
        stat_card_ref("On break", stats["on_break"], stats["total"], pct(stats["on_break"]),
                      tone="orange", mode="bar",
                      foot_left="{} break request{} pending".format(
                          stats["pending_breaks"], "" if stats["pending_breaks"] == 1 else "s"),
                      foot_right="approved breaks are not active"),
        stat_card_ref("Off duty", stats["off_duty"], stats["total"], pct(stats["off_duty"]),
                      tone="purple", mode="ring",
                      foot_left="not on a shift",
                      foot_right="of {} staff".format(stats["total"])),
    ])

    max_points = max([picture["workload_points"] for _, picture, _, _ in rows] or [1])
    workload_rows = [
        (staff["full_name"], picture["workload_points"], max(max_points, 1),
         "red" if picture["workload_points"] >= 10 else
         "orange" if picture["workload_points"] >= 5 else "blue")
        for staff, picture, _, _ in sorted(rows, key=lambda r: -r[1]["workload_points"])
    ]

    risk_counts = {"Low": 0, "Moderate": 0, "High": 0}
    for _, picture, _, _ in rows:
        risk_counts[picture["level"]] += 1
    fatigue_chart = donut(
        [("Low risk", risk_counts["Low"], "green"),
         ("Moderate risk", risk_counts["Moderate"], "orange"),
         ("High risk", risk_counts["High"], "red")],
        center_value=str(len(rows)),
        center_label="staff",
    )

    staff_rows = []
    for staff, picture, shift, skills in rows:
        staff_rows.append([
            '<td>{}</td>'.format(_staff_cell(staff)),
            '<td class="sub">{}</td>'.format(esc(shift["name"]) if shift else "&mdash;"),
            "<td>{}</td>".format(availability_badges(staff)),
            '<td class="num">{}</td>'.format(picture["active_task_count"]),
            '<td class="num">{}</td>'.format(picture["workload_points"]),
            '<td class="num">{:.0f}{tip}</td>'.format(picture["index"],
                tip=tooltip(
                    tooltip_list("AI Fatigue Score inputs",
                                 ["{} {}: sub-score {:.0f}/100, weight {:.2f}, "
                                  "contributes {:.1f} points".format(
                                      item["label"], item["value_text"], item["sub_score"],
                                      item["weight"], item["contribution"])
                                  for item in picture["inputs"]],
                                 picture["model_note"]),
                    label="Explain the AI Fatigue Score of {}".format(staff["full_name"]))),
            "<td>{}</td>".format(risk_badge(picture["level"])),
            '<td><div class="row-actions">'
            '<a class="btn btn-secondary btn-sm" href="/supervisor/staff/{id}">View</a>'
            "</div></td>".format(id=staff["id"]),
        ])

    request_items = []
    for row in pending_breaks:
        request_items.append(
            '<div class="list-item"><div class="grow">'
            '<div class="who">{name} &middot; break</div>'
            '<div class="sub">{reason}</div>'
            '<div class="meta">{when} &middot; {minutes} min requested</div></div>'
            '<div class="row-actions" style="flex-wrap:nowrap">'
            '<form method="post" action="/supervisor/breaks/{id}/approve">'
            '<button class="btn btn-success btn-sm">Approve</button></form>'
            '<a class="btn btn-secondary btn-sm" href="/supervisor/breaks">Open</a>'
            "</div></div>".format(
                name=esc(row["staff_name"]), reason=esc(row["reason"] or "No reason given"),
                when=_fmt(row["created_at"], "%d %b %H:%M"), minutes=row["requested_minutes"] or 0,
                id=row["id"],
            )
        )
    for row in pending_assistance:
        request_items.append(
            '<div class="list-item"><div class="grow">'
            '<div class="who">{name} &middot; assistance</div>'
            '<div class="sub">{reason}</div>'
            '<div class="meta">{when}</div></div>'
            '<div class="row-actions">'
            '<a class="btn btn-secondary btn-sm" href="/supervisor/assistance">Open</a>'
            "</div></div>".format(
                name=esc(row["staff_name"]), reason=esc(row["reason"] or "No reason given"),
                when=_fmt(row["created_at"], "%d %b %H:%M"),
            )
        )
    requests_html = "".join(request_items) or empty_state(
        "No pending requests", "Break and assistance requests appear here as staff submit them.",
        "check")

    alert_items = []
    for alert in alerts[:6]:
        alert_items.append(
            '<div class="list-item{unread}"><div class="grow">'
            '<div class="who">{title}</div>'
            '<div class="sub">{message}</div>'
            '<div class="meta">{when}</div></div>'
            '<div class="row-actions"><a class="btn btn-secondary btn-sm" '
            'href="/supervisor/alerts">Open</a></div></div>'.format(
                unread="" if alert["is_read"] else " unread",
                title=esc(alert["alert_type"]),
                message=esc(alert["message"]),
                when=_fmt(alert["created_at"], "%d %b %H:%M"),
            )
        )
    alerts_html = "".join(alert_items) or empty_state(
        "No active alerts", "Operational conditions that need attention will appear here.",
        "bell")

    body = page_head(
        "Department overview",
        "Live workload, estimated fatigue risk and open decisions for the emergency department.",
        button("New task", "/supervisor/tasks/new", "primary", "plus")
        + button("Break management", "/supervisor/breaks", "secondary", "coffee"),
    )
    body += '<div class="grid grid-4" style="margin-bottom:20px">{}</div>'.format(cards)

    # --- Workload & Surge Forecasting (FR-10) ------------------------------
    # Proactive alert first: it is the one thing on this page that asks the
    # supervisor to act before the surge arrives.
    if surge["triggered"]:
        if surge["over_capacity"]:
            headline = "AI Surge Alert &middot; forecast above capacity at {}".format(
                esc(surge["peak"]["label"]))
        else:
            headline = "AI Surge Alert &middot; {:+.0f}% in the next {} hours".format(
                surge["change_pct"], surge["horizon_hours"])
        body += """
    <div class="surge-banner">
      <div class="surge-icon">{icon}</div>
      <div class="grow">
        <strong>{headline}</strong>
        <div class="sub">Peak forecast {peak:.1f} cases/h at {peak_label}, against a capacity of
          {capacity:.1f} cases/h with {on_duty} staff on duty ({change:+.0f}% on the last
          {hours} hours).</div>
        <div class="surge-rec"><strong>Staffing recommendation:</strong> {recommendation}</div>
      </div>
      <div class="row-actions"><a class="btn btn-secondary btn-sm"
        href="/supervisor/alerts">All alerts</a></div>
    </div>""".format(
            icon=icon("alert", 18),
            headline=headline,
            peak=surge["peak"]["value"],
            peak_label=esc(surge["peak"]["label"]),
            capacity=surge["capacity"],
            on_duty=surge["on_duty"],
            change=surge["change_pct"],
            hours=surge["horizon_hours"],
            recommendation=esc(surge["recommendation"]),
        )

    forecast_figures = "".join([
        "<dt>Recorded, last {}h</dt><dd>{:.1f} cases/h</dd>".format(
            surge["horizon_hours"], surge["recent_avg"]),
        "<dt>Forecast, next {}h</dt><dd>{:.1f} cases/h</dd>".format(
            surge["horizon_hours"], surge["forecast_avg"]),
        "<dt>Predicted change</dt><dd>{:+.0f}%</dd>".format(surge["change_pct"]),
        "<dt>Peak hour</dt><dd>{} &middot; {:.1f} cases/h</dd>".format(
            esc(surge["peak"]["label"]), surge["peak"]["value"]),
        "<dt>Capacity now</dt><dd>{:.1f} cases/h ({} on duty)</dd>".format(
            surge["capacity"], surge["on_duty"]),
    ])
    body += '<div style="margin-bottom:20px">{}</div>'.format(card(
        "AI workload & surge forecast",
        '<div class="grid grid-2-1"><div>{chart}</div>'
        '<div><dl class="kv">{figures}</dl>'
        '<div class="help" style="margin-top:12px">{recommendation}</div></div></div>'
        '<div class="help" style="margin-top:12px">{note}</div>'.format(
            chart=forecast_chart(surge["series"], surge["series_max"]),
            figures=forecast_figures,
            recommendation=esc(surge["recommendation"]),
            note=esc(surge["model_note"]),
        ),
        hint="Hourly case volume: blue = recorded, coloured = forecast.",
        actions=badge("Forecast: {}".format(surge["level"]), surge["tone"], dot=True)
        + tooltip(
            tooltip_list(
                "How this forecast is produced",
                ["Hourly case volume = base volume x seasonal hour curve x weekday factor x "
                 "seeded variation.",
                 "Forecast = the same profile evaluated for the next {} hours.".format(
                     surge["horizon_hours"]),
                 "Surge alert when the forecast rises {:.0f}% or more above a meaningful "
                 "volume, or when it goes above capacity ({} on duty x {:.1f} cases/h).".format(
                     surge["threshold_pct"], surge["on_duty"],
                     surge["capacity"] / max(surge["on_duty"], 1)),
                 "Staffing advice = the gap between the peak forecast and capacity."],
                surge["model_note"]),
            label="How this forecast is produced",
        ),
    ))
    body += """
    <div class="grid grid-2-1">
      {workload}
      {fatigue}
    </div>
    <div class="grid grid-2-1" style="margin-top:20px">
      {staff_table}
      <div>
        {requests}
        {alerts}
      </div>
    </div>""".format(
        workload=card(
            "Staff workload overview",
            chart_bars(workload_rows, "No workload yet",
                       "Assign a task and the distribution appears here."),
            hint="Active workload points per staff member (Assigned + In Progress).",
        ),
        fatigue=card(
            "Fatigue risk distribution",
            fatigue_chart
            + '<div class="card-foot" style="padding:14px 0 0;border:0">{}</div>'.format(
                esc(fatigue.DISCLAIMER)),
            hint="FRI bands: 0-39 Low, 40-69 Moderate, 70-100 High.",
        ),
        staff_table=card(
            "Staff overview",
            table(
                ["Staff", "Shift", "Availability", "Tasks", "Points", "FRI", "Risk", ""],
                staff_rows,
                "No staff records", "Add staff to start managing the department.", "users",
            ),
            actions=button("Manage staff", "/supervisor/staff", "secondary", small=True),
        ),
        requests=card("Pending requests", requests_html,
                      actions='<a class="btn btn-secondary btn-sm" href="/supervisor/breaks">All</a>'),
        alerts=card("Active alerts", alerts_html,
                    actions='<a class="btn btn-secondary btn-sm" href="/supervisor/alerts">All</a>'),
    )
    return body


# ---------------------------------------------------------------------------
# staff management
# ---------------------------------------------------------------------------
def staff_list(rows, note):
    body_rows = []
    for staff, picture, shift, skills in rows:
        body_rows.append([
            "<td>{}</td>".format(_staff_cell(staff)),
            '<td>{}</td>'.format(" ".join(
                badge(skill["name"], "grey") for skill in skills) or '<span class="sub">None</span>'),
            '<td class="sub">{}</td>'.format(esc(shift["name"]) if shift else "&mdash;"),
            "<td>{}</td>".format(availability_badges(staff)),
            '<td class="num">{}</td>'.format(picture["active_task_count"]),
            '<td class="num">{}</td>'.format(picture["workload_points"]),
            "<td>{}</td>".format(risk_badge(picture["level"], picture["index"])),
            '<td><div class="row-actions">'
            '<a class="btn btn-secondary btn-sm" href="/supervisor/staff/{id}">View</a>'
            '<a class="btn btn-secondary btn-sm" href="/supervisor/staff/{id}/edit">Edit</a>'
            "</div></td>".format(id=staff["id"]),
        ])
    body = page_head(
        "Staff management",
        "Duty, availability, skills and estimated fatigue risk for every staff member.",
        button("Add staff", "/supervisor/staff/new", "primary", "plus"),
    )
    body += card(
        "All staff",
        table(["Staff", "Skills", "Current shift", "Availability", "Tasks", "Points", "FRI", ""],
              body_rows, "No staff records yet", "Add the first staff member.", "users"),
        footer=note,
    )
    return body


def staff_form(skills, staff, values):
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
        '<label class="check"><input type="checkbox" name="skill_ids" value="{id}" {checked}>'
        "<span>{name}</span></label>".format(
            id=skill["id"], name=esc(skill["name"]),
            checked="checked" if str(skill["id"]) in selected else "",
        )
        for skill in skills
    )

    body = page_head("Edit staff member" if staff else "Add staff member",
                     "Skills decide which tasks a person can be recommended for.")
    body += card("Profile", """
      <form method="post">
        <div class="form-grid">
          <div class="field">
            <label class="lbl" for="full_name">Full name</label>
            <input class="input" id="full_name" name="full_name" required value="{name}">
          </div>
          <div class="field">
            <label class="lbl" for="job_title">Job title</label>
            <input class="input" id="job_title" name="job_title" value="{title}">
          </div>
          <div class="field">
            <label class="lbl" for="phone">Phone</label>
            <input class="input" id="phone" name="phone" value="{phone}">
          </div>
          <div class="field">
            <label class="lbl">Availability</label>
            <div style="display:flex;gap:18px;padding-top:8px">
              <label class="check"><input type="checkbox" name="on_duty" {on_duty}>
                <span>On duty now</span></label>
              <label class="check"><input type="checkbox" name="available" {available}>
                <span>Available for tasks</span></label>
            </div>
          </div>
          <div class="field full">
            <label class="lbl">Skills</label>
            <div class="choice-grid">{skill_boxes}</div>
            <div class="help">A staff member can only be recommended for a task when they hold
              its required skill (BR-05).</div>
          </div>
        </div>
        <div style="display:flex;gap:10px;margin-top:20px">
          <button class="btn btn-primary" type="submit">{submit}</button>
          <a class="btn btn-secondary" href="/supervisor/staff">Cancel</a>
        </div>
      </form>""".format(
        name=esc(name), title=esc(title), phone=esc(phone),
        on_duty="checked" if on_duty else "", available="checked" if available else "",
        skill_boxes=skill_boxes,
        submit="Save changes" if staff else "Add staff member",
    ))
    return body


def staff_detail(staff, picture, tasks, shift, skills, account_active):
    task_rows = [
        [
            '<td><a href="/supervisor/tasks/{id}">{title}</a></td>'.format(
                id=task["id"], title=esc(task["title"])),
            "<td>{}</td>".format(priority_badge(task["priority"])),
            "<td>{}</td>".format(workload_badge(task["workload_level"])),
            "<td>{}</td>".format(status_badge(task["status"])),
        ]
        for task in tasks
    ]

    breakdown = fatigue_breakdown(picture)

    body = page_head(
        staff["full_name"],
        "{} &middot; {} &middot; {}".format(
            staff["job_title"], staff["phone"] or "no phone",
            "account active" if account_active else "account inactive"),
        button("Back to staff", "/supervisor/staff", "secondary", "arrow-left")
        + button("Edit", "/supervisor/staff/{}/edit".format(staff["id"]), "primary"),
    )
    body += """
    <div class="grid grid-1-2">
      <div>
        {summary}
        {fri}
      </div>
      {tasks}
    </div>""".format(
        summary=card("Availability", """
          <div style="margin-bottom:14px">{duty}</div>
          <dl class="kv">
            <dt>Current shift</dt><dd>{shift}</dd>
            <dt>Shift started</dt><dd>{started}</dd>
            <dt>Last break</dt><dd>{last_break}</dd>
            <dt>Skills</dt><dd>{skills}</dd>
          </dl>
          <div style="display:flex;gap:8px;margin-top:16px">
            <form method="post" action="/supervisor/staff/{id}/toggle">
              <input type="hidden" name="field" value="on_duty">
              <button class="btn btn-secondary btn-sm">{duty_action}</button>
            </form>
            <form method="post" action="/supervisor/staff/{id}/toggle">
              <input type="hidden" name="field" value="available">
              <button class="btn btn-secondary btn-sm">{av_action}</button>
            </form>
          </div>""".format(
            duty=availability_badges(staff),
            shift=esc(shift["name"]) if shift else "Not on a shift now",
            started=_fmt(staff["shift_started_at"]),
            last_break=_fmt(staff["last_break_at"]),
            skills=" ".join(badge(s["name"], "grey") for s in skills) or "None",
            id=staff["id"],
            duty_action="Set off duty" if staff["on_duty"] else "Set on duty",
            av_action="Make unavailable" if staff["available"] else "Make available",
        )),
        fri=card(
            fatigue.FRI_LABEL,
            risk_ring(picture["index"], picture["level"])
            + '<div style="margin-top:18px">{}</div>'.format(breakdown)
            + '<div class="help" style="margin-top:14px">{}</div>'.format(
                esc(fatigue.DISCLAIMER)),
            hint="FRI = 0.40H + 0.30B + 0.30W",
        ),
        tasks=card(
            "Current tasks",
            table(["Task", "Priority", "Workload", "Status"], task_rows,
                  "No active tasks", "This staff member has no assigned work.", "tasks"),
        ),
    )
    return body


# ---------------------------------------------------------------------------
# shifts
# ---------------------------------------------------------------------------
def schedule_grid(schedule, now):
    """Week/day schedule grid: time bands down the side, one column per day."""
    header = ['<th class="row-head">Time</th>']
    for day in schedule["days"]:
        label = day["label"] + (" &middot; today" if day["is_today"] else "")
        header.append("<th>{}</th>".format(label))

    rows = []
    for band_index, band in enumerate(schedule["bands"]):
        cells = ['<td class="row-head">{}</td>'.format(band["label"])]
        for day_index, day in enumerate(schedule["days"]):
            shifts = schedule["cells"].get((band_index, day_index), [])
            pills = []
            for shift in shifts:
                pills.append(
                    '<a class="pill pill-{tone}" href="#shift-{id}" title="{name}">'
                    "{short}<span>{count} staff</span></a>".format(
                        tone=band["tone"], id=shift["id"], name=esc(shift["name"]),
                        short=esc(shift["short_name"]), count=shift["staff_count"]))
            if not pills:
                pills.append('<span class="pill pill-grey">No shift</span>')
            cells.append('<td class="{cls}">{content}</td>'.format(
                cls="today" if day["is_today"] else "", content="".join(pills)))
        rows.append("<tr>{}</tr>".format("".join(cells)))

    return """
    <div class="week-wrap">
      <table class="week">
        <thead><tr>{header}</tr></thead>
        <tbody>{rows}</tbody>
      </table>
    </div>""".format(header="".join(header), rows="".join(rows))


def shifts(shifts, staff_members, now, default_date, schedule):
    blocks = []
    for shift in shifts:
        running = shift["start"] <= now.strftime("%Y-%m-%d %H:%M:%S") <= shift["end"]
        members = "".join(
            '<span class="badge badge-grey" style="padding:6px 10px">{name}'
            '<form method="post" action="/supervisor/shifts/{shift_id}/remove/{staff_id}" '
            'style="display:inline;margin-left:6px">'
            '<button class="btn btn-ghost btn-sm" style="padding:0 2px" title="Remove">&times;'
            "</button></form></span> ".format(
                name=esc(member["full_name"]), shift_id=shift["id"], staff_id=member["id"]
            )
            for member in shift["members"]
        ) or '<span class="sub">Nobody assigned yet.</span>'

        options = "".join(
            '<option value="{id}">{name}{suffix}</option>'.format(
                id=staff["id"], name=esc(staff["full_name"]),
                suffix="" if staff["on_duty"] else " (off duty)",
            )
            for staff in staff_members
        )
        blocks.append("""
        <div class="card" id="shift-{id}" style="box-shadow:none;margin-bottom:14px;{style}">
          <div class="card-body">
            <div style="display:flex;justify-content:space-between;gap:14px;flex-wrap:wrap">
              <div>
                <div style="font-weight:600;display:flex;gap:8px;align-items:center">
                  {name} {running_badge}
                </div>
                <div class="sub">{start} &rarr; {end}</div>
              </div>
              <form method="post" action="/supervisor/shifts/{id}/assign"
                    style="display:flex;gap:8px;align-items:start">
                <select class="input" name="staff_id" required style="width:auto">
                  <option value="">Assign staff&hellip;</option>{options}
                </select>
                <button class="btn btn-primary btn-sm">Add</button>
              </form>
            </div>
            <div style="margin-top:14px">{members}</div>
          </div>
        </div>""".format(
            style="border-color:var(--primary);background:var(--primary-light)" if running else "",
            name=esc(shift["name"]),
            running_badge=badge("Running now", "blue", dot=True) if running else "",
            start=fmt(shift["start"], "%a %d %b %H:%M"), end=fmt(shift["end"]),
            id=shift["id"], options=options, members=members,
        ))

    on_duty_rows = [
        ["<td>{}</td>".format(esc(staff["full_name"])),
         '<td class="sub">{}</td>'.format(esc(staff["shift_name"] or "\u2014")),
         "<td>{}</td>".format(availability_badges(staff))]
        for staff in staff_members if staff["on_duty"]
    ]

    toolbar = """
      <div class="toolbar">
        <a class="chip-btn" href="{prev}">&lsaquo; Previous</a>
        <a class="chip-btn" href="{today}">Today</a>
        <span class="chip-btn" style="background:var(--bg)">{range_label}</span>
        <a class="chip-btn" href="{next_url}">Next &rsaquo;</a>
        <span class="spacer"></span>
        <span class="seg">
          <a class="{day_active}" href="{day_url}">Day</a>
          <a class="{week_active}" href="{week_url}">Week</a>
        </span>
      </div>""".format(
        prev=schedule["prev_url"], today=schedule["today_url"], next_url=schedule["next_url"],
        range_label=esc(schedule["label"]),
        day_active="active" if schedule["view"] == "day" else "",
        week_active="active" if schedule["view"] == "week" else "",
        day_url=schedule["day_url"], week_url=schedule["week_url"])

    body = page_head(
        "Shift management",
        "Today is {}. Create shifts, assign staff, and see the period at a glance.".format(
            now.strftime("%A %d %B %Y")),
        button("Create a shift", "#create-shift", "primary", "plus"),
    )
    body += card("Shift schedule", toolbar + schedule_grid(schedule, now))
    body += """
    <div class="grid grid-2-1">
      <div>
        {list_card}
        {duty_card}
      </div>
      {create_card}
    </div>""".format(
        list_card=card("Shifts in this period", "".join(blocks) or empty_state(
            "No shifts in this period", "Create a shift on the right, or move to another week.",
            "calendar")),
        duty_card=card("Who is on duty now",
                       table(["Staff", "Shift", "Status"], on_duty_rows,
                             "Nobody is on duty", "Set a staff member on duty to see them here.",
                             "users")),
        create_card=card("Create a shift", """
          <form method="post" action="/supervisor/shifts" id="create-shift">
            <div class="field" style="margin-bottom:14px">
              <label class="lbl" for="name">Shift name</label>
              <input class="input" id="name" name="name" placeholder="Evening (15:00-23:00)" required>
            </div>
            <div class="field" style="margin-bottom:14px">
              <label class="lbl" for="start">Start</label>
              <input class="input" id="start" name="start" type="datetime-local"
                     value="{date}T15:00" required>
            </div>
            <div class="field" style="margin-bottom:16px">
              <label class="lbl" for="end">End</label>
              <input class="input" id="end" name="end" type="datetime-local"
                     value="{date}T23:00" required>
            </div>
            <button class="btn btn-primary btn-block">Create shift</button>
          </form>""".format(date=default_date)),
    )
    return body


# ---------------------------------------------------------------------------
# tasks
# ---------------------------------------------------------------------------
def tasks(task_rows, counts, active_status, total):
    rows = [
        [
            '<td><a href="/supervisor/tasks/{id}">{title}</a><div class="sub">{desc}</div></td>'.format(
                id=task["id"], title=esc(task["title"]),
                desc=esc((task["description"] or "")[:90])),
            "<td>{}</td>".format(priority_badge(task["priority"])),
            "<td>{}</td>".format(workload_badge(task["workload_level"])),
            '<td class="num">{}</td>'.format(task["workload_points"]),
            '<td class="sub">{}</td>'.format(esc(task["skill_name"])),
            "<td>{}</td>".format(status_badge(task["status"])),
            '<td class="sub">{}</td>'.format(esc(task["assignee"]) if task["assignee"] else "&mdash;"),
            '<td><div class="row-actions">{actions}</div></td>'.format(
                actions=(
                    '<a class="btn btn-primary btn-sm" href="/supervisor/tasks/{}/assign">'
                    "{}</a>".format(task["id"],
                                    "Recommend" if task["status"] == "Pending" else "Reassign")
                    if task["status"] in ("Pending", "Assigned") else
                    '<a class="btn btn-secondary btn-sm" href="/supervisor/tasks/{}">Open</a>'
                    .format(task["id"])
                )),
        ]
        for task in task_rows
    ]

    tabs = ['<a class="tab {c}" href="/supervisor/tasks">All <strong>{n}</strong></a>'.format(
        c="" if active_status else "active", n=total)]
    for status in ("Pending", "Assigned", "In Progress", "Completed", "Cancelled"):
        tabs.append('<a class="tab {c}" href="/supervisor/tasks?status={s}">{s} '
                    "<strong>{n}</strong></a>".format(
                        c="active" if active_status == status else "", s=status,
                        n=counts[status]))

    body = page_head(
        "Task management",
        "{} tasks in the department. Priority is urgency; workload level drives the points.".format(
            total),
        button("New task", "/supervisor/tasks/new", "primary", "plus"),
    )
    body += '<div class="tabs">{}</div>'.format("".join(tabs))
    body += card("Tasks", table(
        ["Task", "Priority", "Workload", "Points", "Required skill", "Status", "Assigned to", ""],
        rows, "No tasks with this status", "Create a task to get started.", "tasks"))
    return body


def task_form(skills, priorities, workload_levels, points_map, values):
    values = values or {}
    priority_options = "".join(
        '<option value="{p}" {sel}>{p}</option>'.format(
            p=p, sel="selected" if values.get("priority") == p else "")
        for p in priorities
    )
    level_options = "".join(
        '<option value="{l}" {sel}>{l} ({pts} points)</option>'.format(
            l=level, pts=points_map[level],
            sel="selected" if values.get("workload_level") == level else "")
        for level in workload_levels
    )
    skill_options = "".join(
        '<option value="{id}" {sel}>{name}</option>'.format(
            id=skill["id"], name=esc(skill["name"]),
            sel="selected" if str(values.get("required_skill_id", "")) == str(skill["id"]) else "")
        for skill in skills
    )
    body = page_head("Create a task", "The task is created as Pending and needs supervisor approval.")
    body += card("Task details", """
      <form method="post" action="/supervisor/tasks/new">
        <div class="form-grid">
          <div class="field full">
            <label class="lbl" for="title">Title</label>
            <input class="input" id="title" name="title" required value="{title}">
          </div>
          <div class="field full">
            <label class="lbl" for="description">Description</label>
            <textarea class="input" id="description" name="description" rows="3">{desc}</textarea>
          </div>
          <div class="field">
            <label class="lbl" for="priority">Priority</label>
            <select class="input" id="priority" name="priority" required>{priority_options}</select>
            <div class="help">Urgency of the task: Low, Medium, High, Critical.</div>
          </div>
          <div class="field">
            <label class="lbl" for="workload_level">Workload level</label>
            <select class="input" id="workload_level" name="workload_level" required>{level_options}</select>
            <div class="help">How much capacity the task consumes. Points: Low 1, Medium 3, High 5.</div>
          </div>
          <div class="field">
            <label class="lbl" for="required_skill_id">Required skill</label>
            <select class="input" id="required_skill_id" name="required_skill_id" required>
              <option value="">Choose a skill&hellip;</option>{skill_options}
            </select>
          </div>
        </div>
        <div class="alert alert-info" style="margin-top:18px">
          Nothing is assigned automatically. You review the ranked recommendation, then confirm
          the assignment (BR-08).
        </div>
        <div style="display:flex;gap:10px">
          <button class="btn btn-primary">Create task</button>
          <a class="btn btn-secondary" href="/supervisor/tasks">Cancel</a>
        </div>
      </form>""".format(
        title=esc(values.get("title", "")), desc=esc(values.get("description", "")),
        priority_options=priority_options, level_options=level_options,
        skill_options=skill_options,
    ))
    return body


def task_detail(task, history, assignee, skill, statuses):
    history_rows = [
        [
            '<td class="sub">{}</td>'.format(fmt(row["assigned_at"], "%d %b %Y %H:%M")),
            "<td>{}</td>".format(esc(row["staff_name"])),
            '<td class="sub">{}</td>'.format(esc(row["assigned_by_name"] or "system")),
            "<td>{}</td>".format(
                badge("Current", "blue") if row["active"] else badge("Replaced", "grey")),
            '<td class="sub">{}</td>'.format(esc(row["override_justification"] or "&mdash;")),
        ]
        for row in history
    ]
    status_options = "".join(
        '<option value="{s}" {sel}>{s}</option>'.format(
            s=status, sel="selected" if status == task["status"] else "")
        for status in statuses
    )
    body = page_head(
        task["title"],
        "Created {}".format(fmt(task["created_at"], "%d %b %Y %H:%M")),
        button("Back to tasks", "/supervisor/tasks", "secondary", "arrow-left")
        + (button("Recommend staff", "/supervisor/tasks/{}/assign".format(task["id"]),
                  "primary", "assign")
           if task["status"] in ("Pending", "Assigned") else ""),
    )
    body += """
    <div class="grid grid-2-1">
      <div>
        {info}
        {history}
      </div>
      {actions}
    </div>""".format(
        info=card("Task details", """
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px">
            {priority}{workload}{status}
          </div>
          <p style="margin-bottom:16px">{description}</p>
          <dl class="kv">
            <dt>Required skill</dt><dd>{skill}</dd>
            <dt>Workload points</dt><dd>{points}</dd>
            <dt>Assigned to</dt><dd>{assignee}</dd>
          </dl>""".format(
            priority=priority_badge(task["priority"]),
            workload=workload_badge(task["workload_level"]),
            status=status_badge(task["status"]),
            description=esc(task["description"] or "No description recorded."),
            skill=esc(skill["name"]) if skill else "&mdash;",
            points=task["workload_points"],
            assignee=esc(assignee["full_name"]) if assignee else
            '<span class="sub">Unassigned</span>',
        )),
        history=card("Assignment history",
                     table(["When", "Staff", "Approved by", "State", "Override justification"],
                           history_rows, "No assignments yet",
                           "Approve a recommendation to create the first one.", "assign")),
        actions=card("Update status", """
          <form method="post" action="/supervisor/tasks/{id}/status">
            <div class="field" style="margin-bottom:14px">
              <label class="lbl" for="status">Task status</label>
              <select class="input" id="status" name="status">{options}</select>
            </div>
            <button class="btn btn-primary btn-block">Update status</button>
          </form>
          <div class="help" style="margin-top:12px">
            A status change recalculates workload and FRI for the assigned nurse (BR-12).
          </div>""".format(id=task["id"], options=status_options)),
    )
    return body


# ---------------------------------------------------------------------------
# assignment (recommendation) page
# ---------------------------------------------------------------------------
def assignment(task, result, skill, confirmation=None, values=None):
    values = values or {}
    selected_id = values.get("staff_id")
    justification = values.get("override_justification", "")

    candidate_cards = []
    for candidate in result["candidates"]:
        staff = candidate["staff"]
        picture = candidate["fatigue"]
        is_top = candidate["rank"] == 1
        reasons = "".join("<li>{}</li>".format(esc(r)) for r in candidate["reasons"])
        candidate_cards.append("""
        <label class="card" style="display:block;cursor:pointer;box-shadow:none;
               {border}">
          <div class="card-body">
            <div style="display:flex;justify-content:space-between;gap:14px;flex-wrap:wrap">
              <div style="display:flex;gap:12px;align-items:start">
                <input type="radio" name="staff_id" value="{id}" {checked}
                       style="margin-top:4px;accent-color:var(--primary)">
                <div>
                  <div style="font-weight:600;display:flex;gap:8px;align-items:center">
                    #{rank} {name}
                    {top_badge}
                  </div>
                  <div class="sub">{title}</div>
                  <ul class="help" style="margin:8px 0 0;padding-left:16px">{reasons}</ul>
                </div>
              </div>
              <div style="display:flex;gap:18px;text-align:center;flex-wrap:wrap">
                <div><div class="sub">FRI</div><div style="font-weight:700">{fri:.0f}</div>
                  {risk}</div>
                <div><div class="sub">Readiness</div>
                  <div style="font-weight:700">{readiness:.0f}%</div>{rtag}</div>
                <div><div class="sub">Workload</div>
                  <div style="font-weight:700">{points} pts</div></div>
                <div><div class="sub">Active tasks</div>
                  <div style="font-weight:700">{tasks}</div></div>
                <div><div class="sub">Shift</div>
                  <div style="font-weight:600;font-size:12px">{shift}</div></div>
              </div>
            </div>
          </div>
        </label>""".format(
            border="border-color:var(--primary)" if is_top else "",
            id=staff["id"],
            checked="checked" if (selected_id and str(selected_id) == str(staff["id"]))
            or (not selected_id and is_top) else "",
            rank=candidate["rank"],
            name=esc(staff["full_name"]),
            top_badge=badge("Recommended", "blue") if is_top else "",
            title=esc(staff["job_title"]),
            reasons=reasons,
            fri=picture["index"],
            risk=risk_badge(picture["level"]),
            readiness=candidate["readiness"],
            rtag=badge(candidate["readiness_band"], candidate["readiness_tone"]),
            points=candidate["workload_points"],
            tasks=candidate["active_task_count"],
            shift=esc(candidate["shift"]["name"]) if candidate["shift"] else "&mdash;",
        ))

    excluded_items = "".join(
        '<div class="list-item"><div class="grow">'
        '<div class="who">{name}</div>'
        '<div class="sub">{reasons}</div></div>'
        '<div class="row-actions">{risk}</div></div>'.format(
            name=esc(row["staff"]["full_name"]),
            reasons=esc("; ".join(row["reasons"])),
            risk=risk_badge(row["fatigue"]["level"]))
        for row in result["excluded"]
    )

    warning = ""
    if result["warning"]:        warning = '<div class="alert alert-danger">{}</div>'.format(esc(result["warning"]))
    elif result["all_high_risk"]:
        warning = (
            '<div class="alert alert-warning"><strong>Every eligible candidate is at high '
            "fatigue risk (FRI &ge; 70).</strong> A supervisor confirmation step is required "
            "before this assignment can be saved.</div>"
        )

    # --- AI Suggestion Card: the recommendation the supervisor is looking at ---
    ai_card = ""
    top = result["top"]
    if top is not None:
        why = "".join("<li>{}</li>".format(esc(line)) for line in result["explanation"])
        ai_card = """
    <div class="ai-card" style="margin-bottom:20px">
      <div class="ai-card-top">
        <div>
          <div class="ai-kicker">{spark} AI Suggestion &middot; Smart Matching &amp; Recommendation</div>
          <div class="ai-name">#{rank} {name} {recommended}{tip}</div>
          <div class="sub">{title} &middot; chosen from {count} eligible candidate{plural}</div>
        </div>
        <div class="ai-figures">
          <div>{ring}<div class="fig-label">Readiness</div>
            <div class="sub">{band} readiness</div></div>
          <div><div class="fig-value">{fri:.0f}</div>
            <div class="fig-label">Fatigue Score</div>{risk}</div>
          <div><div class="fig-value">{points}</div>
            <div class="fig-label">Workload pts</div></div>
          <div><div class="fig-value">{tasks}</div>
            <div class="fig-label">Active tasks</div></div>
        </div>
      </div>
      <div class="ai-why">
        <strong>Why this candidate was chosen</strong>
        <ul>{why}</ul>
        <div class="help" style="margin-top:8px">{note}</div>
      </div>
    </div>""".format(
            spark=icon("activity", 14),
            rank=top["rank"],
            name=esc(top["staff"]["full_name"]),
            recommended=badge("AI recommended", "blue"),
            tip=tooltip(
                tooltip_list("Explainable AI: why this candidate",
                             result["explanation"], recommendation.READINESS_MODEL_NOTE),
                label="Explainable AI: why this candidate was chosen"),
            title=esc(top["staff"]["job_title"]),
            count=len(result["candidates"]),
            plural="" if len(result["candidates"]) == 1 else "s",
            ring=mini_ring(top["readiness"], top["readiness_tone"], "Readiness"),
            band=esc(top["readiness_band"]),
            fri=top["fatigue"]["index"],
            risk=risk_badge(top["fatigue"]["level"]),
            points=top["workload_points"],
            tasks=top["active_task_count"],
            why=why,
            note=esc(recommendation.READINESS_MODEL_NOTE),
        )

    body = page_head(
        "Assign: {}".format(task["title"]),
        "Priority {} &middot; workload {} ({} points) &middot; requires {}".format(
            task["priority"], task["workload_level"], task["workload_points"],
            skill["name"] if skill else "n/a"),
        button("Back to task", "/supervisor/tasks/{}".format(task["id"]),
               "secondary", "arrow-left"),
    )
    body += warning
    body += ai_card

    if confirmation is not None:
        # Second step: explicit confirmation when every candidate is high risk.
        body += card("Confirm high-risk assignment", """
          <p style="margin-bottom:14px">
            <strong>{name}</strong> has an estimated fatigue risk of <strong>{fri:.0f}/100
            ({level})</strong>, and every other eligible candidate is also at high risk.
            Confirm that you want to assign this task anyway.
          </p>
          <form method="post" action="/supervisor/tasks/{task_id}/assign">
            <input type="hidden" name="staff_id" value="{staff_id}">
            <input type="hidden" name="override_justification" value="{justification}">
            <input type="hidden" name="high_risk_confirmed" value="1">
            <div style="display:flex;gap:10px">
              <button class="btn btn-danger">Yes, assign despite high fatigue risk</button>
              <a class="btn btn-secondary" href="/supervisor/tasks/{task_id}/assign">Cancel</a>
            </div>
          </form>""".format(
            name=esc(confirmation["staff"]["full_name"]),
            fri=confirmation["fatigue"]["index"],
            level=esc(confirmation["fatigue"]["level"]),
            task_id=task["id"],
            staff_id=confirmation["staff"]["id"],
            justification=esc(justification),
        ))
        return body

    if result["candidates"]:
        body += """
        <div class="grid grid-2-1">
          <div>
            <form method="post" action="/supervisor/tasks/{task_id}/assign">
              <div style="display:flex;flex-direction:column;gap:14px">{cards}</div>
              <div class="card" style="margin-top:18px">
                <div class="card-body">
                  <div class="field">
                    <label class="lbl" for="override_justification">
                      Override justification (required when you do not pick the top-ranked candidate)
                    </label>
                    <textarea class="input" id="override_justification"
                              name="override_justification" rows="2"
                              placeholder="Why are you choosing someone other than the recommended candidate?">{justification}</textarea>
                  </div>
                  <div style="display:flex;gap:10px;margin-top:14px;flex-wrap:wrap">
                    <button class="btn btn-primary">Confirm assignment</button>
                  </div>
                  <div class="help" style="margin-top:10px">
                    Eligibility is re-checked when you confirm. Nothing is assigned until you do
                    (BR-08).
                  </div>
                </div>
              </div>
            </form>
          </div>
          <div>
            {task_card}
            {breakdown}
            {excluded}
          </div>
        </div>""".format(
            task_id=task["id"],
            cards="".join(candidate_cards),
            justification=esc(justification),
            task_card=card("Task", """
              <dl class="kv">
                <dt>Priority</dt><dd>{priority}</dd>
                <dt>Workload</dt><dd>{workload}</dd>
                <dt>Required skill</dt><dd>{skill}</dd>
                <dt>Description</dt><dd>{description}</dd>
              </dl>""".format(
                priority=priority_badge(task["priority"]),
                workload=workload_badge(task["workload_level"]),
                skill=esc(skill["name"]) if skill else "&mdash;",
                description=esc(task["description"] or "&mdash;"),
            )),
            excluded=card("Not eligible, and why",
                          excluded_items or empty_state("Everyone is eligible", "", "users")),
            breakdown=card(
                "How the AI scored the top candidate",
                fatigue_breakdown(result["top"]["fatigue"]),
                hint="Predictive Fatigue Model inputs for {}.".format(
                    result["top"]["staff"]["full_name"])) if result["top"] else "",
        )
    else:
        body += card("No eligible staff member", """
          <p style="margin-bottom:16px">{message}</p>
          <p class="help">Free up capacity, wait for a break to end, or reschedule the task.
            This condition has been raised as an alert.</p>""".format(
            message=esc(result["warning"] or "")))
    body += '<form method="post" action="/supervisor/tasks/{}/reject" style="margin-top:18px">' \
            '<div class="card"><div class="card-body">' \
            '<div class="field"><label class="lbl" for="reason">Reject the recommendation</label>' \
            '<input class="input" id="reason" name="reason" ' \
            'placeholder="Reason (optional)"></div>' \
            '<button class="btn btn-secondary" style="margin-top:12px">Reject recommendation' \
            "</button></div></div></form>".format(task["id"])
    return body


def assignments_page(pending_tasks, feed):
    pending_rows = [
        ['<td><a href="/supervisor/tasks/{id}/assign">{title}</a></td>'.format(
            id=task["id"], title=esc(task["title"])),
         "<td>{}</td>".format(priority_badge(task["priority"])),
         "<td>{}</td>".format(workload_badge(task["workload_level"])),
         "<td>{}</td>".format(status_badge(task["status"])),
         '<td><div class="row-actions"><a class="btn btn-primary btn-sm" '
         'href="/supervisor/tasks/{}/assign">{}</a></div></td>'.format(
             task["id"], "Recommend" if task["status"] == "Pending" else "Reassign")]
        for task in pending_tasks
    ]
    feed_rows = [
        ['<td class="sub">{}</td>'.format(fmt(row["assigned_at"], "%d %b %H:%M")),
         "<td>{}</td>".format(esc(row["task_title"])),
         "<td>{}</td>".format(esc(row["staff_name"])),
         '<td class="sub">{}</td>'.format(esc(row["assigned_by_name"] or "system")),
         '<td class="sub">{}</td>'.format(
             esc(row["override_justification"] or "&mdash;"))]
        for row in feed
    ]
    body = page_head("Task assignments",
                     "Tasks waiting for a decision, and every assignment already approved.")
    body += card("Waiting for a decision",
                 table(["Task", "Priority", "Workload", "Status", ""], pending_rows,
                       "Nothing waiting", "Every open task already has an owner.", "check"))
    body += card("Recent assignments",
                 table(["When", "Task", "Staff", "Approved by", "Override justification"],
                       feed_rows, "No assignments yet", "", "assign"))
    return body


# ---------------------------------------------------------------------------
# break management
# ---------------------------------------------------------------------------
def breaks_page(groups, counts):
    def rows_for(status):
        rows = []
        for row in groups.get(status, []):
            elapsed = ""
            if row["status"] == "Active" and row["actual_start_at"]:
                from services.breaks import elapsed_minutes

                minutes = elapsed_minutes(row)
                elapsed = "{} min".format(minutes if minutes is not None else 0)
            actions = []
            if row["status"] == "Pending":
                actions.append(
                    '<form method="post" action="/supervisor/breaks/{id}/approve">'
                    '<button class="btn btn-success btn-sm">Approve</button></form>'.format(
                        id=row["id"]))
                actions.append(
                    '<form method="post" action="/supervisor/breaks/{id}/reject">'
                    '<button class="btn btn-secondary btn-sm">Reject</button></form>'.format(
                        id=row["id"]))
            elif row["status"] == "Approved":
                actions.append(
                    '<form method="post" action="/supervisor/breaks/{id}/start">'
                    '<button class="btn btn-primary btn-sm">Start</button></form>'.format(
                        id=row["id"]))
            elif row["status"] == "Active":
                actions.append(
                    '<form method="post" action="/supervisor/breaks/{id}/end">'
                    '<button class="btn btn-primary btn-sm">End</button></form>'.format(
                        id=row["id"]))
            rows.append([
                "<td>{}</td>".format(
                    '<div class="who">{}</div><div class="sub">{}</div>'.format(
                        esc(row["staff_name"]), esc(row["job_title"] or ""))),
                '<td class="sub">{}</td>'.format(fmt(row["created_at"], "%d %b %H:%M")),
                '<td class="num">{} min</td>'.format(row["requested_minutes"] or 0),
                "<td>{}</td>".format(status_badge(row["status"])),
                '<td class="sub">{}</td>'.format(fmt(row["actual_start_at"], "%H:%M")
                                                 if row["actual_start_at"] else "&mdash;"),
                '<td class="sub">{}</td>'.format(fmt(row["actual_end_at"], "%H:%M")
                                                 if row["actual_end_at"] else "&mdash;"),
                '<td class="sub">{}</td>'.format(elapsed or "&mdash;"),
                '<td><div class="row-actions">{}</div></td>'.format("".join(actions)),
            ])
        return rows

    tabs = "".join(
        '<a class="tab {c}" href="/supervisor/breaks?status={s}">{s} <strong>{n}</strong></a>'.format(
            c="", s=status, n=counts[status])
        for status in ("Pending", "Approved", "Active", "Completed", "Rejected")
    )

    body = page_head("Break management",
                     "The full break lifecycle. Approving a request does not change "
                     "availability; the break becomes active when it actually starts.")
    body += '<div class="tabs">{}</div>'.format(tabs)
    for status in ("Pending", "Approved", "Active", "Completed", "Rejected"):
        rows = rows_for(status)
        if not rows and status in ("Completed", "Rejected"):
            continue
        body += card("{} requests".format(status),
                     table(["Staff", "Requested", "Duration", "Status", "Started", "Ended",
                            "Elapsed", ""], rows,
                           "No {} requests".format(status.lower()),
                           "Requests appear here as staff submit them.", "coffee"))
    return body


# ---------------------------------------------------------------------------
# assistance requests
# ---------------------------------------------------------------------------
def assistance_page(requests):
    rows = []
    for row in requests:
        actions = []
        if row["status"] == "Pending":
            actions.append(
                '<form method="post" action="/supervisor/assistance/{id}/review">'
                '<button class="btn btn-secondary btn-sm">Review</button></form>'.format(
                    id=row["id"]))
        if row["status"] in ("Pending", "Under Review"):
            actions.append(
                '<form method="post" action="/supervisor/assistance/{id}/resolve">'
                '<button class="btn btn-success btn-sm">Resolve</button></form>'.format(
                    id=row["id"]))
            actions.append(
                '<form method="post" action="/supervisor/assistance/{id}/reject">'
                '<button class="btn btn-secondary btn-sm">Reject</button></form>'.format(
                    id=row["id"]))
        rows.append([
            '<td><div class="who">{}</div><div class="sub">{}</div></td>'.format(
                esc(row["staff_name"]), fmt(row["created_at"], "%d %b %H:%M")),
            '<td class="sub">{}</td>'.format(esc(row["task_title"] or "&mdash;")),
            '<td class="sub">{}</td>'.format(esc(row["reason"] or "")),
            "<td>{}</td>".format(badge(row["status"],
                                       {"Pending": "orange", "Under Review": "blue",
                                        "Resolved": "green", "Rejected": "grey"}.get(
                                            row["status"], "grey"))),
            '<td class="sub">{}</td>'.format(esc(row["resolution_notes"] or "&mdash;")),
            '<td><div class="row-actions">{}</div></td>'.format("".join(actions)),
        ])
    body = page_head("Assistance requests",
                     "Requests for a second pair of hands, and how each one was resolved.")
    body += card("All requests",
                 table(["Staff", "Related task", "Description", "Status", "Resolution", ""],
                       rows, "No assistance requests",
                       "Staff can request help from their dashboard.", "help"))
    return body


# ---------------------------------------------------------------------------
# alerts and notifications, audit, profile
# ---------------------------------------------------------------------------
def alerts_page(alerts, notifications):
    alert_rows = [
        ['<td>{}</td>'.format(badge(alert["alert_type"], "red" if not alert["is_read"] else "grey")),
         '<td>{}</td>'.format(esc(alert["message"])),
         '<td class="sub">{}</td>'.format(fmt(alert["created_at"], "%d %b %H:%M")),
         '<td><div class="row-actions">' + (
             '<form method="post" action="/supervisor/alerts/{}/read">'
             '<button class="btn btn-secondary btn-sm">Mark read</button></form>'.format(
                 alert["id"]) if not alert["is_read"] else
             '<span class="sub">Read</span>') + "</div></td>"]
        for alert in alerts
    ]
    notification_rows = [
        ['<td><div class="who">{}</div><div class="sub">{}</div></td>'.format(
            esc(row["notification_type"]), esc(row["message"])),
         '<td class="sub">{}</td>'.format(fmt(row["created_at"], "%d %b %H:%M")),
         '<td>{}</td>'.format(badge("Unread", "orange") if not row["is_read"]
                              else '<span class="sub">Read</span>')]
        for row in notifications
    ]
    body = page_head(
        "Alerts & notifications",
        "Alerts are operational conditions the department must act on. Notifications are "
        "messages for one user.",
        '<form method="post" action="/supervisor/alerts/read-all">'
        '<button class="btn btn-secondary">Mark all alerts read</button></form>',
    )
    body += card("Operational alerts",
                 table(["Type", "Message", "When", ""], alert_rows,
                       "No alerts", "The department has no open operational alerts.", "bell"))
    body += card("My notifications",
                 table(["Notification", "When", "State"], notification_rows,
                       "No notifications", "Assignment and decision notices appear here.", "bell"))
    return body


def audit_page(entries):
    rows = [
        ['<td class="sub">{}</td>'.format(fmt(row["created_at"], "%d %b %Y %H:%M:%S")),
         "<td>{}</td>".format(esc(row["actor_name"] or "system")),
         "<td>{}</td>".format(esc(row["action"])),
         '<td class="sub">{}</td>'.format(esc(row["entity_type"] or "&mdash;")),
         '<td class="num">{}</td>'.format(row["entity_id"] if row["entity_id"] else "&mdash;"),
         '<td class="sub">{}</td>'.format(esc(row["detail"] or ""))]
        for row in entries
    ]
    body = page_head("Audit log", "Who did what, to which record, and when. Real actions only.")
    body += card("Audit trail",
                 table(["Timestamp", "User", "Action", "Entity", "ID", "Details"], rows,
                       "No audit entries", "Actions are recorded as they happen.", "audit"))
    return body


def profile_page(user, staff, role_summary):
    info = """
      <dl class="kv">
        <dt>Username</dt><dd>{username}</dd>
        <dt>Role</dt><dd>{role}</dd>
        <dt>Display name</dt><dd>{name}</dd>
        {staff_block}
        <dt>Account</dt><dd>{active}</dd>
      </dl>""".format(
        username=esc(user["username"]),
        role=esc(user["role"]),
        name=esc(user["display_name"]),
        staff_block=(
            "<dt>Staff record</dt><dd>{} &middot; {}</dd>".format(
                esc(staff["full_name"]), esc(staff["job_title"])) if staff else ""),
        active=badge("Active", "green") if user["is_active"] else badge("Inactive", "grey"),
    )
    body = page_head("Profile / settings", role_summary)
    body += """
    <div class="grid grid-2-1">
      {info}
      {password}
    </div>""".format(
        info=card("My account", info),
        password=card("Change password", """
          <form method="post" action="/profile/password">
            <div class="field" style="margin-bottom:14px">
              <label class="lbl" for="current_password">Current password</label>
              <input class="input" id="current_password" name="current_password"
                     type="password" required>
            </div>
            <div class="field" style="margin-bottom:14px">
              <label class="lbl" for="new_password">New password</label>
              <input class="input" id="new_password" name="new_password" type="password"
                     required minlength="6">
            </div>
            <div class="field" style="margin-bottom:16px">
              <label class="lbl" for="confirm_password">Confirm new password</label>
              <input class="input" id="confirm_password" name="confirm_password"
                     type="password" required minlength="6">
            </div>
            <button class="btn btn-primary btn-block">Update password</button>
          </form>"""),
    )
    return body
