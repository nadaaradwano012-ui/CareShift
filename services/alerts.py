"""Operational alerts and user notifications.

Alerts are conditions the department must act on:
  High Fatigue Risk, No Eligible Staff, All Eligible Staff High Risk,
  Delayed Break, Assignment Conflict, AI Surge Alert.

Notifications are information for one user (assignment, task update, request
decision). They are a separate concept with their own table.

Nothing here invents data: every alert is derived from a stored fact or from a
condition that was just evaluated.
"""

from datetime import datetime, timedelta

import data
from security import to_str
from services import breaks, fatigue, forecast

# ---------------------------------------------------------------------------
# CONFIGURATION BLOCK
# ---------------------------------------------------------------------------
ALERT_COOLDOWN_HOURS = 6
FATIGUE_ALERT_THRESHOLD = fatigue.FATIGUE_CONFIG["HIGH_FATIGUE_ALERT_THRESHOLD"]
SURGE_ALERT_COOLDOWN_HOURS = forecast.ALERT_COOLDOWN_HOURS


def _since(hours):
    return to_str(datetime.now() - timedelta(hours=hours))


def _raise_once(alert_type, message, staff_id=None, task_id=None, cooldown_hours=None):
    cooldown = ALERT_COOLDOWN_HOURS if cooldown_hours is None else cooldown_hours
    if data.recent_alert(alert_type, staff_id=staff_id, task_id=task_id, since=_since(cooldown)):
        return None
    return data.create_alert(alert_type, message, staff_id=staff_id, task_id=task_id)


def refresh_condition_alerts(now=None):
    """Re-evaluate the standing operational conditions and raise alerts for them.

    Runs when the supervisor opens the dashboard or the alerts page. Each
    condition is raised at most once per cooldown window, so the feed reflects
    real state instead of repeated noise.
    """
    now = now or datetime.now()
    raised = []

    for staff in data.all_staff():
        if not staff["on_duty"]:
            continue
        picture = fatigue.compute_fatigue(staff, now)
        if picture["index"] >= FATIGUE_ALERT_THRESHOLD:
            alert_id = _raise_once(
                "High Fatigue Risk",
                "{} reached an estimated fatigue risk of {:.0f}/100 ({}). Working hours "
                "{:.1f}h, break delay {:.1f}h, workload {} points.".format(
                    staff["full_name"], picture["index"], picture["level"],
                    picture["working_hours"], picture["hours_since_break"],
                    picture["workload_points"]),
                staff_id=staff["id"],
            )
            if alert_id:
                raised.append(alert_id)

    for staff, hours in breaks.delayed_break_staff(now):
        alert_id = _raise_once(
            "Delayed Break",
            "{} has been on duty for {:.1f}h since the last recorded break "
            "(threshold {:.0f}h).".format(staff["full_name"], hours, breaks.MAX_BREAK_INTERVAL_HOURS),
            staff_id=staff["id"],
            cooldown_hours=breaks.DELAYED_BREAK_ALERT_COOLDOWN_HOURS,
        )
        if alert_id:
            raised.append(alert_id)

    # Workload & Surge Forecasting: the alert only exists while the forecast is
    # above its threshold, and it is not repeated inside the cooldown window.
    on_duty = len([staff for staff in data.all_staff() if staff["on_duty"]])
    surge = forecast.forecast(now, on_duty)
    if surge["triggered"]:
        alert_id = _raise_once(
            "AI Surge Alert", surge["message"], cooldown_hours=SURGE_ALERT_COOLDOWN_HOURS)
        if alert_id:
            raised.append(alert_id)
    return raised


def raise_no_eligible_staff(task, message):
    return _raise_once(
        "No Eligible Staff",
        "No eligible staff member for '{}'. {}".format(task["title"], message),
        task_id=task["id"],
    )


def raise_all_high_risk(task, candidates):
    names = ", ".join(c["staff"]["full_name"] for c in candidates)
    return _raise_once(
        "All Eligible Staff High Risk",
        "Every eligible candidate for '{}' is at high fatigue risk ({}).".format(
            task["title"], names),
        task_id=task["id"],
    )


def raise_assignment_conflict(task, staff, reason):
    return _raise_once(
        "Assignment Conflict",
        "Assignment of '{}' to {} was blocked: {}".format(
            task["title"], staff["full_name"], reason),
        staff_id=staff["id"],
        task_id=task["id"],
        cooldown_hours=1,
    )
