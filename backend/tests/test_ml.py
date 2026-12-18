from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest
from sqlalchemy.orm import Session, sessionmaker

from app.db import Assessment, Attendance, Grade, RiskPrediction, SchoolClass, Student, Subject, User
from app.ml import pipeline, predict
from app.ml.fairness import group_report
from app.ml.features import FEATURES, build_features
from app.ml.train import train_and_save


def make_long_df(n_students=60, terms=(1, 2), subjects=("Mathematics", "English"), n_assess=8, seed=3):
    rng = np.random.default_rng(seed)
    rows = []
    student_id = 0
    for term in terms:
        for _ in range(n_students):
            student_id += 1
            for subject in subjects:
                ability = rng.normal(58, 14)
                drift = rng.normal(0, 1.5)
                early = [float(np.clip(ability + k * drift + rng.normal(0, 7), 0, 100)) for k in range(n_assess)]
                final = float(np.clip(np.mean(early) + rng.normal(0, 2), 0, 100))
                for k in range(n_assess):
                    rows.append(
                        {
                            "student_id": student_id,
                            "term": term,
                            "subject": subject,
                            "assess_idx": k,
                            "pct": early[k],
                            "attendance": rng.uniform(0.7, 1.0),
                            "final_pct": final,
                        }
                    )
    return pd.DataFrame(rows)


@pytest.fixture(scope="module")
def model_path(tmp_path_factory):
    path = tmp_path_factory.mktemp("models") / "risk_model.joblib"
    result = train_and_save(make_long_df(n_students=40, terms=(1, 2), seed=11), path)
    assert result["path"] == str(path)
    return path


def test_build_features_uses_only_pre_checkpoint_data():
    df = make_long_df(n_students=5, terms=(1,), subjects=("Mathematics",), seed=5)
    base = build_features(df, checkpoint=4, pass_mark=50.0)
    mutated = df.copy()
    mutated.loc[mutated["assess_idx"] >= 4, "pct"] = 0.0
    after = build_features(mutated, checkpoint=4, pass_mark=50.0)
    pd.testing.assert_frame_equal(base[FEATURES], after[FEATURES])
    assert set(FEATURES) <= set(base.columns)
    assert "at_risk" in base.columns
    assert len(base) == 5
    assert (base["at_risk"] == (base["final_pct"] < 50.0).astype(int)).all()

    unlabeled = build_features(df, checkpoint=4, with_labels=False)
    assert "at_risk" not in unlabeled.columns
    assert "final_pct" not in unlabeled.columns


def test_build_features_single_grade_gets_zero_std_and_slope():
    df = make_long_df(n_students=3, terms=(1,), subjects=("Mathematics",), seed=6)
    sparse = df.groupby("student_id").head(1).reset_index(drop=True)
    feats = build_features(sparse, checkpoint=4, with_labels=False)
    assert (feats["std_pct"] == 0.0).all()
    assert (feats["slope"] == 0.0).all()
    assert (feats["last_pct"] == feats["avg_pct"]).all()
    assert (feats["min_pct"] == feats["avg_pct"]).all()


def test_train_and_save_compares_models_and_writes_bundle(model_path):
    result = train_and_save(make_long_df(n_students=40, terms=(1, 2), seed=11), model_path)
    table = result["results"]
    assert list(table["model"]) == ["baseline_rule", "logistic", "random_forest", "grad_boost"]
    assert table["roc_auc"].notna().all()
    assert {"accuracy", "precision", "recall", "f1"}.issubset(table.columns)
    assert result["best"] in {"logistic", "random_forest", "grad_boost"}

    bundle = predict.load_bundle(model_path)
    assert {"model", "features", "threshold", "version", "background"} <= set(bundle)
    assert bundle["features"] == FEATURES
    assert 0.0 <= bundle["threshold"] <= 1.0
    assert bundle["version"] == "risk-" + result["best"] + "-v1"
    assert len(bundle["background"]) <= 100


def test_train_requires_two_terms(model_path, tmp_path):
    with pytest.raises(ValueError):
        train_and_save(make_long_df(n_students=10, terms=(1,), seed=2), tmp_path / "x.joblib")


def test_predict_with_reasons_returns_labels_and_reasons(model_path):
    feats = pd.DataFrame(
        [
            {"avg_pct": 35, "last_pct": 30, "min_pct": 25, "std_pct": 6, "slope": -3.0, "attendance": 0.7},
            {"avg_pct": 88, "last_pct": 90, "min_pct": 84, "std_pct": 3, "slope": 1.0, "attendance": 1.0},
        ]
    )
    out = predict.predict_with_reasons(feats, model_path=model_path)
    assert len(out) == 2
    for res in out:
        assert 0.0 <= res["probability"] <= 1.0
        assert res["label"] in {"low", "medium", "high"}
        assert isinstance(res["top_factors"], list) and len(res["top_factors"]) <= 3
        assert res["model_version"].startswith("risk-")
    assert set(out[0]) == {"probability", "label", "top_factors", "model_version"}
    assert out[0]["probability"] >= out[1]["probability"]
    assert predict.predict_with_reasons(feats.iloc[0:0], model_path=model_path) == []


def test_predict_missing_artifact_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        predict.predict_with_reasons(
            pd.DataFrame([{"avg_pct": 40, "last_pct": 40, "min_pct": 40, "std_pct": 0, "slope": 0, "attendance": 0.9}]),
            model_path=tmp_path / "missing.joblib",
        )


def test_label_for_thresholds():
    assert predict.label_for(0.9, 0.62) == "high"
    assert predict.label_for(0.7, 0.62) == "high"
    assert predict.label_for(0.5, 0.62) == "medium"
    assert predict.label_for(0.2, 0.62) == "low"


def test_describe_templates():
    assert predict.describe("avg_pct", 44.2) == "average so far is 44%"
    assert predict.describe("slope", -3.1) == "scores are changing by -3.1 points per test"
    assert predict.describe("attendance", 0.78) == "attendance is 78%"


def test_group_report_fairness_metrics():
    df = pd.DataFrame(
        {
            "group": ["A", "A", "A", "A", "B", "B", "B", "B"],
            "at_risk": [1, 1, 0, 0, 1, 0, 0, 0],
        }
    )
    y_pred = [1, 0, 1, 0, 1, 0, 0, 1]
    table = group_report(df, y_pred, "group").set_index("group")
    assert table.loc["A", "n"] == 4
    assert table.loc["A", "recall"] == 0.5
    assert table.loc["A", "false_positive_rate"] == 0.5
    assert table.loc["A", "flag_rate"] == 0.5
    assert table.loc["B", "recall"] == 1.0
    assert table.loc["B", "false_positive_rate"] == round(1 / 3, 3)
    assert table.loc["B", "flag_rate"] == 0.5


def _seed_class(db: Session):
    teacher = User(email="t@example.com", password_hash="x", role="teacher", display_name="Ms Teacher")
    class_ = SchoolClass(name="Grade 10A", year=2026)
    subject = Subject(name="Mathematics", pass_mark=50.0)
    db.add_all([teacher, class_, subject])
    db.flush()
    students = []
    for i in range(1, 5):
        user = User(email=f"s{i}@example.com", password_hash="x", role="student", display_name=f"Student {i}")
        db.add(user)
        db.flush()
        stu = Student(user_id=user.id, class_id=class_.id, student_number=f"S{i:04d}")
        db.add(stu)
        students.append(stu)
    db.flush()
    start = date.today() - timedelta(days=30)
    assessments = []
    for k in range(5):
        a = Assessment(
            subject_id=subject.id, class_id=class_.id, title=f"Test {k + 1}", kind="test",
            max_score=100, weight=10, held_on=start + timedelta(days=k * 7), term=1,
        )
        db.add(a)
        db.flush()
        assessments.append(a)
    base_scores = {0: 60, 1: [80, 76, 72, 68, 64], 2: [40, 42, 44, 46, 48], 3: [70, 72, 71, 73, 72]}
    for idx, stu in enumerate(students):
        scores = base_scores[idx] if isinstance(base_scores[idx], list) else [base_scores[idx]] * 5
        for a, score in zip(assessments, scores):
            db.add(Grade(student_id=stu.id, assessment_id=a.id, score=score, entered_by=teacher.id))
    db.commit()
    return class_, subject, students, assessments


def test_refresh_predictions_writes_and_appends(db, model_path):
    class_, subject, students, assessments = _seed_class(db)
    first = pipeline.refresh_predictions(db, class_.id, 1, model_path=model_path)
    assert first == len(students)
    rows = db.query(RiskPrediction).all()
    assert len(rows) == first
    for row in rows:
        assert 0.0 <= row.probability <= 1.0
        assert row.label in {"low", "medium", "high"}
        assert isinstance(row.top_factors["reasons"], list)
        assert row.model_version.startswith("risk-")
        assert row.subject_id == subject.id and row.term == 1

    second = pipeline.refresh_predictions(db, class_.id, 1, model_path=model_path)
    assert second == first
    assert db.query(RiskPrediction).count() == first + second


def test_refresh_predictions_without_artifact_is_noop(db, tmp_path):
    class_, subject, students, assessments = _seed_class(db)
    count = pipeline.refresh_predictions(db, class_.id, 1, model_path=tmp_path / "missing.joblib")
    assert count == 0
    assert db.query(RiskPrediction).count() == 0


def test_refresh_predictions_skips_pairs_with_fewer_than_three_grades(db, model_path):
    class_, subject, students, assessments = _seed_class(db)
    subject2 = Subject(name="Science", pass_mark=50.0)
    db.add(subject2)
    db.flush()
    short_user = User(email="short@example.com", password_hash="x", role="student", display_name="Short")
    db.add(short_user)
    db.flush()
    short = Student(user_id=short_user.id, class_id=class_.id, student_number="S9999")
    db.add(short)
    db.flush()
    teacher_id = db.query(Grade.entered_by).first()[0]
    for a in assessments[:2]:
        a2 = Assessment(
            subject_id=subject2.id, class_id=class_.id, title=a.title, kind="test",
            max_score=100, weight=10, held_on=a.held_on, term=1,
        )
        db.add(a2)
        db.flush()
        db.add(Grade(student_id=short.id, assessment_id=a2.id, score=40, entered_by=teacher_id))
    db.commit()
    count = pipeline.refresh_predictions(db, class_.id, 1, model_path=model_path)
    assert count == len(students)
    pairs = {(r.student_id, r.subject_id) for r in db.query(RiskPrediction).all()}
    assert (short.id, subject2.id) not in pairs
    assert all(sid == subject.id for _, sid in pairs)


def test_class_long_df_defaults_attendance_to_neutral_value(db):
    class_, subject, students, assessments = _seed_class(db)
    df = pipeline.class_long_df(db, class_.id, 1)
    assert len(df) > 0
    assert set(df["attendance"].unique()) == {pipeline.DEFAULT_ATTENDANCE}
    assert (df["assess_idx"].sort_values().values == sorted(list(range(5)) * len(students))).all()


def test_class_long_df_uses_attendance_table_when_present(db):
    class_, subject, students, assessments = _seed_class(db)
    stu = students[0]
    d = date.today() - timedelta(days=5)
    db.add_all(
        [
            Attendance(student_id=stu.id, subject_id=subject.id, date=d, present=True),
            Attendance(student_id=stu.id, subject_id=subject.id, date=d + timedelta(days=1), present=False),
        ]
    )
    db.commit()
    df = pipeline.class_long_df(db, class_.id, 1)
    mine = df[df["student_id"] == stu.id]
    assert (mine["attendance"] == 0.5).all()
    others = df[df["student_id"] != stu.id]
    assert (others["attendance"] == pipeline.DEFAULT_ATTENDANCE).all()
