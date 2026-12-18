import logging

import pandas as pd
from sqlalchemy.orm import Session

from app.db import Assessment, Attendance, Grade, RiskPrediction, Student, Subject
from app.ml import predict
from app.ml.features import build_features

logger = logging.getLogger(__name__)

DEFAULT_ATTENDANCE = 0.9
MIN_GRADES = 3


def class_long_df(db: Session, class_id: int, term: int) -> pd.DataFrame:
    q = (
        db.query(
            Grade.student_id,
            Subject.id,
            Subject.name,
            Assessment.id,
            Assessment.held_on,
            Grade.score,
            Assessment.max_score,
        )
        .join(Assessment, Grade.assessment_id == Assessment.id)
        .join(Subject, Assessment.subject_id == Subject.id)
        .join(Student, Grade.student_id == Student.id)
        .filter(Student.class_id == class_id, Assessment.term == term)
    )
    df = pd.DataFrame(
        q.all(),
        columns=["student_id", "subject_id", "subject", "assessment_id", "held_on", "score", "max_score"],
    )
    if df.empty:
        return df
    df["pct"] = df["score"] / df["max_score"] * 100
    df = df.sort_values(["held_on", "assessment_id", "student_id"], kind="stable").reset_index(drop=True)
    df["assess_idx"] = df.groupby(["student_id", "subject"]).cumcount()
    df["term"] = term

    att_rows = (
        db.query(Attendance.student_id, Attendance.subject_id, Attendance.present)
        .join(Student, Attendance.student_id == Student.id)
        .filter(Student.class_id == class_id)
        .all()
    )
    if not att_rows:
        df["attendance"] = DEFAULT_ATTENDANCE
    else:
        att = pd.DataFrame(att_rows, columns=["student_id", "subject_id", "present"])
        rates = att.groupby(["student_id", "subject_id"])["present"].mean().rename("attendance").reset_index()
        df = df.merge(rates, on=["student_id", "subject_id"], how="left")
        df["attendance"] = df["attendance"].fillna(DEFAULT_ATTENDANCE)
    return df


def refresh_predictions(db: Session, class_id: int, term: int, model_path=None) -> int:
    df = class_long_df(db, class_id, term)
    if df.empty:
        return 0
    counts = df.groupby(["student_id", "subject"]).size().rename("n").reset_index()
    df = df.merge(counts, on=["student_id", "subject"])
    df = df[df["n"] >= MIN_GRADES]
    if df.empty:
        return 0
    feats = build_features(df, checkpoint=4, with_labels=False)
    try:
        results = predict.predict_with_reasons(feats, model_path=model_path)
    except FileNotFoundError as exc:
        logger.warning("Skipping prediction refresh: %s", exc)
        return 0
    subject_ids = df.drop_duplicates("subject").set_index("subject")["subject_id"].to_dict()
    for (_, row), res in zip(feats.iterrows(), results):
        db.add(
            RiskPrediction(
                student_id=int(row["student_id"]),
                subject_id=int(subject_ids[row["subject"]]),
                term=int(row["term"]),
                probability=res["probability"],
                label=res["label"],
                top_factors={"reasons": res["top_factors"]},
                model_version=res["model_version"],
            )
        )
    db.commit()
    return len(results)
