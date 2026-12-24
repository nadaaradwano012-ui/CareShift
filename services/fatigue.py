"""Fatigue Risk Index (FR-11) - the same model as the Flask version.

    working_hours_score  = min(100, consecutive_working_hours / 8 * 100)
    break_interval_score = min(100, hours_since_last_break / 4 * 100)
    workload_score       = min(100, active_workload_points / 20 * 100)

    Fatigue Risk Index   = 0.40 * working_hours_score
                         + 0.30 * break_interval_score
                         + 0.30 * workload_score

Risk levels: 0-39 Low, 40-69 Moderate, 70-100 High.
Prototype estimate, not a clinical measurement.
"""

from datetime import datetime

import data

# ---------------------------------------------------------------------------
# CONFIGURATION BLOCK - every tunable constant of the model lives here.
# ---------------------------------------------------------------------------
FATIGUE_CONFIG = {
    "WORKING_HOURS_FULL_SCORE": 8.0,
    "BREAK_INTERVAL_FULL_SCORE": 4.0,
    "WORKLOAD_FULL_SCORE": 20.0,
    "WEIGHT_WORKING_HOURS": 0.40,
    "WEIGHT_BREAK_INTERVAL": 0.30,
    "WEIGHT_WORKLOAD": 0.30,
    "LOW_MAX": 39,
    "MODERATE_MAX": 69,
    "HIGH_FATIGUE_ALERT_THRESHOLD": 70,
    "MAX_COUNTED_HOURS": 24.0,
}

PROTOTYPE_NOTE = (
    "Fatigue scores are prototype estimates calculated from shift start time, "
    "last break time and active workload. They are not clinical measurements."
)


def _clamp(value, low=0.0, high=100.0):
    return max(low, min(high, value))


def active_tasks(staff):
    return data.active_tasks_for_staff(staff["id"])


def active_workload_points(staff):
    return data.active_workload_points(staff["id"])


def consecutive_working_hours(staff, now=None):
    now = now or datetime.now()
    started = data.parse_or_none(staff["shift_started_at"])
    if started is None:
        shift = data.current_shift(staff["id"], now)
        started = data.parse_or_none(shift["start"]) if shift else None
    if started is None:
        return 0.0
    return _clamp(
        (now - started).total_seconds() / 3600.0, 0.0, FATIGUE_CONFIG["MAX_COUNTED_HOURS"]
    )


def hours_since_last_break(staff, now=None):
    now = now or datetime.now()
    reference = data.parse_or_none(staff["last_break_at"])
    if reference is None:
        reference = data.parse_or_none(staff["shift_started_at"])
    if reference is None:
        shift = data.current_shift(staff["id"], now)
        reference = data.parse_or_none(shift["start"]) if shift else None
    if reference is None:
        return 0.0
    return _clamp(
        (now - reference).total_seconds() / 3600.0, 0.0, FATIGUE_CONFIG["MAX_COUNTED_HOURS"]
    )


def risk_level(index):
    if index <= FATIGUE_CONFIG["LOW_MAX"]:
        return "Low"
    if index <= FATIGUE_CONFIG["MODERATE_MAX"]:
        return "Moderate"
    return "High"


def risk_css(level):
    return {"Low": "success", "Moderate": "warning", "High": "danger"}.get(level, "secondary")


def compute_fatigue(staff, now=None):
    now = now or datetime.now()
    cfg = FATIGUE_CONFIG

    working_hours = consecutive_working_hours(staff, now)
    since_break = hours_since_last_break(staff, now)
    tasks = active_tasks(staff)
    workload = sum(task["workload_points"] or 0 for task in tasks)

    working_hours_score = _clamp(working_hours / cfg["WORKING_HOURS_FULL_SCORE"] * 100.0)
    break_interval_score = _clamp(since_break / cfg["BREAK_INTERVAL_FULL_SCORE"] * 100.0)
    workload_score = _clamp(workload / cfg["WORKLOAD_FULL_SCORE"] * 100.0)

    index = (
        cfg["WEIGHT_WORKING_HOURS"] * working_hours_score
        + cfg["WEIGHT_BREAK_INTERVAL"] * break_interval_score
        + cfg["WEIGHT_WORKLOAD"] * workload_score
    )
    index = round(_clamp(index), 1)
    level = risk_level(index)

    return {
        "index": index,
        "level": level,
        "level_css": risk_css(level),
        "working_hours": round(working_hours, 2),
        "hours_since_break": round(since_break, 2),
        "workload_points": workload,
        "working_hours_score": round(working_hours_score, 1),
        "break_interval_score": round(break_interval_score, 1),
        "workload_score": round(workload_score, 1),
        "active_task_count": len(tasks),
        "is_high": index >= cfg["HIGH_FATIGUE_ALERT_THRESHOLD"],
        "note": PROTOTYPE_NOTE,
    }


def fatigue_for_all(staff_members, now=None):
    now = now or datetime.now()
    return [(staff, compute_fatigue(staff, now)) for staff in staff_members]
