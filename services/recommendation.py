"""Rule-based task recommendation (FR-12 / FR-13 / FR-14, BR-05/06/07/08/09).

Eligibility: on duty, available, not on a break, holds the required skill, and
fewer than MAX_ACTIVE_TASKS active tasks. Ranking: lowest fatigue risk, then
lowest active workload points, then fewest active tasks.
"""

from datetime import datetime

import data
from services import fatigue

# ---------------------------------------------------------------------------
# CONFIGURATION BLOCK
# ---------------------------------------------------------------------------
MAX_ACTIVE_TASKS = 5


def _exclusion_reasons(staff, task, active_count):
    reasons = []
    if not staff["on_duty"]:
        reasons.append("Not on duty")
    if not staff["available"]:
        reasons.append("Marked unavailable")
    if staff["on_break"]:
        reasons.append("On a break")
    if task["required_skill_id"] and not data.staff_has_skill(staff["id"], task["required_skill_id"]):
        skill = data.skill_of_task(task)
        reasons.append(
            "Missing required skill: {}".format(skill["name"] if skill else "required skill")
        )
    if active_count >= MAX_ACTIVE_TASKS:
        reasons.append("At maximum active tasks ({}/{})".format(active_count, MAX_ACTIVE_TASKS))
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
    }

    for staff in data.all_staff():
        picture = fatigue.compute_fatigue(staff, now)
        active_count = picture["active_task_count"]
        reasons = _exclusion_reasons(staff, task, active_count)
        if reasons:
            result["excluded"].append({"staff": staff, "reasons": reasons, "fatigue": picture})
            continue
        result["candidates"].append(
            {
                "staff": staff,
                "fatigue": picture,
                "workload_points": picture["workload_points"],
                "active_task_count": active_count,
            }
        )

    # BR-07: the system must consider active workload and estimated fatigue risk
    # when generating recommendations. Both are in the sort key below.
    result["candidates"].sort(
        key=lambda c: (c["fatigue"]["index"], c["workload_points"], c["active_task_count"])
    )
    if result["candidates"]:
        best = result["candidates"][0]
        assert best["fatigue"]["index"] == min(
            c["fatigue"]["index"] for c in result["candidates"]
        ), "BR-07: ranking must consider estimated fatigue risk"
        assert best["workload_points"] == min(
            c["workload_points"]
            for c in result["candidates"]
            if c["fatigue"]["index"] == best["fatigue"]["index"]
        ), "BR-07: ranking must consider active workload"

    if not result["candidates"]:
        skill = data.skill_of_task(task)
        result["warning"] = (
            "No eligible staff member is available for this task right now. "
            "All staff are either off duty, unavailable, on a break, missing the "
            "required skill ({}), or already at the maximum of {} active tasks. "
            "Free up capacity, reassign an existing task, or reschedule this task."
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
    reasons.append("Currently on duty and available")
    reasons.append(
        "Lowest estimated fatigue risk ({:.0f}/100, {})".format(picture["index"], picture["level"])
    )

    others = [c for c in candidates if c["staff"]["id"] != staff["id"]]
    if others:
        most_tasks = max(c["active_task_count"] for c in others)
        if most_tasks > top["active_task_count"]:
            reasons.append(
                "Fewer active tasks than other candidates ({} vs {})".format(
                    top["active_task_count"], most_tasks
                )
            )
        heaviest = max(c["workload_points"] for c in others)
        if heaviest > top["workload_points"]:
            reasons.append(
                "Lighter current workload ({} vs {} points)".format(
                    top["workload_points"], heaviest
                )
            )
        else:
            reasons.append(
                "Joint-lowest workload ({} points) with {} active task(s)".format(
                    top["workload_points"], top["active_task_count"]
                )
            )
    else:
        reasons.append(
            "Only eligible staff member ({} active task(s), {} workload points)".format(
                top["active_task_count"], top["workload_points"]
            )
        )
    return reasons
