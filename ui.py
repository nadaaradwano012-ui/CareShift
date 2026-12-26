"""CareShift design system: layout and reusable components (standard library only).

Every page is assembled from these pieces, so styling lives in exactly two
places: static/app.css (tokens and rules) and this module (markup).
"""

import html

from security import fmt

# ---------------------------------------------------------------------------
# icons (inline SVG, no icon font, no CDN)
# ---------------------------------------------------------------------------
ICONS = {
    "dashboard": '<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/>'
                 '<rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>',
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/>'
             '<path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "calendar": '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
    "tasks": '<path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>',
    "assign": '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M20 4L8.12 15.88"/>'
              '<path d="M14.47 14.48L20 20"/><path d="M8.12 8.12L12 12"/>',
    "coffee": '<path d="M18 8h1a4 4 0 0 1 0 8h-1"/><path d="M2 8h16v9a4 4 0 0 1-4 4H6a4 4 0 0 1-4-4z"/>'
              '<path d="M6 1v3M10 1v3M14 1v3"/>',
    "help": '<circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><path d="M12 17h.01"/>',
    "bell": '<path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>',
    "activity": '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    "audit": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>'
             '<path d="M14 2v6h6"/><path d="M9 13h6M9 17h4"/>',
    "user": '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
    "logout": '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="M16 17l5-5-5-5"/>'
              '<path d="M21 12H9"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "check": '<path d="M20 6L9 17l-5-5"/>',
    "x": '<path d="M18 6L6 18M6 6l12 12"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    "alert": '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>'
             '<path d="M12 9v4M12 17h.01"/>',
    "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    "layers": '<path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/>',
    "menu": '<path d="M3 12h18M3 6h18M3 18h18"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.35-4.35"/>',
    "arrow-left": '<path d="M19 12H5"/><path d="M12 19l-7-7 7-7"/>',
    "heart": '<path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 1 0-7.78 7.78L12 21.23l8.84-8.84a5.5 5.5 0 0 0 0-7.78z"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.6 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.6 1.65 1.65 0 0 0 10 3.09V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9v0a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
}


def icon(name, size=18, cls=""):
    path = ICONS.get(name, ICONS["dashboard"])
    return (
        '<svg class="{cls}" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" '
        'aria-hidden="true">{path}</svg>'
    ).format(cls=cls, size=size, path=path)


def esc(value):
    if value is None:
        return ""
    return html.escape(str(value))


# ---------------------------------------------------------------------------
# badges
# ---------------------------------------------------------------------------
def badge(text, tone="grey", dot=False):
    marker = '<span class="dot-sm"></span>' if dot else ""
    return '<span class="badge badge-{tone}">{marker}{text}</span>'.format(
        tone=tone, marker=marker, text=esc(text)
    )


TASK_STATUS_TONE = {
    "Pending": "grey",
    "Assigned": "blue",
    "In Progress": "purple",
    "Completed": "green",
    "Cancelled": "grey",
}
PRIORITY_TONE = {"Low": "grey", "Medium": "blue", "High": "orange", "Critical": "red"}
WORKLOAD_TONE = {"Low": "green", "Medium": "orange", "High": "red"}
RISK_TONE = {"Low": "green", "Moderate": "orange", "High": "red"}


def status_badge(status):
    return badge(status, TASK_STATUS_TONE.get(status, "grey"), dot=True)


def priority_badge(priority):
    return badge(priority, PRIORITY_TONE.get(priority, "grey"))


def workload_badge(level):
    return badge("{} workload".format(level), WORKLOAD_TONE.get(level, "grey"))


def risk_badge(level, index=None):
    text = level if index is None else "{:.0f} &middot; {}".format(index, level)
    return badge(text, RISK_TONE.get(level, "grey"), dot=True)


def availability_badges(staff):
    parts = []
    if staff["on_duty"]:
        parts.append(badge("On duty", "green", dot=True))
    else:
        parts.append(badge("Off duty", "grey", dot=True))
    if staff["on_break"]:
        parts.append(badge("On break", "orange", dot=True))
    elif staff["on_duty"] and not staff["available"]:
        parts.append(badge("Unavailable", "red", dot=True))
    elif staff["on_duty"]:
        parts.append(badge("Available", "blue", dot=True))
    return " ".join(parts)


# ---------------------------------------------------------------------------
# primitives
# ---------------------------------------------------------------------------
def button(label, href=None, variant="primary", icon_name=None, small=False, attrs=""):
    classes = "btn btn-{variant}{small}".format(
        variant=variant, small=" btn-sm" if small else ""
    )
    glyph = icon(icon_name, 16) if icon_name else ""
    if href:
        return '<a class="{cls}" href="{href}" {attrs}>{glyph}{label}</a>'.format(
            cls=classes, href=href, glyph=glyph, label=esc(label), attrs=attrs
        )
    return '<button class="{cls}" {attrs}>{glyph}{label}</button>'.format(
        cls=classes, glyph=glyph, label=esc(label), attrs=attrs
    )


def stat_card(label, value, sub, icon_name, tone="blue"):
    return """
    <div class="stat">
      <div class="stat-top">
        <div class="stat-icon ico-{tone}">{icon}</div>
      </div>
      <div class="stat-value">{value}</div>
      <div class="stat-label">{label}</div>
      <div class="stat-sub">{sub}</div>
    </div>""".format(
        tone=tone, icon=icon(icon_name), value=esc(value), label=esc(label), sub=esc(sub)
    )


def mini_ring(percent, tone="blue", label=""):
    pct = max(0.0, min(100.0, percent))
    circumference = 2 * 3.141592653589793 * 16
    colour = _tone_colour(tone)
    return (
        '<svg class="ring-sm" viewBox="0 0 46 46" role="img" aria-label="{label} {pct:.0f}%">'
        '<circle cx="23" cy="23" r="16" fill="none" stroke="#EEF2F6" stroke-width="6"></circle>'
        '<circle cx="23" cy="23" r="16" fill="none" stroke="{colour}" stroke-width="6" '
        'stroke-linecap="round" stroke-dasharray="{dash:.1f} {rest:.1f}" '
        'transform="rotate(-90 23 23)"></circle>'
        '<text x="23" y="27" text-anchor="middle" font-size="10" font-weight="700" '
        'fill="#1E293B">{pct:.0f}%</text></svg>'
    ).format(label=esc(label), pct=pct, colour=colour,
             dash=circumference * pct / 100.0, rest=circumference * (1 - pct / 100.0))


def stat_card_ref(label, value, total, percent, tone="blue", mode="bar",
                  foot_left="", foot_right="", delta="", delta_tone="flat"):
    """Stat card in the reference layout: label, delta, value/total + %, indicator."""
    indicator = (
        mini_ring(percent, tone, label) if mode == "ring"
        else progress(percent, 100, tone)
    )
    percent_html = "" if mode == "ring" else '<div class="stat-pct2">{:.0f}%</div>'.format(percent)
    return """
    <div class="stat-card2">
      <div class="stat-head2">
        <div class="stat-name2">{label}</div>
        {delta}
      </div>
      <div class="stat-figure2">
        <div class="stat-big">{value}</div>
        <div class="stat-total2">/{total}</div>
        {percent_html}
      </div>
      <div>{indicator}</div>
      <div class="stat-foot2"><span>{left}</span><span>{right}</span></div>
    </div>""".format(
        label=esc(label),
        delta=('<div class="stat-delta {t}">{d}</div>'.format(t=delta_tone, d=esc(delta))
               if delta else ""),
        value=esc(value), total=esc(total), percent=percent,
        percent_html=percent_html, indicator=indicator,
        left=esc(foot_left), right=esc(foot_right),
    )


def page_head(title, sub="", actions=""):
    return """
    <div class="page-head">
      <div>
        <h1>{title}</h1>
        {sub}
      </div>
      <div class="page-actions">{actions}</div>
    </div>""".format(
        title=esc(title),
        sub='<div class="sub">{}</div>'.format(esc(sub)) if sub else "",
        actions=actions,
    )


def card(title, body, hint="", actions="", footer="", tight=False):
    head = ""
    if title:
        head = """
      <div class="card-head">
        <div><h2>{title}</h2>{hint}</div>
        <div class="page-actions">{actions}</div>
      </div>""".format(
            title=esc(title),
            hint='<div class="hint">{}</div>'.format(esc(hint)) if hint else "",
            actions=actions,
        )
    return """
    <section class="card">
      {head}
      <div class="card-body{tight}">{body}</div>
      {footer}
    </section>""".format(
        head=head,
        tight=" tight" if tight else "",
        body=body,
        footer='<div class="card-foot">{}</div>'.format(footer) if footer else "",
    )


def table(headers, rows, empty_title="Nothing here yet", empty_message="", empty_icon="layers"):
    if not rows:
        return empty_state(empty_title, empty_message, empty_icon)
    head = "".join("<th>{}</th>".format(h) for h in headers)
    body = "".join("<tr>{}</tr>".format("".join(cells)) for cells in rows)
    return '<div class="table-wrap"><table class="data"><thead><tr>{head}</tr></thead>' \
           "<tbody>{body}</tbody></table></div>".format(head=head, body=body)


def empty_state(title, message="", icon_name="layers"):
    return """
    <div class="empty">
      <div class="empty-icon">{icon}</div>
      <strong>{title}</strong>
      <div>{message}</div>
    </div>""".format(icon=icon(icon_name, 20), title=esc(title), message=esc(message))


def progress(value, maximum=100, tone="blue"):
    pct = 0 if not maximum else max(0, min(100, (value / float(maximum)) * 100))
    return '<div class="progress {tone}"><span style="width:{pct:.0f}%"></span></div>'.format(
        tone=tone, pct=pct
    )


def metric_row(label, value_html, bar=None):
    return """
      <div class="metric-row">
        <div class="metric-label">{label}</div>
        <div style="flex:1">{bar}</div>
        <div class="metric-value">{value}</div>
      </div>""".format(label=esc(label), bar=bar or "", value=value_html)


def chart_bars(rows, empty_title="No data yet", empty_message=""):
    """rows: list of (label, value, maximum, tone). Real values only."""
    if not rows:
        return empty_state(empty_title, empty_message or "There is nothing to chart yet.", "activity")
    out = ['<div class="chart-bars">']
    for label, value, maximum, tone in rows:
        pct = 0 if not maximum else max(2, min(100, (value / float(maximum)) * 100))
        out.append(
            '<div class="chart-bar-row"><div>{label}</div>'
            '<div class="bar"><span style="width:{pct:.0f}%;background:{colour}"></span></div>'
            '<div class="val">{value}</div></div>'.format(
                label=esc(label), pct=pct, value=esc(value), colour=_tone_colour(tone)
            )
        )
    out.append("</div>")
    return "".join(out)


def _tone_colour(tone):
    return {
        "blue": "var(--primary)",
        "green": "var(--success)",
        "orange": "var(--warning)",
        "red": "var(--danger)",
        "purple": "var(--purple)",
        "grey": "var(--muted)",
    }.get(tone, "var(--primary)")


def donut(segments, center_value="", center_label=""):
    """segments: list of (label, value, tone). SVG only, no library."""
    total = sum(value for _, value, _ in segments)
    if total <= 0:
        return empty_state("No data yet", "There is nothing to chart yet.", "activity")
    radius = 54
    circumference = 2 * 3.141592653589793 * radius
    offset = 0.0
    rings = []
    for label, value, tone in segments:
        share = value / float(total)
        length = share * circumference
        rings.append(
            '<circle cx="66" cy="66" r="{r}" fill="none" stroke="{colour}" stroke-width="14" '
            'stroke-dasharray="{length:.2f} {rest:.2f}" stroke-dashoffset="{offset:.2f}" '
            'transform="rotate(-90 66 66)"></circle>'.format(
                r=radius, colour=_tone_colour(tone), length=max(length - 2, 0),
                rest=circumference - max(length - 2, 0), offset=-offset
            )
        )
        offset += length
    legend = "".join(
        '<div class="legend-row"><span class="legend-swatch" style="background:{colour}"></span>'
        '<span>{label}</span><strong style="margin-left:auto">{value}</strong></div>'.format(
            colour=_tone_colour(tone), label=esc(label), value=value
        )
        for label, value, tone in segments
    )
    return """
    <div class="donut-wrap">
      <svg class="donut" viewBox="0 0 132 132" role="img">
        <circle cx="66" cy="66" r="54" fill="none" stroke="#EEF2F6" stroke-width="14"></circle>
        {rings}
        <text x="66" y="62" text-anchor="middle" font-size="22" font-weight="700" fill="#1E293B">{center}</text>
        <text x="66" y="80" text-anchor="middle" font-size="10" fill="#8A94A6">{label}</text>
      </svg>
      <div class="donut-legend">{legend}</div>
    </div>""".format(rings="".join(rings), center=esc(center_value),
                     label=esc(center_label), legend=legend)


def risk_ring(index, level):
    """Circular FRI indicator."""
    pct = max(0, min(100, index)) / 100.0
    circumference = 2 * 3.141592653589793 * 34
    colour = _tone_colour(RISK_TONE.get(level, "grey"))
    return """
    <div class="ring">
      <svg viewBox="0 0 84 84" role="img" aria-label="FRI {index:.0f} of 100">
        <circle cx="42" cy="42" r="34" fill="none" stroke="#EEF2F6" stroke-width="9"></circle>
        <circle cx="42" cy="42" r="34" fill="none" stroke="{colour}" stroke-width="9"
                stroke-linecap="round" stroke-dasharray="{dash:.1f} {rest:.1f}"
                transform="rotate(-90 42 42)"></circle>
        <text x="42" y="47" text-anchor="middle" font-size="18" font-weight="700" fill="#1E293B">{index:.0f}</text>
      </svg>
      <div>
        <div style="font-weight:600">{level} risk</div>
        <div class="help">FRI {index:.0f} / 100</div>
      </div>
    </div>""".format(
        colour=colour, dash=circumference * pct, rest=circumference * (1 - pct),
        index=index, level=esc(level)
    )


def flash_messages(messages):
    if not messages:
        return ""
    return "".join(
        '<div class="alert alert-{tone}">{message}</div>'.format(tone=esc(tone), message=esc(message))
        for tone, message in messages
    )


# ---------------------------------------------------------------------------
# navigation and layout
# ---------------------------------------------------------------------------
NAV = {
    "supervisor": [
        ("Overview", [
            ("dashboard", "/supervisor/dashboard", "Dashboard", "dashboard"),
            ("staff", "/supervisor/staff", "Staff Management", "users"),
            ("shifts", "/supervisor/shifts", "Shift Management", "calendar"),
        ]),
        ("Operations", [
            ("tasks", "/supervisor/tasks", "Task Management", "tasks"),
            ("assignments", "/supervisor/assignments", "Task Assignments", "assign"),
            ("breaks", "/supervisor/breaks", "Break Management", "coffee"),
            ("assistance", "/supervisor/assistance", "Assistance Requests", "help"),
        ]),
        ("System", [
            ("alerts", "/supervisor/alerts", "Alerts & Notifications", "bell"),
            ("audit", "/supervisor/audit", "Audit Log", "audit"),
            ("profile", "/supervisor/profile", "Profile / Settings", "settings"),
        ]),
    ],
    "staff": [
        ("My work", [
            ("dashboard", "/me/dashboard", "Dashboard", "dashboard"),
            ("tasks", "/me/tasks", "My Tasks", "tasks"),
            ("breaks", "/me/breaks", "My Breaks", "coffee"),
            ("assistance", "/me/assistance", "Request Assistance", "help"),
        ]),
        ("Account", [
            ("notifications", "/me/notifications", "Notifications", "bell"),
            ("profile", "/me/profile", "Profile", "settings"),
        ]),
    ],
    "admin": [
        ("Administration", [
            ("dashboard", "/admin/dashboard", "Admin Dashboard", "dashboard"),
            ("users", "/admin/users", "User Management", "users"),
            ("staff", "/admin/staff", "Staff Profiles", "users"),
            ("roles", "/admin/roles", "Role Management", "shield"),
            ("skills", "/admin/skills", "Skills Management", "layers"),
        ]),
        ("Account", [
            ("profile", "/admin/profile", "Profile / Settings", "settings"),
        ]),
    ],
}


def sidebar(user, active, counts):
    role = user["role"]
    blocks = []
    for section, items in NAV.get(role, []):
        links = []
        for key, href, label, icon_name in items:
            count = counts.get(key, 0)
            badge_html = (
                '<span class="nav-count">{}</span>'.format(count) if count else ""
            )
            links.append(
                '<a class="nav-item {active}" href="{href}">{icon}<span>{label}</span>{badge}</a>'.format(
                    active="active" if key == active else "",
                    href=href,
                    icon=icon(icon_name),
                    label=esc(label),
                    badge=badge_html,
                )
            )
        blocks.append(
            '<div class="nav-section">{}</div>{}'.format(esc(section), "".join(links))
        )
    blocks.append(
        '<div class="nav-section">Session</div>'
        '<a class="nav-item" href="/logout">{icon}<span>Logout</span></a>'.format(
            icon=icon("logout")
        )
    )
    initials = "".join(part[0] for part in user["display_name"].split()[:2]).upper()
    return """
    <aside class="sidebar">
      <div class="sidebar-brand">
        <div class="brand-mark">{heart}</div>
        <div>
          <div class="brand-name">CareShift</div>
          <div class="brand-sub">Workload &amp; Fatigue</div>
        </div>
      </div>
      <nav class="nav">{blocks}</nav>
      <div class="sidebar-footer">
        <div class="avatar sm">{initials}</div>
        <div class="who">
          <strong>{name}</strong>
          <span>{role}</span>
        </div>
      </div>
    </aside>""".format(
        heart=icon("heart", 18),
        blocks="".join(blocks),
        initials=esc(initials),
        name=esc(user["display_name"]),
        role=esc(user["role"]),
    )


def topbar(title, user, notification_count, extra=""):
    initials = "".join(part[0] for part in user["display_name"].split()[:2]).upper()
    bell_href = "/me/notifications" if user["role"] == "staff" else (
        "/supervisor/alerts" if user["role"] == "supervisor" else "/admin/dashboard")
    bell = """
        <a class="icon-btn" href="{href}" title="Notifications">
          {icon}{dot}
        </a>""".format(
        href=bell_href,
        icon=icon("bell"),
        dot='<span class="dot">{}</span>'.format(notification_count) if notification_count else "",
    )
    profile_href = "/me/profile" if user["role"] == "staff" else (
        "/supervisor/profile" if user["role"] == "supervisor" else "/admin/profile")
    return """
    <header class="topbar">
      <label for="nav-toggle" class="icon-btn nav-burger" aria-label="Toggle navigation">{menu}</label>
      <div class="topbar-title">{title}</div>
      <div class="topbar-actions">
        {extra}
        {bell}
        <a href="{profile_href}" title="Profile"><div class="avatar">{initials}</div></a>
      </div>
    </header>""".format(
        menu=icon("menu"),
        title=esc(title),
        extra=extra,
        bell=bell,
        profile_href=profile_href,
        initials=esc(initials),
    )


def layout(user, title, body, active="", counts=None, flash=None):
    counts = counts or {}
    if user is None:
        return body
    notifications = counts.get("notifications", 0)
    return """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title} &middot; CareShift</title>
  <link rel="stylesheet" href="/static/app.css">
</head>
<body>
<div class="app">
  <input type="checkbox" id="nav-toggle" class="nav-toggle" hidden>
  <label for="nav-toggle" class="scrim" aria-label="Close navigation"></label>
  {sidebar}
  <div class="main">
    {topbar}
    <main class="content">
      {flash}
      {body}
    </main>
  </div>
</div>
</body>
</html>""".format(
        title=esc(title),
        sidebar=sidebar(user, active, counts),
        topbar=topbar(title, user, notifications),
        flash=flash_messages(flash),
        body=body,
    )


def standalone(title, body):
    """A page without the app chrome (login, errors)."""
    return """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title} &middot; CareShift</title>
  <link rel="stylesheet" href="/static/app.css">
</head>
<body>
{body}
</body>
</html>""".format(title=esc(title), body=body)


def fmt_time(value, pattern="%H:%M"):
    return fmt(value, pattern)


def error_page(code, headline, detail="", reference="", hint=""):
    """Standalone error page. Shows the reference to quote in a bug report."""
    return standalone("Error {}".format(code), """
<div style="min-height:100vh;display:grid;place-items:center;padding:32px">
  <div class="card" style="max-width:560px;width:100%">
    <div class="card-body" style="text-align:center;padding:32px">
      <div class="empty-icon" style="margin:0 auto 16px">{icon}</div>
      <h1 style="font-size:22px;margin-bottom:8px">{headline}</h1>
      <p class="sub" style="margin-bottom:18px">{detail}</p>
      {hint_block}
      {reference_block}
      <div style="display:flex;gap:10px;justify-content:center;margin-top:20px">
        <a class="btn btn-primary" href="/">Back to my dashboard</a>
        <a class="btn btn-secondary" href="/login">Sign in again</a>
      </div>
    </div>
  </div>
</div>""".format(
        icon=icon("alert", 22),
        headline=esc(headline),
        detail=esc(detail),
        hint_block=('<p class="sub" style="margin-bottom:18px">{}</p>'.format(esc(hint))
                    if hint else ""),
        reference_block=(
            '<div class="alert alert-warning" style="text-align:left">'
            "Reference <strong>{ref}</strong>. The full technical detail was printed in the "
            "terminal window where you started the app, and appended to "
            "<code>careshift-errors.log</code> next to app.py. Copy the reference and the last "
            "lines of the terminal to report it.</div>".format(ref=esc(reference))
            if reference else ""),
    ))


# ---------------------------------------------------------------------------
# AI components: Explainable AI tooltip, fatigue breakdown, readiness, forecast
# ---------------------------------------------------------------------------
def tooltip(body_html, label="Explain this AI recommendation", icon_name="help"):
    """Hover/focus tooltip. body_html is trusted markup built by the caller."""
    return (
        '<span class="tip" tabindex="0" role="button" aria-label="{label}">{icon}'
        '<span class="tip-body" role="tooltip">{body}</span></span>'
    ).format(label=esc(label), icon=icon(icon_name, 15), body=body_html)


def tooltip_list(title, items, note=""):
    """Tooltip body: a heading, a short list and an optional model note."""
    entries = "".join("<li>{}</li>".format(esc(item)) for item in items)
    return (
        '<strong class="tip-title">{title}</strong><ul>{entries}</ul>{note}'.format(
            title=esc(title), entries=entries,
            note='<div class="tip-note">{}</div>'.format(esc(note)) if note else "")
    )


def readiness_badge(score, band=None, tone="blue"):
    text = "Readiness {:.0f}%".format(score)
    if band:
        text += " &middot; {}".format(band)
    return badge(text, tone, dot=True)


def fatigue_breakdown(picture):
    """The three model inputs behind the AI Fatigue Score, with contributions.

    Stacked layout (not a wide table) so it reads the same in a narrow side
    column and in a full-width card.
    """
    blocks = []
    for item in picture["inputs"]:
        blocks.append("""
      <div style="margin-bottom:16px">
        <div style="display:flex;justify-content:space-between;gap:10px;align-items:baseline">
          <strong style="font-size:13px">{label}</strong>
          <span style="font-weight:600;white-space:nowrap">{value}</span>
        </div>
        <div style="margin:8px 0 6px">{bar}</div>
        <div class="help">{sub:.0f}/100 &times; weight {weight:.2f} = <strong>{contrib:.1f}</strong>
          points &middot; {scale}</div>
      </div>""".format(
            label=esc(item["label"]), value=esc(item["value_text"]),
            bar=progress(item["sub_score"], 100, item["tone"]),
            sub=item["sub_score"], weight=item["weight"], contrib=item["contribution"],
            scale=esc(item["scale"])))
    blocks.append("""
      <div class="ai-total">
        <div style="display:flex;justify-content:space-between;gap:10px;align-items:baseline">
          <strong>AI Fatigue Score (FRI)</strong>
          <span style="font-weight:700;font-size:16px;white-space:nowrap">{index:.1f} / 100</span>
        </div>
        <div class="help">{formula} &middot; {level} risk</div>
      </div>""".format(
        index=picture["index"], formula=esc(picture["formula"]), level=esc(picture["level"])))
    return "".join(blocks) + '<div class="help" style="margin-top:12px">{}</div>'.format(
        esc(picture["model_note"]))


def forecast_chart(series, maximum, empty_title="No forecast yet"):
    """Hourly case volume: recorded hours in blue, forecast hours in the alert tone."""
    if not series:
        return empty_state(empty_title, "The forecast needs at least one hour of data.", "activity")
    rows = [(label, value, maximum, tone) for label, value, tone in series]
    return chart_bars(rows, empty_title, "The forecast needs at least one hour of data.")
