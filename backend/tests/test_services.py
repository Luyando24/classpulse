from datetime import date, timedelta

from app.services import analytics as svc


def test_student_summary_metrics_goals_and_series(db, school):
    summary = svc.student_summary(db, school["amina"])
    assert summary["student"]["name"] == "Amina Banda"
    assert summary["student"]["class_name"] == "Grade 10A"
    assert summary["student"]["public_code"] and summary["student"]["student_number"] == "S0001"

    subjects = {s["subject"]: s for s in summary["subjects"]}
    assert list(subjects) == ["English", "Mathematics"]  # sorted by average descending
    maths = subjects["Mathematics"]
    assert maths["average"] == 61.0
    assert maths["latest"] == 52.0
    assert maths["lowest"] == 52.0
    assert maths["highest"] == 70.0
    assert maths["assessments"] == 4
    assert maths["trend"] == "declining"
    assert maths["below_pass_mark"] is False
    assert maths["goal"] == {"target_percent": 55.0, "gap": -6.0, "on_track": True}
    assert [p["pct"] for p in maths["series"]] == [70.0, 64.0, 58.0, 52.0]
    assert maths["series"][0]["held_on"] == (date.today() - timedelta(days=40)).isoformat()

    english = subjects["English"]
    assert english["average"] == 84.0
    assert english["trend"] == "improving"
    assert english["goal"] == {"target_percent": 90.0, "gap": 6.0, "on_track": False}

    assert summary["strengths"] == ["English", "Mathematics"]
    assert summary["areas_to_improve"] == []
    assert summary["weakest_subject"] == "Mathematics"


def test_student_summary_flags_below_pass_and_empty_term(db, school):
    summary = svc.student_summary(db, school["brian"])
    subjects = {s["subject"]: s for s in summary["subjects"]}
    assert subjects["Mathematics"]["below_pass_mark"] is True
    assert subjects["Mathematics"]["average"] == 45.2
    assert subjects["Mathematics"]["trend"] == "improving"
    assert subjects["English"]["below_pass_mark"] is False
    assert subjects["English"]["trend"] == "declining"
    assert summary["areas_to_improve"] == ["Mathematics"]
    assert summary["strengths"] == ["English"]
    assert summary["weakest_subject"] == "Mathematics"

    empty = svc.student_summary(db, school["amina"], term=2)
    assert empty["subjects"] == []
    assert empty["strengths"] == [] and empty["areas_to_improve"] == []
    assert empty["weakest_subject"] is None


def test_class_overview_with_and_without_subject_filter(db, school):
    class_a, maths = school["class_a"], school["maths"]
    overview = svc.class_overview(db, class_a.id, 1)
    assert overview["student_count"] == 3
    assert overview["graded_students"] == 3
    assert overview["average"] == 63.1
    assert overview["at_risk_count"] == 2  # Brian (maths) and Chanda (english)
    assert overview["improving_students"] == 2  # Amina (english) and Brian (maths)
    assert overview["declining_students"] == 2  # Amina (maths) and Brian (english)
    dist = {row["band"]: row["count"] for row in overview["distribution"]}
    assert dist == {"A": 0, "B": 2, "C": 0, "D": 0, "F": 1}
    comparison = {row["subject"]: row for row in overview["subject_comparison"]}
    assert comparison["Mathematics"]["students"] == 3
    assert comparison["Mathematics"]["average"] == 62.1
    assert comparison["Mathematics"]["pass_rate"] == 0.667
    assert comparison["Mathematics"]["assessments"] == 5
    assert comparison["English"]["average"] == 64.7
    assert comparison["English"]["pass_rate"] == 1.0
    assert comparison["English"]["assessments"] == 3

    maths_only = svc.class_overview(db, class_a.id, 1, subject_id=maths.id)
    assert maths_only["average"] == 62.1
    assert maths_only["at_risk_count"] == 1  # Brian only; Chanda's medium flag is English
    assert maths_only["improving_students"] == 1
    assert maths_only["declining_students"] == 1
    assert [row["subject"] for row in maths_only["subject_comparison"]] == ["Mathematics"]
    dist = {row["band"]: row["count"] for row in maths_only["distribution"]}
    assert dist == {"A": 1, "B": 0, "C": 1, "D": 0, "F": 1}


def test_class_overview_empty_class(db, school):
    overview = svc.class_overview(db, school["class_b"].id, 1)
    assert overview["at_risk_count"] == 1  # Dora's high prediction is in class B
    assert overview["graded_students"] == 1
    assert svc.class_overview(db, school["class_b"].id, 9)["average"] is None
    assert svc.class_overview(db, school["class_b"].id, 9)["at_risk_count"] == 0


def test_latest_predictions_uses_newest_row_and_filters(db, school):
    class_a, maths = school["class_a"], school["maths"]
    flagged = svc.latest_predictions(db, class_a.id, 1)
    assert {(r["student_number"], r["subject"]) for r in flagged} == {("S0002", "Mathematics"), ("S0003", "English")}
    for r in flagged:
        assert r["label"] in {"high", "medium"} and r["student_id"] != school["dora"].id
    assert flagged[0]["student_number"] == "S0002"
    assert flagged[0]["probability"] == 0.82
    assert flagged[0]["reasons"] == ["average so far is 44%", "scores are changing by +2.0 points per test"]
    assert flagged[0]["student_name"] == "Brian Phiri"
    assert flagged[0]["model_version"] == "risk-test-v1"

    maths_only = svc.latest_predictions(db, class_a.id, 1, subject_id=maths.id)
    assert [r["student_number"] for r in maths_only] == ["S0002"]
    everything = svc.latest_predictions(db, class_a.id, 1, labels=None)
    assert {r["label"] for r in everything} == {"low", "medium", "high"}
    assert len(everything) == 3


def test_student_risk_newest_per_subject(db, school):
    amina = school["amina"]
    risk = svc.student_risk(db, amina.id)
    assert [r["subject"] for r in risk] == ["Mathematics"]
    assert risk[0]["label"] == "low" and risk[0]["probability"] == 0.2
    brian_risk = svc.student_risk(db, school["brian"].id)
    assert brian_risk[0]["probability"] == 0.82
    assert svc.student_risk(db, amina.id, term=2) == []


def test_what_if_calculations(db, school):
    amina = school["amina"]
    result = svc.what_if(db, amina, "mathematics", 70)
    assert result["ok"] is True
    assert result["subject"] == "Mathematics"
    assert result["current_average"] == 61.0
    assert result["current_weight"] == 40.0
    assert result["current_weighted_points"] == 2440.0
    assert result["next_assessment"]["title"] == "Term test"
    assert result["next_assessment"]["weight"] == 20.0
    # (70 * 60 - 2440) / 20 = 88.0
    assert result["needed"] == 88.0
    assert result["reachable"] is True

    stretch = svc.what_if(db, amina, "Mathematics", 99)
    assert stretch["reachable"] is False
    assert stretch["needed"] == 175.0

    no_upcoming = svc.what_if(db, amina, "English", 90)
    assert no_upcoming["ok"] is False
    assert "no upcoming assessment" in no_upcoming["message"].lower()
    assert no_upcoming["current_average"] == 84.0

    missing = svc.what_if(db, amina, "History", 70)
    assert missing["ok"] is False
    assert "no grades found" in missing["message"].lower()


def test_class_subjects_scoped_by_teacher(db, school):
    class_a, teacher, teacher2 = school["class_a"], school["teacher"], school["teacher2"]
    assert [s["name"] for s in svc.class_subjects(db, class_a.id)] == ["English", "Mathematics"]
    assert [s["name"] for s in svc.class_subjects(db, class_a.id, teacher.id)] == ["English", "Mathematics"]
    assert [s["name"] for s in svc.class_subjects(db, class_a.id, teacher2.id)] == ["Mathematics"]
