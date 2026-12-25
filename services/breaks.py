"""Break lifecycle (BR-11).

    Pending -> Approved -> Active -> Completed
    Pending -> Rejected

Approving a request does NOT change availability. The staff member starts the
break, and only then does availability become On Break. Ending the break sets
the last-break timestamp that the fatigue model reads.
"""

from datetime import datetime

import data
from security import to_str

# ---------------------------------------------------------------------------
# CONFIGURATION BLOCK
# ---------------------------------------------------------------------------
MAX_BREAK_INTERVAL_HOURS = 4.0   # a break counts as delayed after this many hours
DELAYED_BREAK_ALERT_COOLDOWN_HOURS = 6


class BreakError(Exception):
    """Raised when a break action is not allowed in the current state."""


def approve(request_id, actor):
    row = data.get_break_request(request_id)
    if row is None:
        raise BreakError("That break request does not exist.")
    if row["status"] != "Pending":
        raise BreakError("That request is already {}.".format(row["status"].lower()))
    data.execute(
        "UPDATE break_request SET status = 'Approved', decided_by_id = ?, decided_at = ?"
        " WHERE id = ?", (actor["id"], to_str(datetime.now()), row["id"]),
    )
    data.log_audit(actor, "Break approved", "break_request", row["id"],
                   "{}: {} minute break".format(row["staff_name"], row["requested_minutes"] or 0))
    data.create_notification(
        data.user_id_for_staff(row["staff_id"]), "Request decision",
        "Your break request was approved. Start the break when the department allows it.",
        "/me/breaks",
    )
    return row


def reject(request_id, actor, reason=""):
    row = data.get_break_request(request_id)
    if row is None:
        raise BreakError("That break request does not exist.")
    if row["status"] != "Pending":
        raise BreakError("That request is already {}.".format(row["status"].lower()))
    data.execute(
        "UPDATE break_request SET status = 'Rejected', decided_by_id = ?, decided_at = ?"
        " WHERE id = ?", (actor["id"], to_str(datetime.now()), row["id"]),
    )
    data.log_audit(actor, "Break request rejected", "break_request", row["id"],
                   "{}: {}".format(row["staff_name"], reason or "no reason given"))
    data.create_notification(
        data.user_id_for_staff(row["staff_id"]), "Request decision",
        "Your break request was rejected. {}".format(reason or "").strip(), "/me/breaks",
    )
    return row


def start(request_id, actor):
    row = data.get_break_request(request_id)
    if row is None:
        raise BreakError("That break request does not exist.")
    if row["status"] != "Approved":
        raise BreakError("Only an approved break can be started.")
    if data.active_break_for_staff(row["staff_id"]):
        raise BreakError("That staff member is already on a break.")
    now = datetime.now()
    data.execute(
        "UPDATE break_request SET status = 'Active', actual_start_at = ? WHERE id = ?",
        (to_str(now), row["id"]),
    )
    # Only now does availability become On Break.
    data.execute("UPDATE staff SET on_break = 1 WHERE id = ?", (row["staff_id"],))
    data.log_audit(actor, "Break started", "break_request", row["id"], row["staff_name"])
    return row


def end(request_id, actor):
    row = data.get_break_request(request_id)
    if row is None:
        raise BreakError("That break request does not exist.")
    if row["status"] != "Active":
        raise BreakError("Only an active break can be ended.")
    now = datetime.now()
    data.execute(
        "UPDATE break_request SET status = 'Completed', actual_end_at = ? WHERE id = ?",
        (to_str(now), row["id"]),
    )
    data.execute(
        "UPDATE staff SET on_break = 0, last_break_at = ? WHERE id = ?",
        (to_str(now), row["staff_id"]),
    )
    data.log_audit(actor, "Break ended", "break_request", row["id"], row["staff_name"])
    return row


def delayed_break_staff(now=None):
    """On-duty staff who have gone longer than the configured interval without a break."""
    now = now or datetime.now()
    from services import fatigue

    delayed = []
    for staff in data.all_staff():
        if not staff["on_duty"] or staff["on_break"]:
            continue
        hours = fatigue.hours_since_last_break(staff, now)
        if hours >= MAX_BREAK_INTERVAL_HOURS:
            delayed.append((staff, hours))
    return delayed


def elapsed_minutes(row, now=None):
    now = now or datetime.now()
    started = data.parse_or_none(row["actual_start_at"])
    if started is None:
        return None
    ended = data.parse_or_none(row["actual_end_at"]) or now
    return max(0, int((ended - started).total_seconds() // 60))
