"""Rule-based task recommendation (FR-12 / FR-13 / FR-14).

Eligibility - every rule must hold (BR-05, BR-06):
  * the staff member's account is active
  * on duty
  * assigned to the shift that is running now
  * available and not on a break
  * holds the required skill
  * fewer than MAX_ACTIVE_TASKS active tasks

Ranking: FRI ascending, then workload points ascending, then shift assignment
ID ascending. Nothing is ever assigned automatically; the supervisor confirms.
"""

from datetime import datetime

import data
from services import fatigue

# ---------------------------------------------------------------------------
# CONFIGURATION BLOCK
# ---------------------------------------------------------------------------
MAX_ACTIVE_TASKS = 5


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
            }
        )

    # BR-07: active workload and estimated fatigue risk must both be considered.
    # Ties are broken by shift assignment ID, as the project documentation requires.
    result["candidates"].sort(
        key=lambda c: (
            c["fatigue"]["index"],
            c["workload_points"],
            c["shift_assignment_id"] if c["shift_assignment_id"] is not None else 10 ** 9,
        )
    )
    for position, candidate in enumerate(result["candidates"], start=1):
        candidate["rank"] = position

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
    return result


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
