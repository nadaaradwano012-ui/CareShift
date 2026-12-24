"""HTML helpers and the page shell (mirrors the Flask templates/base.html)."""

import html

from security import fmt


def esc(value):
    if value is None:
        return ""
    return html.escape(str(value))


def badge(text, css):
    return '<span class="badge bg-{}">{}</span>'.format(css, esc(text))


def fatigue_badge(picture):
    return (
        '<span class="badge rounded-pill bg-{css}">{index:.0f}/100 &middot; {level}</span>'
    ).format(css=picture["level_css"], index=picture["index"], level=esc(picture["level"]))


PRIORITY_CSS = {"Low": "secondary", "Medium": "info", "High": "warning", "Critical": "danger"}
STATUS_CSS = {
    "Pending": "secondary",
    "Assigned": "primary",
    "In Progress": "info",
    "Completed": "success",
    "Cancelled": "dark",
}
ALERT_CSS = {
    "Fatigue": "danger",
    "Unassigned Task": "warning",
    "Assignment": "primary",
    "Break Request": "info",
    "Assistance Request": "info",
    "Request Decision": "success",
    "Task Update": "primary",
}


def priority_badge(task):
    return badge(task["priority"], PRIORITY_CSS.get(task["priority"], "secondary"))


def status_badge(task):
    return badge(task["status"], STATUS_CSS.get(task["status"], "secondary"))


def alert_type_badge(alert_type):
    return badge(alert_type, ALERT_CSS.get(alert_type, "secondary"))


def duty_badges(staff):
    parts = []
    if staff["on_duty"]:
        parts.append(
            '<span class="badge bg-success-subtle text-success-emphasis border '
            'border-success-subtle">On duty</span>'
        )
    else:
        parts.append(
            '<span class="badge bg-secondary-subtle text-secondary-emphasis border">Off duty</span>'
        )
    if not staff["available"]:
        parts.append(
            '<span class="badge bg-warning-subtle text-warning-emphasis border '
            'border-warning-subtle">Unavailable</span>'
        )
    if staff["on_break"]:
        parts.append(
            '<span class="badge bg-info-subtle text-info-emphasis border '
            'border-info-subtle">On break</span>'
        )
    return " ".join(parts)


def fatigue_bars(picture):
    rows = [
        ("Working hours ({:.1f}h, weight 40%)".format(picture["working_hours"]),
         picture["working_hours_score"], "primary"),
        ("Since last break ({:.1f}h, weight 30%)".format(picture["hours_since_break"]),
         picture["break_interval_score"], "info"),
        ("Workload ({} pts, weight 30%)".format(picture["workload_points"]),
         picture["workload_score"], "warning"),
    ]
    out = ['<div class="small">']
    for label, score, colour in rows:
        out.append(
            '<div class="d-flex justify-content-between"><span>{label}</span>'
            "<span>{score:.0f}</span></div>".format(label=esc(label), score=score)
        )
        out.append(
            '<div class="progress mb-1" style="height:6px"><div class="progress-bar bg-{c}" '
            'style="width: {w:.0f}%"></div></div>'.format(c=colour, w=score)
        )
    out.append("</div>")
    return "".join(out)


def flash_html(messages):
    if not messages:
        return ""
    out = []
    for category, message in messages:
        out.append(
            '<div class="alert alert-{c} alert-dismissible fade show" role="alert">{m}'
            '<button type="button" class="btn-close" data-bs-dismiss="alert"></button></div>'
            .format(c=esc(category), m=esc(message))
        )
    return "".join(out)


def nav_html(user, active, unread):
    if user is None:
        links = ""
        right = ""
    elif user["role"] == "supervisor":
        items = [
            ("dashboard", "/supervisor/dashboard", "Dashboard"),
            ("staff", "/supervisor/staff", "Staff"),
            ("shifts", "/supervisor/shifts", "Shifts"),
            ("tasks", "/supervisor/tasks", "Tasks"),
            ("requests", "/supervisor/requests", "Alerts &amp; Requests"),
        ]
        links = "".join(
            '<li class="nav-item"><a class="nav-link {cls}" href="{href}">{label}'
            '{badge}</a></li>'.format(
                cls="active" if key == active else "",
                href=href,
                label=label,
                badge=(
                    ' <span class="badge bg-danger ms-1">{}</span>'.format(unread)
                    if key == "requests" and unread else ""
                ),
            )
            for key, href, label in items
        )
        right = (
            '<span class="navbar-text text-white-50 me-3 small">{name} &middot; '
            '<span class="text-uppercase">supervisor</span></span>'
            '<a class="btn btn-sm btn-outline-light" href="/logout">Sign out</a>'
        ).format(name=esc(user["username"]))
    elif user["role"] == "staff":
        links = (
            '<li class="nav-item"><a class="nav-link {d}" href="/me/dashboard">My Dashboard</a></li>'
            '<li class="nav-item"><a class="nav-link {n}" href="/me/notifications">Notifications'
            "{badge}</a></li>"
        ).format(
            d="active" if active == "dashboard" else "",
            n="active" if active == "notifications" else "",
            badge=(
                ' <span class="badge bg-danger ms-1">{}</span>'.format(unread) if unread else ""
            ),
        )
        right = (
            '<span class="navbar-text text-white-50 me-3 small">{name} &middot; '
            '<span class="text-uppercase">staff</span></span>'
            '<a class="btn btn-sm btn-outline-light" href="/logout">Sign out</a>'
        ).format(name=esc(user["display_name"]))
    else:
        links = (
            '<li class="nav-item"><a class="nav-link active" href="/admin/dashboard">'
            "Administration</a></li>"
        )
        right = (
            '<span class="navbar-text text-white-50 me-3 small">{name} &middot; '
            '<span class="text-uppercase">admin</span></span>'
            '<a class="btn btn-sm btn-outline-light" href="/logout">Sign out</a>'
        ).format(name=esc(user["username"]))

    return """
<nav class="navbar navbar-expand-lg navbar-dark careshift-nav">
  <div class="container-fluid px-4">
    <a class="navbar-brand fw-semibold" href="/">
      <i class="bi bi-heart-pulse-fill me-1"></i> CareShift
      <span class="text-white-50 fw-normal small ms-2 d-none d-md-inline">ER staff workload &amp; fatigue management</span>
    </a>
    <div class="collapse navbar-collapse show">
      <ul class="navbar-nav me-auto">{links}</ul>
      {right}
    </div>
  </div>
</nav>""".format(links=links, right=right)


def page(user, title, body, active="", unread=0, flash=None):
    return """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title} &middot; CareShift</title>
  <link href="/static/vendor/bootstrap.min.css" rel="stylesheet">
  <link href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css" rel="stylesheet">
  <link href="/static/careshift.css" rel="stylesheet">
</head>
<body class="bg-body-tertiary">
{nav}
<div class="container-fluid px-4 py-4">
{flash}
{body}
</div>
<footer class="text-center text-body-secondary small py-4">
  CareShift &middot; prototype for an academic Software Engineering project &middot;
  fatigue scores are estimates, not clinical measurements
</footer>
<script src="/static/vendor/bootstrap.bundle.min.js"></script>
</body>
</html>""".format(
        title=esc(title),
        nav=nav_html(user, active, unread),
        flash=flash_html(flash),
        body=body,
    )


def stat_card(label, value, sub, icon, colour):
    return """
  <div class="col-6 col-md-4 col-xl-2">
    <div class="card stat-card h-100">
      <div class="card-body">
        <div class="d-flex justify-content-between">
          <div class="stat-label">{label}</div>
          <i class="bi bi-{icon} text-{colour}"></i>
        </div>
        <div class="stat-value">{value}</div>
        <div class="small text-body-secondary">{sub}</div>
      </div>
    </div>
  </div>""".format(
        label=esc(label), icon=icon, colour=colour, value=esc(value), sub=esc(sub)
    )


def login_page(error_flash=None, username=""):
    return page(
        None,
        "Sign in",
        """
<div class="row justify-content-center align-items-center" style="min-height: 70vh">
  <div class="col-lg-9">
    <div class="card overflow-hidden border-0 shadow-sm">
      <div class="row g-0">
        <div class="col-md-5 login-hero text-white p-4 p-lg-5 d-flex flex-column justify-content-between">
          <div>
            <h1 class="h3 fw-semibold"><i class="bi bi-heart-pulse-fill"></i> CareShift</h1>
            <p class="mt-3 mb-2 text-white-50">Workload and fatigue risk management for emergency department nursing staff.</p>
            <ul class="small text-white-50 ps-3">
              <li>Live workload and fatigue risk index</li>
              <li>Rule-based task recommendations with reasons</li>
              <li>Supervisor approval before any assignment</li>
              <li>Break and assistance requests in one queue</li>
            </ul>
          </div>
          <p class="small text-white-50 mb-0">Prototype for an academic Software Engineering project. Fatigue scores are estimates, not clinical measurements.</p>
        </div>
        <div class="col-md-7 p-4 p-lg-5">
          <h2 class="h4 mb-1">Sign in</h2>
          <p class="text-body-secondary small mb-4">Use one of the demo accounts below.</p>
          <form method="post" action="/login">
            <div class="mb-3">
              <label class="form-label" for="username">Username</label>
              <input class="form-control" id="username" name="username" value="{username}" autocomplete="username" required autofocus>
            </div>
            <div class="mb-4">
              <label class="form-label" for="password">Password</label>
              <input class="form-control" id="password" name="password" type="password" autocomplete="current-password" required>
            </div>
            <button class="btn btn-primary w-100" type="submit">Sign in</button>
          </form>
          <hr class="my-4">
          <p class="small text-body-secondary mb-2">Demo accounts</p>
          <table class="table table-sm table-borderless mb-0">
            <thead><tr class="small text-body-secondary"><th>Role</th><th>Username</th><th>Password</th></tr></thead>
            <tbody class="demo-account">
              <tr><td class="text-body">Supervisor (ER head nurse)</td><td>supervisor</td><td>super123</td></tr>
              <tr><td class="text-body">Nurse (Sara Ahmed)</td><td>nurse1</td><td>nurse123</td></tr>
              <tr><td class="text-body">Nurse (Mona Khaled)</td><td>nurse2</td><td>nurse123</td></tr>
              <tr><td class="text-body">Nurse (Youssef Adel, high fatigue)</td><td>nurse3</td><td>nurse123</td></tr>
              <tr><td class="text-body">Administrator</td><td>admin</td><td>admin123</td></tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</div>""".format(username=esc(username)),
        flash=error_flash,
    )


def error_page(user, code, message, unread=0):
    return page(
        user,
        "Error {}".format(code),
        """
<div class="text-center py-5">
  <h1 class="display-5">{code}</h1>
  <p class="text-body-secondary">{message}</p>
  <a class="btn btn-primary" href="/">Back to my dashboard</a>
</div>""".format(code=code, message=esc(message)),
        unread=unread,
    )
