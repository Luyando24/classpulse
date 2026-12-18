import numpy as np
import pandas as pd

SUMMARY_COLUMNS = [
    "subject",
    "average",
    "latest",
    "lowest",
    "highest",
    "assessments",
    "trend_points_per_test",
    "trend",
    "below_pass_mark",
]

GRADE_BANDS = ("A", "B", "C", "D", "F")


def weighted_average(pcts, weights):
    pcts = np.asarray(pcts, dtype=float)
    weights = np.asarray(weights, dtype=float)
    if len(pcts) == 0 or weights.sum() == 0:
        return None
    return float((pcts * weights).sum() / weights.sum())


def trend_slope(pcts):
    """Percentage points gained or lost per assessment (linear fit)."""
    pcts = np.asarray(pcts, dtype=float)
    if len(pcts) < 3:
        return 0.0
    x = np.arange(len(pcts))
    slope, _ = np.polyfit(x, pcts, 1)
    return float(slope)


def trend_label(slope, threshold=2.0):
    if slope <= -threshold:
        return "declining"
    if slope >= threshold:
        return "improving"
    return "stable"


def grade_band(pct, pass_mark=50.0):
    if pct is None:
        return None
    if pct >= 80:
        return "A"
    if pct >= 70:
        return "B"
    if pct >= 60:
        return "C"
    if pct >= pass_mark:
        return "D"
    return "F"


def subject_summary(df: pd.DataFrame, pass_mark: float = 50.0) -> pd.DataFrame:
    """df columns: subject, pct, weight, held_on. One row per subject."""
    if df is None or df.empty:
        return pd.DataFrame(columns=SUMMARY_COLUMNS)
    out = []
    for subject, g in df.sort_values("held_on", kind="stable").groupby("subject"):
        avg = weighted_average(g["pct"], g["weight"])
        slope = trend_slope(g["pct"].tolist())
        out.append(
            {
                "subject": subject,
                "average": round(avg, 1) if avg is not None else None,
                "latest": round(float(g["pct"].iloc[-1]), 1),
                "lowest": round(float(g["pct"].min()), 1),
                "highest": round(float(g["pct"].max()), 1),
                "assessments": int(len(g)),
                "trend_points_per_test": round(slope, 2),
                "trend": trend_label(slope),
                "below_pass_mark": bool(avg is not None and avg < pass_mark),
            }
        )
    return pd.DataFrame(out, columns=SUMMARY_COLUMNS).sort_values("average", kind="stable").reset_index(drop=True)


def score_needed(current_weighted_points, current_weight, next_weight, target_pct):
    """Percentage needed on the next assessment to reach target_pct overall.

    current_weighted_points = sum(pct * weight) of completed assessments.
    """
    if next_weight <= 0:
        return {"needed": None, "reachable": False, "note": "no remaining weight"}
    needed = (target_pct * (current_weight + next_weight) - current_weighted_points) / next_weight
    return {
        "needed": round(float(max(needed, 0.0)), 1),
        "reachable": bool(needed <= 100),
        "note": "already above target" if needed <= 0 else "",
    }
