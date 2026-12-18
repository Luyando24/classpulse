import pandas as pd

from app.analytics import (
    SUMMARY_COLUMNS,
    grade_band,
    score_needed,
    subject_summary,
    trend_label,
    trend_slope,
    weighted_average,
)


def test_score_needed_matches_hand_calculation():
    result = score_needed(62 * 40, 40, 20, 70)
    assert result["needed"] == 86.0
    assert result["reachable"] is True
    assert result["note"] == ""


def test_score_needed_flags_unreachable_targets():
    result = score_needed(30 * 40, 40, 10, 90)
    assert result["reachable"] is False


def test_score_needed_already_above_target_and_no_weight():
    result = score_needed(90 * 40, 40, 10, 70)
    assert result["needed"] == 0.0
    assert result["reachable"] is True
    assert result["note"] == "already above target"

    blocked = score_needed(100, 10, 0, 70)
    assert blocked == {"needed": None, "reachable": False, "note": "no remaining weight"}


def test_weighted_average():
    assert round(weighted_average([50, 80], [1, 3]), 1) == 72.5
    assert weighted_average([], []) is None
    assert weighted_average([50, 80], [0, 0]) is None


def test_trend_labels():
    assert trend_label(trend_slope([70, 64, 58, 52])) == "declining"
    assert trend_label(trend_slope([50, 55, 60, 66])) == "improving"
    assert trend_label(trend_slope([60, 61, 60, 61])) == "stable"
    assert trend_slope([80, 20]) == 0.0


def test_grade_band():
    assert grade_band(85) == "A"
    assert grade_band(72) == "B"
    assert grade_band(61) == "C"
    assert grade_band(50) == "D"
    assert grade_band(49.9) == "F"
    assert grade_band(45, pass_mark=40) == "D"
    assert grade_band(None) is None


def test_subject_summary_handles_dates_out_of_order():
    df = pd.DataFrame(
        {
            "subject": ["Mathematics"] * 4 + ["English"] * 2,
            "pct": [70, 52, 64, 58, 80, 90],
            "weight": [10, 10, 10, 20, 10, 10],
            "held_on": pd.to_datetime(
                ["2026-01-08", "2026-01-22", "2026-01-15", "2026-01-29", "2026-01-10", "2026-01-20"]
            ),
        }
    )
    summary = subject_summary(df, pass_mark=50.0).set_index("subject")
    assert list(summary.columns) == SUMMARY_COLUMNS[1:]
    maths = summary.loc["Mathematics"]
    expected_avg = (70 * 10 + 64 * 10 + 52 * 10 + 58 * 20) / 50
    assert maths["average"] == round(expected_avg, 1)
    assert maths["latest"] == 58.0
    assert maths["lowest"] == 52.0
    assert maths["highest"] == 70.0
    assert maths["assessments"] == 4
    assert maths["trend"] == "declining"
    assert bool(maths["below_pass_mark"]) is False
    english = summary.loc["English"]
    assert english["assessments"] == 2
    assert english["trend"] == "stable"
    # sorted by average ascending: Mathematics (59.6) before English (85.0)
    assert list(summary.index) == ["Mathematics", "English"]


def test_subject_summary_empty_input():
    empty = subject_summary(pd.DataFrame(columns=["subject", "pct", "weight", "held_on"]))
    assert empty.empty
    assert list(empty.columns) == SUMMARY_COLUMNS
