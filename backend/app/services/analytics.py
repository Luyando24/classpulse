from datetime import date

import numpy as np
import pandas as pd
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.analytics import GRADE_BANDS, grade_band, score_needed, trend_label, trend_slope, weighted_average
from app.config import settings
from app.db import Assessment, Enrolment, Goal, Grade, RiskPrediction, Student, Subject, User


def student_grades_df(db: Session, student_id: int, term: int | None = None) -> pd.DataFrame:
    q = (
        db.query(
            Grade.score,
            Assessment.max_score,
            Assessment.weight,
            Assessment.held_on,
            Assessment.term,
            Assessment.title,
            Assessment.kind,
            Subject.id,
            Subject.name,
            Subject.pass_mark,
            Assessment.id,
        )
        .join(Assessment, Grade.assessment_id == Assessment.id)
        .join(Subject, Assessment.subject_id == Subject.id)
        .filter(Grade.student_id == student_id)
    )
    if term is not None:
        q = q.filter(Assessment.term == term)
    rows = q.order_by(Assessment.held_on, Assessment.id).all()
    df = pd.DataFrame(
        rows,
        columns=[
            "score", "max_score", "weight", "held_on", "term", "title", "kind",
            "subject_id", "subject", "pass_mark", "assessment_id",
        ],
    )
    if not df.empty:
        df["pct"] = df["score"] / df["max_score"] * 100
    return df


def class_grades_df(
    db: Session, class_id: int, subject_id: int | None = None, term: int | None = None
) -> pd.DataFrame:
    q = (
        db.query(
            Grade.student_id,
            Student.student_number,
            User.display_name,
            Student.public_code,
            Subject.id,
            Subject.name,
            Subject.pass_mark,
            Assessment.id,
            Assessment.title,
            Assessment.kind,
            Assessment.held_on,
            Assessment.term,
            Assessment.weight,
            Assessment.max_score,
            Grade.score,
        )
        .join(Assessment, Grade.assessment_id == Assessment.id)
        .join(Subject, Assessment.subject_id == Subject.id)
        .join(Student, Grade.student_id == Student.id)
        .join(User, Student.user_id == User.id)
        .filter(Student.class_id == class_id)
    )
    if subject_id is not None:
        q = q.filter(Assessment.subject_id == subject_id)
    if term is not None:
        q = q.filter(Assessment.term == term)
    rows = q.order_by(Assessment.held_on, Assessment.id, Grade.student_id).all()
    df = pd.DataFrame(
        rows,
        columns=[
            "student_id", "student_number", "student_name", "public_code",
            "subject_id", "subject", "pass_mark",
            "assessment_id", "title", "kind", "held_on", "term", "weight", "max_score", "score",
        ],
    )
    if not df.empty:
        df["pct"] = df["score"] / df["max_score"] * 100
    return df


def class_subjects(db: Session, class_id: int, teacher_id: int | None = None) -> list[dict]:
    q = (
        db.query(Subject.id, Subject.name, Subject.pass_mark)
        .join(Enrolment, Enrolment.subject_id == Subject.id)
        .filter(Enrolment.class_id == class_id)
    )
    if teacher_id is not None:
        q = q.filter(Enrolment.teacher_id == teacher_id)
    rows = q.distinct().order_by(Subject.name).all()
    return [{"id": r.id, "name": r.name, "pass_mark": r.pass_mark} for r in rows]


def _goals_map(db: Session, student_id: int) -> dict[int, float]:
    rows = (
        db.query(Goal)
        .filter(Goal.student_id == student_id)
        .order_by(Goal.created_at.desc(), Goal.id.desc())
        .all()
    )
    goals = {}
    for goal in rows:
        goals.setdefault(goal.subject_id, goal.target_percent)
    return goals


def student_summary(db: Session, student: Student, term: int | None = None) -> dict:
    df = student_grades_df(db, student.id, term)
    goals = _goals_map(db, student.id)
    subjects_out = []
    if not df.empty:
        for subject, g in df.groupby("subject", sort=False):
            g = g.sort_values(["held_on", "assessment_id"], kind="stable")
            avg = weighted_average(g["pct"], g["weight"])
            slope = trend_slope(g["pct"].tolist())
            subject_id = int(g["subject_id"].iloc[0])
            pass_mark = float(g["pass_mark"].iloc[0])
            std = float(g["pct"].std(ddof=0)) if len(g) > 1 else 0.0
            goal_out = None
            target = goals.get(subject_id)
            if target is not None:
                goal_out = {
                    "target_percent": round(float(target), 1),
                    "gap": round(float(target) - avg, 1) if avg is not None else None,
                    "on_track": bool(avg is not None and avg >= target),
                }
            subjects_out.append(
                {
                    "subject": subject,
                    "subject_id": subject_id,
                    "pass_mark": pass_mark,
                    "average": round(avg, 1) if avg is not None else None,
                    "latest": round(float(g["pct"].iloc[-1]), 1),
                    "lowest": round(float(g["pct"].min()), 1),
                    "highest": round(float(g["pct"].max()), 1),
                    "std": round(std, 1),
                    "assessments": int(len(g)),
                    "trend_points_per_test": round(slope, 2),
                    "trend": trend_label(slope),
                    "below_pass_mark": bool(avg is not None and avg < pass_mark),
                    "goal": goal_out,
                    "series": [
                        {
                            "assessment_id": int(r.assessment_id),
                            "title": r.title,
                            "kind": r.kind,
                            "held_on": r.held_on.isoformat(),
                            "term": int(r.term),
                            "score": float(r.score),
                            "max_score": float(r.max_score),
                            "weight": float(r.weight),
                            "pct": round(float(r.pct), 1),
                        }
                        for r in g.itertuples()
                    ],
                }
            )
    subjects_out.sort(key=lambda s: (s["average"] is None, -(s["average"] or 0.0)))
    passing = [s for s in subjects_out if not s["below_pass_mark"] and s["average"] is not None]
    below = [s for s in subjects_out if s["below_pass_mark"]]
    below.sort(key=lambda s: s["average"])
    weakest = min((s for s in subjects_out if s["average"] is not None), key=lambda s: s["average"], default=None)
    return {
        "student": {
            "id": student.id,
            "name": student.user.display_name if student.user else None,
            "student_number": student.student_number,
            "public_code": student.public_code,
            "class_id": student.class_id,
            "class_name": student.school_class.name if student.school_class else None,
            "term": term,
        },
        "subjects": subjects_out,
        "strengths": [s["subject"] for s in passing[:3]],
        "areas_to_improve": [s["subject"] for s in below],
        "weakest_subject": weakest["subject"] if weakest else None,
    }


def student_risk(db: Session, student_id: int, term: int | None = None) -> list[dict]:
    q = db.query(RiskPrediction).filter(RiskPrediction.student_id == student_id)
    if term is not None:
        q = q.filter(RiskPrediction.term == term)
    rows = q.order_by(RiskPrediction.created_at.desc(), RiskPrediction.id.desc()).all()
    latest = {}
    for pred in rows:
        if pred.subject_id in latest:
            continue
        latest[pred.subject_id] = {
            "subject_id": pred.subject_id,
            "subject": pred.subject.name if pred.subject else None,
            "term": pred.term,
            "probability": round(float(pred.probability), 3),
            "label": pred.label,
            "reasons": (pred.top_factors or {}).get("reasons", []),
            "model_version": pred.model_version,
            "created_at": pred.created_at.isoformat() if pred.created_at else None,
        }
    out = list(latest.values())
    out.sort(key=lambda r: (-r["probability"], r["subject"] or ""))
    return out


def latest_predictions(
    db: Session,
    class_id: int,
    term: int,
    subject_id: int | None = None,
    labels: tuple[str, ...] | None = ("high", "medium"),
    student_id: int | None = None,
) -> list[dict]:
    q = (
        db.query(RiskPrediction, Student, User.display_name, Subject)
        .join(Student, RiskPrediction.student_id == Student.id)
        .join(User, Student.user_id == User.id)
        .join(Subject, RiskPrediction.subject_id == Subject.id)
        .filter(Student.class_id == class_id, RiskPrediction.term == term)
    )
    if subject_id is not None:
        q = q.filter(RiskPrediction.subject_id == subject_id)
    if student_id is not None:
        q = q.filter(RiskPrediction.student_id == student_id)
    rows = q.order_by(RiskPrediction.created_at.desc(), RiskPrediction.id.desc()).all()
    latest = {}
    for pred, stu, display_name, subject in rows:
        key = (stu.id, subject.id)
        if key in latest:
            continue
        latest[key] = {
            "student_id": stu.id,
            "student_number": stu.student_number,
            "student_name": display_name,
            "public_code": stu.public_code,
            "subject_id": subject.id,
            "subject": subject.name,
            "term": pred.term,
            "probability": round(float(pred.probability), 3),
            "label": pred.label,
            "reasons": (pred.top_factors or {}).get("reasons", []),
            "model_version": pred.model_version,
            "created_at": pred.created_at.isoformat() if pred.created_at else None,
        }
    out = list(latest.values())
    if labels is not None:
        out = [r for r in out if r["label"] in labels]
    out.sort(key=lambda r: (-r["probability"], r["student_number"], r["subject"]))
    return out


def class_overview(
    db: Session, class_id: int, term: int, subject_id: int | None = None, pass_mark: float | None = None
) -> dict:
    pass_mark = float(settings.PASS_MARK if pass_mark is None else pass_mark)
    df = class_grades_df(db, class_id, subject_id=subject_id, term=term)
    class_students = db.query(func.count(Student.id)).filter(Student.class_id == class_id).scalar() or 0
    distribution = [{"band": band, "count": 0} for band in GRADE_BANDS]
    subject_rows = []
    per_student = {}
    improving, declining = set(), set()
    if not df.empty:
        for student_id, g in df.groupby("student_id"):
            avg = weighted_average(g["pct"], g["weight"])
            if avg is not None:
                per_student[student_id] = avg
        for avg in per_student.values():
            band = grade_band(avg, pass_mark)
            next(row for row in distribution if row["band"] == band)["count"] += 1
        for subject, g in df.groupby("subject"):
            pm = float(g["pass_mark"].iloc[0])
            student_avgs = []
            for _, sg in g.groupby("student_id"):
                avg = weighted_average(sg["pct"], sg["weight"])
                if avg is not None:
                    student_avgs.append(avg)
            passed = sum(1 for avg in student_avgs if avg >= pm)
            subject_rows.append(
                {
                    "subject": subject,
                    "subject_id": int(g["subject_id"].iloc[0]),
                    "students": len(student_avgs),
                    "average": round(float(np.mean(student_avgs)), 1) if student_avgs else None,
                    "pass_rate": round(passed / len(student_avgs), 3) if student_avgs else None,
                    "assessments": int(g["assessment_id"].nunique()),
                }
            )
        subject_rows.sort(key=lambda r: r["subject"])
        for (student_id, _subject), g in df.groupby(["student_id", "subject"]):
            g = g.sort_values(["held_on", "assessment_id"], kind="stable")
            label = trend_label(trend_slope(g["pct"].tolist()))
            if label == "improving":
                improving.add(student_id)
            elif label == "declining":
                declining.add(student_id)
    flagged = latest_predictions(db, class_id, term, subject_id=subject_id, labels=("high", "medium"))
    avg_overall = round(float(np.mean(list(per_student.values()))), 1) if per_student else None
    return {
        "class_id": class_id,
        "term": term,
        "subject_id": subject_id,
        "student_count": int(class_students),
        "graded_students": len(per_student),
        "assessments": int(df["assessment_id"].nunique()) if not df.empty else 0,
        "average": avg_overall,
        "at_risk_count": len({r["student_id"] for r in flagged}),
        "improving_students": len(improving),
        "declining_students": len(declining),
        "distribution": distribution,
        "subject_comparison": subject_rows,
    }


def what_if(db: Session, student: Student, subject_name: str, target: float) -> dict:
    df = student_grades_df(db, student.id)
    df = df[df["subject"].str.lower() == (subject_name or "").strip().lower()]
    if df.empty:
        return {
            "ok": False,
            "message": "No grades found for that subject, so no calculation is possible.",
        }
    subject = str(df["subject"].iloc[0])
    subject_id = int(df["subject_id"].iloc[0])
    cw = float(df["weight"].sum())
    cp = float((df["pct"] * df["weight"]).sum())
    current_avg = round(cp / cw, 1) if cw else None
    nxt = (
        db.query(Assessment)
        .filter(
            Assessment.subject_id == subject_id,
            Assessment.class_id == student.class_id,
            Assessment.held_on >= date.today(),
        )
        .order_by(Assessment.held_on, Assessment.id)
        .first()
    )
    if nxt is None:
        return {
            "ok": False,
            "subject": subject,
            "current_average": current_avg,
            "current_weight": cw,
            "message": "There is no upcoming assessment recorded for that subject.",
        }
    result = score_needed(cp, cw, float(nxt.weight), float(target))
    return {
        "ok": True,
        "subject": subject,
        "current_average": current_avg,
        "current_weight": cw,
        "current_weighted_points": round(cp, 2),
        "target_percent": float(target),
        "next_assessment": {
            "id": nxt.id,
            "title": nxt.title,
            "kind": nxt.kind,
            "held_on": nxt.held_on.isoformat(),
            "weight": float(nxt.weight),
            "max_score": float(nxt.max_score),
        },
        "needed": result["needed"],
        "reachable": result["reachable"],
        "note": result["note"],
    }
