"""Workload & Surge Forecasting - proactive department surge alerts (FR-10).

SRS link: FR-10 (the supervisor dashboard shall show staff availability,
workload, Fatigue Score risk indicators, pending requests and AI-forecasted
workload surge alerts). Part 5 of the project document calls this model
"Workload & Surge Forecasting (Time-Series Forecasting, e.g. Prophet or LSTM)".

WHAT THIS MODEL IS, HONESTLY
The document explicitly allows a prototype trained or evaluated on a simulated
dataset. This is a deterministic seasonal-profile model over simulated data. It
is NOT a trained Prophet or LSTM: there are no learned weights, no real hospital
case volumes and no ML library anywhere in this file. It reproduces the shape a
short-term forecasting model produces, and it is fully explainable:

    hourly_volume(day, hour) = BASE_HOURLY_VOLUME
                               * HOUR_SHAPE[hour]        # typical ED daily curve
                               * DAY_FACTOR[weekday]     # weekday / weekend level
                               * (1 + NOISE_SPREAD * seeded_noise(day, hour))

seeded_noise() is a hash of the date and the hour, so the simulated case volume
is reproducible: the same hour always returns the same number, and the series
looks like a real one instead of a straight line.

The forecast for the next FORECAST_HORIZON_HOURS hours is the same profile
evaluated forward. Two conditions raise a surge alert:
  * the forecast is at least SURGE_THRESHOLD_PCT above the last two hours, or
  * the predicted volume is above the department's capacity for the next hour,
where capacity = on-duty staff x CASES_PER_STAFF_PER_HOUR. The staffing
recommendation is derived from the gap between the predicted volume and that
capacity, so it follows from the model instead of being a fixed sentence.
"""

import hashlib
import os
from datetime import datetime, timedelta

# ---------------------------------------------------------------------------
# CONFIGURATION BLOCK - every tunable constant of the model lives here.
# ---------------------------------------------------------------------------
BASE_HOURLY_VOLUME = 15.0          # cases per hour at shape factor 1.0

# Relative case volume for each hour of the day (00:00 .. 23:00). Emergency
# departments are quiet before dawn and busiest in the late afternoon/evening.
HOUR_SHAPE = [
    0.62, 0.50, 0.42, 0.38, 0.36, 0.40, 0.50, 0.62,
    0.74, 0.82, 0.88, 0.92, 0.94, 0.92, 0.94, 0.98,
    1.06, 1.16, 1.26, 1.30, 1.22, 1.04, 0.86, 0.72,
]

# Monday = 0 .. Sunday = 6.
DAY_FACTOR = [1.06, 1.02, 1.00, 1.00, 1.04, 1.14, 1.12]

NOISE_SPREAD = 0.10                # +/-10% seeded variation around the profile
HISTORY_HOURS = 6                  # hours of recorded volume shown behind "now"
FORECAST_HORIZON_HOURS = 2         # the document asks for the next 2 hours
SURGE_THRESHOLD_PCT = 25.0         # forecast rise that counts as a surge
MIN_ALERT_VOLUME_SHARE = 0.60      # ... only once volume is this share of capacity
ELEVATED_THRESHOLD_PCT = 12.0      # forecast rise worth flagging as elevated
CASES_PER_STAFF_PER_HOUR = 2.5     # capacity assumption used for staffing advice
ALERT_COOLDOWN_HOURS = 2

MODEL_NOTE = (
    "Deterministic prototype time-series model over a seeded simulated case-volume "
    "profile (seasonal hour curve, weekday factor, reproducible variation). No trained "
    "Prophet/LSTM weights and no real hospital data."
)

# Demo aid only: pins the hour the simulated profile is evaluated at, so the surge
# alert can be demonstrated in a viva at any time of day. It changes nothing else.
_DEMO_HOUR = os.environ.get("CARESHIFT_FORECAST_HOUR", "").strip()


def _demo_now(now):
    if not _DEMO_HOUR:
        return now
    try:
        hour = int(_DEMO_HOUR)
    except ValueError:
        return now
    if 0 <= hour <= 23:
        return now.replace(hour=hour, minute=0, second=0, microsecond=0)
    return now


def seeded_noise(day, hour):
    """Reproducible pseudo-random variation in [-1, 1] for one date and hour."""
    key = "{}-{:02d}".format(day.isoformat(), hour).encode("utf-8")
    digest = hashlib.sha256(key).digest()
    value = int.from_bytes(digest[:4], "big") / float(0xFFFFFFFF)
    return (value * 2.0) - 1.0


def hourly_volume(day, hour):
    """Simulated case volume for one hour of one day."""
    shape = HOUR_SHAPE[hour % 24]
    day_factor = DAY_FACTOR[day.weekday()]
    noise = 1.0 + NOISE_SPREAD * seeded_noise(day, hour)
    return round(BASE_HOURLY_VOLUME * shape * day_factor * noise, 1)


def capacity_per_hour(on_duty_count):
    """Cases per hour the department can absorb with the staff on duty now."""
    return round(max(on_duty_count, 1) * CASES_PER_STAFF_PER_HOUR, 1)


def _hour_label(day, hour):
    stamp = day.replace(hour=hour % 24)
    if hour >= 24:
        stamp = stamp + timedelta(days=1)
    return stamp.strftime("%H:00")


def forecast(now=None, on_duty_count=0):
    """Build the department surge forecast.

    Returns a dict with the series to draw, the predicted change for the next
    two hours, the capacity comparison and the staffing recommendation.
    """
    now = _demo_now(now or datetime.now())
    capacity = capacity_per_hour(on_duty_count)

    # Hours behind "now": the current hour and the two before it.
    recent = []
    for offset in range(FORECAST_HORIZON_HOURS, -1, -1):
        moment = now - timedelta(hours=offset)
        recent.append({
            "hour": moment.hour,
            "label": _hour_label(moment, moment.hour),
            "value": hourly_volume(moment.date(), moment.hour),
        })

    # The next two hours, from the same profile evaluated forward.
    ahead = []
    for offset in range(1, FORECAST_HORIZON_HOURS + 1):
        moment = now + timedelta(hours=offset)
        ahead.append({
            "hour": moment.hour,
            "label": _hour_label(moment, moment.hour),
            "value": hourly_volume(moment.date(), moment.hour),
        })

    # The change is measured against the last two hours, not the current one.
    window = recent[-FORECAST_HORIZON_HOURS:] or recent
    recent_avg = sum(row["value"] for row in window) / float(len(window))
    forecast_avg = sum(row["value"] for row in ahead) / float(len(ahead))
    change_pct = ((forecast_avg - recent_avg) / recent_avg * 100.0) if recent_avg else 0.0
    peak = max(ahead, key=lambda row: row["value"])

    over_capacity = peak["value"] > capacity
    # A large percentage rise from a very low night-time base is not a surge, so
    # the percentage rule only counts once the forecast volume is meaningful.
    pct_trigger = (change_pct >= SURGE_THRESHOLD_PCT
                   and forecast_avg >= capacity * MIN_ALERT_VOLUME_SHARE)
    triggered = pct_trigger or over_capacity
    if triggered:
        level, tone = "Surge", "red"
    elif ((change_pct >= ELEVATED_THRESHOLD_PCT
           and forecast_avg >= capacity * MIN_ALERT_VOLUME_SHARE)
          or peak["value"] > capacity * 0.85):
        level, tone = "Elevated", "orange"
    else:
        level, tone = "Normal", "green"

    gap = max(0.0, peak["value"] - capacity)
    extra_staff = int(-(-gap // CASES_PER_STAFF_PER_HOUR)) if gap > 0 else 0

    if triggered:
        recommendation = (
            "Prepare {} backup nurse{} for {} and hold non-urgent breaks for the next "
            "{} hours.".format(
                extra_staff or 1, "" if extra_staff == 1 else "s",
                peak["label"], FORECAST_HORIZON_HOURS)
        )
        if extra_staff == 0:
            recommendation = (
                "Hold non-urgent breaks and keep {} staff free for {}; the forecast rise "
                "is above the alert threshold.".format(
                    max(1, int(round(capacity / CASES_PER_STAFF_PER_HOUR * 0.2))),
                    peak["label"])
            )
        if over_capacity and not pct_trigger:
            message = (
                "AI Surge Alert: forecast above capacity in the next {hours} hours "
                "({peak} cases/h at {peak_label} against {capacity} cases/h with the staff "
                "on duty, {sign}{pct:.0f}% on the last two hours). {recommendation}".format(
                    hours=FORECAST_HORIZON_HOURS, peak=peak["value"],
                    peak_label=peak["label"], capacity=capacity,
                    sign="+" if change_pct >= 0 else "", pct=change_pct,
                    recommendation=recommendation)
            )
        else:
            message = (
                "AI Surge Alert: expected {sign}{pct:.0f}% emergency surge in the next "
                "{hours} hours (peak {peak} cases/h at {peak_label}). {recommendation}".format(
                    sign="+" if change_pct >= 0 else "",
                    pct=change_pct, hours=FORECAST_HORIZON_HOURS,
                    peak=peak["value"], peak_label=peak["label"],
                    recommendation=recommendation)
            )
    else:
        recommendation = (
            "No surge expected in the next {} hours. Forecast {forecast:.1f} cases/h "
            "against capacity {capacity:.1f} cases/h.".format(
                FORECAST_HORIZON_HOURS, forecast=forecast_avg, capacity=capacity)
        )
        message = ""

    series = []
    for row in recent:
        series.append((row["label"], row["value"], "blue"))
    for row in ahead:
        series.append((row["label"] + " (forecast)", row["value"], tone))
    maximum = max([value for _, value, _ in series] + [capacity]) or 1

    return {
        "now": now,
        "recent": recent,
        "ahead": ahead,
        "recent_avg": round(recent_avg, 1),
        "forecast_avg": round(forecast_avg, 1),
        "change_pct": round(change_pct, 1),
        "capacity": capacity,
        "on_duty": on_duty_count,
        "peak": peak,
        "level": level,
        "tone": tone,
        "triggered": triggered,
        "over_capacity": over_capacity,
        "extra_staff": extra_staff,
        "recommendation": recommendation,
        "message": message,
        "series": series,
        "series_max": maximum,
        "threshold_pct": SURGE_THRESHOLD_PCT,
        "min_alert_volume": round(capacity * MIN_ALERT_VOLUME_SHARE, 1),
        "pct_trigger": pct_trigger,
        "horizon_hours": FORECAST_HORIZON_HOURS,
        "model_note": MODEL_NOTE,
    }
