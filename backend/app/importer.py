import io
import math

import pandas as pd
from sqlalchemy.orm import Session

from app.db import Assessment, Grade, Student, utcnow

REQUIRED_COLUMNS = {"student_number", "score"}


def _read_table(content: bytes, filename: str) -> tuple[pd.DataFrame, str]:
    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xlsm")) or content[:2] == b"PK":
        return pd.read_excel(io.BytesIO(content), dtype={"student_number": str}), "Excel file"
    return (
        pd.read_csv(io.BytesIO(content), dtype={"student_number": str}, encoding="utf-8-sig"),
        "CSV",
    )


def _validate(db: Session, assessment: Assessment, items: list[dict]) -> tuple[list[str], list[tuple]]:
    errors: list[str] = []
    students = {
        s.student_number: s
        for s in db.query(Student).filter(Student.class_id == assessment.class_id)
    }

    counts: dict[str, int] = {}
    for item in items:
        counts[item["student_number"]] = counts.get(item["student_number"], 0) + 1
    for sn, count in counts.items():
        if count > 1:
            errors.append(f"Duplicate student number: {sn}")

    rows: list[tuple] = []
    for item in items:
        label = item["label"]
        sn = item["student_number"]
        if sn not in students:
            errors.append(f"{label}: unknown student {sn}")
            continue
        raw = item["score"]
        try:
            value = float(raw)
        except (TypeError, ValueError):
            value = float("nan")
        if math.isnan(value):
            errors.append(f"{label}: score is not a number")
            continue
        if not 0 <= value <= assessment.max_score:
            errors.append(f"{label}: score {value} is outside 0 to {assessment.max_score}")
            continue
        rows.append((students[sn].id, value, sn))
    return errors, rows


def _upsert(db: Session, assessment: Assessment, rows: list[tuple], teacher_user_id: int) -> list[dict]:
    existing = {
        g.student_id: g
        for g in db.query(Grade).filter(Grade.assessment_id == assessment.id)
    }
    changes: list[dict] = []
    for student_id, score, sn in rows:
        grade = existing.get(student_id)
        if grade is not None:
            old = grade.score
            grade.score = score
            grade.entered_by = teacher_user_id
            grade.entered_at = utcnow()
        else:
            old = None
            grade = Grade(student_id=student_id, assessment_id=assessment.id, score=score, entered_by=teacher_user_id)
            db.add(grade)
            existing[student_id] = grade
        db.flush()
        changes.append({"grade_id": grade.id, "student_id": student_id, "student_number": sn, "old": old, "new": score})
    db.commit()
    return changes


def import_scores(db: Session, assessment_id: int, content: bytes, filename: str, teacher_user_id: int) -> dict:
    assessment = db.get(Assessment, assessment_id)
    if assessment is None:
        return {"ok": False, "errors": ["Assessment not found"]}
    try:
        df, kind = _read_table(content, filename)
    except Exception as exc:
        return {"ok": False, "errors": [f"Could not read file: {exc}"]}
    if not REQUIRED_COLUMNS.issubset(df.columns):
        return {"ok": False, "errors": [f"{kind} must have columns: student_number, score"]}

    items = []
    for i, r in df.iterrows():
        raw_sn = r["student_number"]
        sn = "" if pd.isna(raw_sn) else str(raw_sn).strip()
        items.append({"label": f"Line {i + 2}", "student_number": sn, "score": r["score"]})

    errors, rows = _validate(db, assessment, items)
    if errors:
        return {"ok": False, "errors": errors}
    changes = _upsert(db, assessment, rows, teacher_user_id)
    return {"ok": True, "saved": len(changes), "changes": changes}


def save_manual_scores(db: Session, assessment_id: int, entries: list[dict], teacher_user_id: int) -> dict:
    assessment = db.get(Assessment, assessment_id)
    if assessment is None:
        return {"ok": False, "errors": ["Assessment not found"]}
    if not entries:
        return {"ok": False, "errors": ["No grade entries supplied"]}

    items = []
    for i, entry in enumerate(entries):
        raw_sn = entry.get("student_number")
        sn = "" if raw_sn is None else str(raw_sn).strip()
        items.append({"label": f"Entry {i + 1}", "student_number": sn, "score": entry.get("score")})

    errors, rows = _validate(db, assessment, items)
    if errors:
        return {"ok": False, "errors": errors}
    changes = _upsert(db, assessment, rows, teacher_user_id)
    return {"ok": True, "saved": len(changes), "changes": changes}
