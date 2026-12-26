"""Predictive Fatigue Model - AI-predicted Fatigue Score (FRI).

SRS link: FR-05 (predict each eligible staff member's Fatigue Score) and FR-10
(Fatigue Score risk indicators on the supervisor dashboard). Part 5 of the
project document calls this model the "Predictive Fatigue Model (ML Regression)".

WHAT THIS MODEL IS, HONESTLY
The document permits a prototype model over simulated data. This is a
deterministic weighted-sum regression with fixed coefficients - it is not a
trained model, there are no learned weights, no real hospital data and no ML
library. It is the transparent version of a regression: each input is scaled to
a 0-100 sub-score, multiplied by its weight and added up.

    working_hours_score  = min(100, consecutive_working_hours / 8 * 100)
    break_interval_score = min(100, hours_since_last_break / 4 * 100)
    workload_score       = min(100, active_workload_points / 20 * 100)

    FRI = 0.40 * H + 0.30 * B + 0.30 * W

Risk categories: 0 <= FRI < 40 Low (green), 40 <= FRI < 70 Moderate (yellow),
70 <= FRI <= 100 High (red).

The three sub-scores and their weighted contribution are returned with every
prediction so the number is explainable in the interface instead of being an
opaque figure.

FRI is an operational estimate. It is not a medical assessment.
"""

from datetime import datetime

import data

# ---------------------------------------------------------------------------
# CONFIGURATION BLOCK - every tunable constant of the model lives here.
# ---------------------------------------------------------------------------
FATIGUE_CONFIG = {
    "WORKING_HOURS_FULL_SCORE": 8.0,   # H: hours of continuous work scoring 100
    "BREAK_INTERVAL_FULL_SCORE": 4.0,  # B: hours since the last break scoring 100
    "WORKLOAD_FULL_SCORE": 20.0,       # W: active workload points scoring 100
    "WEIGHT_WORKING_HOURS": 0.40,
    "WEIGHT_BREAK_INTERVAL": 0.30,
    "WEIGHT_WORKLOAD": 0.30,
    "LOW_BOUND": 40,                   # FRI < 40 -> Low
    "MODERATE_BOUND": 70,              # 40 <= FRI < 70 -> Moderate, >= 70 -> High
    "HIGH_FATIGUE_ALERT_THRESHOLD": 70,
    "MAX_COUNTED_HOURS": 24.0,
}

FRI_LABEL = "AI Fatigue Score (FRI)"
MODEL_NOTE = (
    "Deterministic prototype regression: fixed coefficients over the recorded shift, "
    "break and workload data. No trained weights and no real hospital data."
)
DISCLAIMER = (
    "FRI is an operational estimate based on recorded workload, working hours, and break "
    "information. It is not a medical assessment."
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
    return _clamp((now - started).total_seconds() / 3600.0, 0.0,
                  FATIGUE_CONFIG["MAX_COUNTED_HOURS"])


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
    return _clamp((now - reference).total_seconds() / 3600.0, 0.0,
                  FATIGUE_CONFIG["MAX_COUNTED_HOURS"])


def risk_level(index):
    if index < FATIGUE_CONFIG["LOW_BOUND"]:
        return "Low"
    if index < FATIGUE_CONFIG["MODERATE_BOUND"]:
        return "Moderate"
    return "High"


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

    # The three model inputs, in the order the document lists them, with the
    # value that was used, the sub-score it produced and what it contributed to
    # the final number. This is what the interface shows as the explanation.
    inputs = [
        {
            "key": "working_hours",
            "label": "Consecutive working hours",
            "value_text": "{:.1f} h".format(working_hours),
            "sub_score": round(working_hours_score, 1),
            "weight": cfg["WEIGHT_WORKING_HOURS"],
            "contribution": round(cfg["WEIGHT_WORKING_HOURS"] * working_hours_score, 1),
            "scale": "{:.0f} h scores 100".format(cfg["WORKING_HOURS_FULL_SCORE"]),
            "tone": "blue",
        },
        {
            "key": "break_interval",
            "label": "Time since the last break",
            "value_text": "{:.1f} h".format(since_break),
            "sub_score": round(break_interval_score, 1),
            "weight": cfg["WEIGHT_BREAK_INTERVAL"],
            "contribution": round(cfg["WEIGHT_BREAK_INTERVAL"] * break_interval_score, 1),
            "scale": "{:.0f} h scores 100".format(cfg["BREAK_INTERVAL_FULL_SCORE"]),
            "tone": "orange",
        },
        {
            "key": "workload",
            "label": "Active workload",
            "value_text": "{} pts".format(workload),
            "sub_score": round(workload_score, 1),
            "weight": cfg["WEIGHT_WORKLOAD"],
            "contribution": round(cfg["WEIGHT_WORKLOAD"] * workload_score, 1),
            "scale": "{:.0f} pts scores 100".format(cfg["WORKLOAD_FULL_SCORE"]),
            "tone": "purple",
        },
    ]

    return {
        "index": index,
        "level": level,
        "working_hours": round(working_hours, 2),
        "hours_since_break": round(since_break, 2),
        "workload_points": workload,
        "working_hours_score": round(working_hours_score, 1),
        "break_interval_score": round(break_interval_score, 1),
        "workload_score": round(workload_score, 1),
        "active_task_count": len(tasks),
        "is_high": index >= cfg["HIGH_FATIGUE_ALERT_THRESHOLD"],
        "label": FRI_LABEL,
        "disclaimer": DISCLAIMER,
        "inputs": inputs,
        "model_note": MODEL_NOTE,
        "formula": "FRI = 0.40 x H + 0.30 x B + 0.30 x W",
    }


def fatigue_for_all(staff_members, now=None):
    now = now or datetime.now()
    return [(staff, compute_fatigue(staff, now)) for staff in staff_members]
