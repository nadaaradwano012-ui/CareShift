"""Smart Matching & Recommendation (FR-05 / FR-06).

SRS link: FR-05 (ranked list of eligible staff with a Readiness Score (%) and an
explanation of the recommendation) and FR-06 (assign the staff member the
supervisor confirms, after re-checking eligibility). Part 5 of the project
document calls this model "Smart Matching & Recommendation System
(Optimization & Recommendation)".

Eligibility - every rule must hold (BR-01):
  * the staff member's account is active
  * on duty
  * assigned to the shift that is running now
  * available and not on a break
  * holds the required skill
  * fewer than MAX_ACTIVE_TASKS active tasks

Ranking: FRI ascending, then workload points ascending, then active task count
ascending, then shift assignment ID ascending (the last key only makes the order
deterministic when everything else ties). Nothing is ever assigned
automatically; the supervisor confirms.

READINESS SCORE - what it is, honestly
Readiness is a deterministic prototype score with fixed coefficients, not a
trained model:

    readiness = 100 - (0.55 * FRI + 0.30 * workload pressure + 0.15 * task load)

    workload pressure = min(100, active workload points / 20 * 100)
    task load         = min(100, active task count / MAX_ACTIVE_TASKS * 100)

It is a display score that explains how ready a candidate is; it is not the sort
key, so the ranking rule above stays exactly as the project documentation states
it. Every candidate carries the numbers behind the score, and the top candidate
carries a written explanation, which is the Explainable AI part of the screen.
"""

from datetime import datetime

import data
from services import fatigue

# ---------------------------------------------------------------------------
# CONFIGURATION BLOCK
# ---------------------------------------------------------------------------
MAX_ACTIVE_TASKS = 5

# Readiness Score coefficients (fixed, documented above).
READINESS_WEIGHT_FATIGUE = 0.55
READINESS_WEIGHT_WORKLOAD = 0.30
READINESS_WEIGHT_TASKS = 0.15
WORKLOAD_FULL_SCORE = fatigue.FATIGUE_CONFIG["WORKLOAD_FULL_SCORE"]
READINESS_MODEL_NOTE = (
    "Readiness = 100 - (0.55 x FRI + 0.30 x workload pressure + 0.15 x task load). "
    "Deterministic prototype model with fixed coefficients over recorded data."
)


def readiness_score(picture, active_count):
    """Readiness Score (%) from the fatigue prediction and the current load."""
    workload_pressure = min(100.0, (picture["workload_points"] / float(WORKLOAD_FULL_SCORE)) * 100.0)
    task_load = min(100.0, (active_count / float(MAX_ACTIVE_TASKS)) * 100.0)
    score = 100.0 - (
        READINESS_WEIGHT_FATIGUE * picture["index"]
        + READINESS_WEIGHT_WORKLOAD * workload_pressure
        + READINESS_WEIGHT_TASKS * task_load
    )
    return round(max(0.0, min(100.0, score)), 1)


def readiness_band(score):
    """Band and design-system tone for a Readiness Score."""
    if score >= 70:
        return "High", "green"
    if score >= 45:
        return "Medium", "orange"
    return "Low", "red"


def _exclusion_reasons(staff, task, active_count, shift):
    reasons = []
    if not data.staff_account_active(staff["id"]):
        reasons.append("Account inactive")
    if not staff["on_duty"]:
        reasons.append("Not on duty")
    if shift is None:
        reasons.append("Not assigned to an active shift")
    if not staff["available"]:
        reasons.append("Marked unavailable")
    if staff["on_break"]:
        reasons.append("On a break")
    if task["required_skill_id"] and not data.staff_has_skill(staff["id"], task["required_skill_id"]):
        skill = data.skill_of_task(task)
        reasons.append("Missing required skill: {}".format(
            skill["name"] if skill else "required skill"))
    if active_count >= MAX_ACTIVE_TASKS:
        reasons.append("At maximum active tasks ({}/{})".format(active_count, MAX_ACTIVE_TASKS))
    return reasons


def _eligibility_reasons(staff, task, active_count, shift):
    skill = data.skill_of_task(task)
    reasons = []
    if skill:
        reasons.append("Holds the required skill: {}".format(skill["name"]))
    reasons.append("On duty and assigned to {}".format(shift["name"]))
    reasons.append("Available and not on a break")
    reasons.append("Below the active-task limit ({}/{})".format(active_count, MAX_ACTIVE_TASKS))
    return reasons


def evaluate(task, now=None):
    now = now or datetime.now()
    result = {
        "task": task,
        "candidates": [],
        "top": None,
        "reasons": [],
        "excluded": [],
        "warning": None,
        "max_active_tasks": MAX_ACTIVE_TASKS,
        "all_high_risk": False,
        "high_risk_count": 0,
        "explanation": [],
    }

    for staff in data.all_staff():
        picture = fatigue.compute_fatigue(staff, now)
        active_count = picture["active_task_count"]
        shift = data.current_shift(staff["id"], now)
        reasons = _exclusion_reasons(staff, task, active_count, shift)
        if reasons:
            result["excluded"].append(
                {"staff": staff, "reasons": reasons, "fatigue": picture, "shift": shift}
            )
            continue
        result["candidates"].append(
            {
                "staff": staff,
                "fatigue": picture,
                "workload_points": picture["workload_points"],
                "active_task_count": active_count,
                "shift": shift,
                "shift_assignment_id": shift["assignment_id"] if shift else None,
                "reasons": _eligibility_reasons(staff, task, active_count, shift),
                "readiness": readiness_score(picture, active_count),
            }
        )

    # BR-07: active workload and estimated fatigue risk must both be considered.
    # Lowest FRI first, then lightest workload, then fewest active tasks. The
    # shift assignment ID is the last key so the order is always reproducible.
    result["candidates"].sort(
        key=lambda c: (
            c["fatigue"]["index"],
            c["workload_points"],
            c["active_task_count"],
            c["shift_assignment_id"] if c["shift_assignment_id"] is not None else 10 ** 9,
        )
    )
    for position, candidate in enumerate(result["candidates"], start=1):
        candidate["rank"] = position
        candidate["readiness_band"], candidate["readiness_tone"] = readiness_band(
            candidate["readiness"])

    result["high_risk_count"] = len(
        [c for c in result["candidates"] if c["fatigue"]["index"] >= 70]
    )
    result["all_high_risk"] = bool(result["candidates"]) and (
        result["high_risk_count"] == len(result["candidates"])
    )

    if not result["candidates"]:
        skill = data.skill_of_task(task)
        result["warning"] = (
            "No eligible staff member is available for this task. Everyone is either off duty, "
            "not on an active shift, unavailable, on a break, missing the required skill ({}), "
            "at the active-task limit of {}, or has an inactive account."
        ).format(skill["name"] if skill else "n/a", MAX_ACTIVE_TASKS)
        return result

    top = result["candidates"][0]
    result["top"] = top
    result["reasons"] = build_reasons(task, top, result["candidates"])
    result["explanation"] = build_explanation(result["reasons"], top, len(result["candidates"]))
    return result


def build_explanation(reasons, top, candidate_count):
    """Plain-language explanation of the top recommendation (Explainable AI)."""
    lines = list(reasons)
    lines.append(
        "Readiness {:.0f}%: FRI {:.0f}/100, {} workload point(s) and {} active task(s), "
        "chosen from {} eligible candidate(s).".format(
            top["readiness"], top["fatigue"]["index"], top["workload_points"],
            top["active_task_count"], candidate_count)
    )
    return lines


def build_reasons(task, top, candidates):
    staff = top["staff"]
    picture = top["fatigue"]
    reasons = []

    skill = data.skill_of_task(task)
    if skill:
        reasons.append("Has the required skill: {}".format(skill["name"]))
    reasons.append("On duty and assigned to an active shift")
    reasons.append(
        "Lowest estimated fatigue risk ({:.0f}/100, {})".format(picture["index"], picture["level"])
    )

    others = [c for c in candidates if c["staff"]["id"] != staff["id"]]
    if others:
        most_tasks = max(c["active_task_count"] for c in others)
        if most_tasks > top["active_task_count"]:
            reasons.append(
                "Fewer active tasks than the other candidates ({} vs {})".format(
                    top["active_task_count"], most_tasks)
            )
        heaviest = max(c["workload_points"] for c in others)
        if heaviest > top["workload_points"]:
            reasons.append(
                "Lighter current workload ({} vs {} points)".format(
                    top["workload_points"], heaviest)
            )
        else:
            reasons.append(
                "Joint-lowest workload ({} points) with {} active task(s)".format(
                    top["workload_points"], top["active_task_count"])
            )
    else:
        reasons.append(
            "Only eligible staff member ({} active task(s), {} workload points)".format(
                top["active_task_count"], top["workload_points"])
        )
    return reasons


def revalidate(task, staff_id, now=None):
    """Re-check eligibility at the moment of saving (never trust the rendered page).

    Returns (candidate, None) when the staff member is still eligible, otherwise
    (None, message).
    """
    result = evaluate(task, now)
    for candidate in result["candidates"]:
        if candidate["staff"]["id"] == staff_id:
            return candidate, None
    for row in result["excluded"]:
        if row["staff"]["id"] == staff_id:
            return None, "{} is no longer eligible: {}.".format(
                row["staff"]["full_name"], "; ".join(row["reasons"]))
    return None, "That staff member is not eligible for this task."
