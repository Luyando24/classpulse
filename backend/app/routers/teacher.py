import csv
import io
from datetime import date

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.audit import log_action
from app.auth import get_db, require_role
from app.db import (
    Assessment,
    Enrolment,
    Grade,
    Intervention,
    SchoolClass,
    Student,
    Subject,
    User,
)
from app.importer import import_scores, save_manual_scores
from app.llm import summary as summary_service
from app.ml.pipeline import refresh_predictions
from app.permissions import (
    require_teacher_assessment,
    require_teacher_class,
    teacher_subject_ids,
)
from app.services import analytics as svc

router = APIRouter(prefix="/teacher", tags=["teacher"])
teacher_only = require_role("teacher")

ASSESSMENT_KINDS = ("test", "quiz", "assignment", "exam")
RISK_LABELS = ("low", "medium", "high")


class AssessmentIn(BaseModel):
    subject_id: int
    title: str
    kind: str = "test"
    max_score: float = Field(default=100.0, gt=0)
    weight: float = Field(gt=0)
    held_on: date
    term: int = Field(ge=1)


class GradeEntryIn(BaseModel):
    student_number: str
    score: float | str | None = None


class GradeEntriesIn(BaseModel):
    entries: list[GradeEntryIn]


class InterventionIn(BaseModel):
    note: str


def _require_taught_subject(db: Session, user: User, class_id: int, subject_id: int) -> None:
    if subject_id not in teacher_subject_ids(db, user.id, class_id):
        raise HTTPException(403, "You do not teach this subject in this class")


def _get_taught_assessment(db: Session, user: User, assessment_id: int) -> Assessment:
    assessment = db.get(Assessment, assessment_id)
    if assessment is None:
        raise HTTPException(404, "Assessment not found")
    require_teacher_assessment(db, user, assessment)
    return assessment


def _assessment_out(a: Assessment, subject_name: str, graded: int = 0) -> dict:
    return {
        "id": a.id,
        "subject_id": a.subject_id,
        "subject": subject_name,
        "title": a.title,
        "kind": a.kind,
        "max_score": a.max_score,
        "weight": a.weight,
        "held_on": a.held_on.isoformat(),
        "term": a.term,
        "graded": graded,
    }


def _class_student(db: Session, class_id: int, student_id: int) -> Student:
    student = db.get(Student, student_id)
    if student is None or student.class_id != class_id:
        raise HTTPException(404, "Student not in this class")
    return student


def _interventions(db: Session, student_id: int) -> list[dict]:
    rows = (
        db.query(Intervention, User.display_name)
        .join(User, User.id == Intervention.teacher_id)
        .filter(Intervention.student_id == student_id)
        .order_by(Intervention.created_at.desc(), Intervention.id.desc())
        .all()
    )
    return [
        {
            "id": item.id,
            "note": item.note,
            "teacher_id": item.teacher_id,
            "teacher_name": name,
            "created_at": item.created_at,
        }
        for item, name in rows
    ]


def _csv_safe(value: str) -> str:
    return "'" + value if value[:1] in ("=", "+", "-", "@") else value


def _cell(value) -> str:
    return "" if value is None else str(value)


@router.get("/classes")
def my_classes(user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    rows = (
        db.query(SchoolClass, Subject)
        .join(Enrolment, Enrolment.class_id == SchoolClass.id)
        .join(Subject, Subject.id == Enrolment.subject_id)
        .filter(Enrolment.teacher_id == user.id)
        .order_by(SchoolClass.name, Subject.name)
        .all()
    )
    classes: dict[int, dict] = {}
    for klass, subject in rows:
        entry = classes.setdefault(
            klass.id, {"id": klass.id, "name": klass.name, "year": klass.year, "subjects": []}
        )
        entry["subjects"].append({"id": subject.id, "name": subject.name, "pass_mark": subject.pass_mark})
    return list(classes.values())


@router.get("/classes/{class_id}/students")
def class_students(class_id: int, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    require_teacher_class(db, user, class_id)
    rows = (
        db.query(Student, User)
        .join(User, User.id == Student.user_id)
        .filter(Student.class_id == class_id)
        .order_by(Student.student_number)
        .all()
    )
    return [
        {
            "id": student.id,
            "student_number": student.student_number,
            "public_code": student.public_code,
            "name": user_row.display_name,
        }
        for student, user_row in rows
    ]


@router.get("/classes/{class_id}/assessments")
def class_assessments(
    class_id: int,
    subject_id: int | None = None,
    term: int | None = None,
    user: User = Depends(teacher_only),
    db: Session = Depends(get_db),
):
    require_teacher_class(db, user, class_id)
    subject_ids = teacher_subject_ids(db, user.id, class_id)
    if subject_id is not None:
        _require_taught_subject(db, user, class_id, subject_id)
    query = db.query(Assessment).filter(Assessment.class_id == class_id, Assessment.subject_id.in_(subject_ids))
    if subject_id is not None:
        query = query.filter(Assessment.subject_id == subject_id)
    if term is not None:
        query = query.filter(Assessment.term == term)
    assessments = query.order_by(Assessment.term, Assessment.held_on, Assessment.id).all()

    counts: dict[int, int] = {}
    if assessments:
        counts = dict(
            db.query(Grade.assessment_id, func.count(Grade.id))
            .join(Student, Student.id == Grade.student_id)
            .filter(
                Grade.assessment_id.in_([a.id for a in assessments]),
                Student.class_id == class_id,
            )
            .group_by(Grade.assessment_id)
            .all()
        )
    names = {
        s.id: s.name
        for s in db.query(Subject).filter(Subject.id.in_(subject_ids))
    } if subject_ids else {}
    return [_assessment_out(a, names.get(a.subject_id, ""), counts.get(a.id, 0)) for a in assessments]


@router.post("/classes/{class_id}/assessments", status_code=201)
def create_assessment(
    class_id: int,
    body: AssessmentIn,
    user: User = Depends(teacher_only),
    db: Session = Depends(get_db),
):
    require_teacher_class(db, user, class_id)
    _require_taught_subject(db, user, class_id, body.subject_id)
    title = body.title.strip()
    if not title:
        raise HTTPException(422, "Title is required")
    if body.kind not in ASSESSMENT_KINDS:
        raise HTTPException(422, f"kind must be one of: {', '.join(ASSESSMENT_KINDS)}")
    assessment = Assessment(
        subject_id=body.subject_id,
        class_id=class_id,
        title=title,
        kind=body.kind,
        max_score=float(body.max_score),
        weight=float(body.weight),
        held_on=body.held_on,
        term=body.term,
    )
    db.add(assessment)
    db.flush()
    log_action(
        db,
        user.id,
        "assessment_created",
        "assessment",
        assessment.id,
        {"class_id": class_id, "subject_id": body.subject_id, "title": title, "term": body.term},
    )
    db.commit()
    subject = db.get(Subject, body.subject_id)
    return _assessment_out(assessment, subject.name if subject else "")


@router.get("/assessments/{assessment_id}/grades")
def assessment_grades(assessment_id: int, user: User = Depends(teacher_only), db: Session = Depends(get_db)):
    assessment = _get_taught_assessment(db, user, assessment_id)
    subject = db.get(Subject, assessment.subject_id)
    rows = (
        db.query(Student, User, Grade)
        .join(User, User.id == Student.user_id)
        .outerjoin(Grade, (Grade.student_id == Student.id) & (Grade.assessment_id == assessment.id))
        .filter(Student.class_id == assessment.class_id)
        .order_by(Student.student_number)
        .all()
    )
    return {
        "assessment": _assessment_out(
            assessment,
            subject.name if subject else "",
            sum(1 for _, _, grade in rows if grade is not None),
        ),
        "grades": [
            {
                "student_id": student.id,
                "student_number": student.student_number,
                "name": user_row.display_name,
                "score": grade.score if grade is not None else None,
                "entered_at": grade.entered_at if grade is not None else None,
            }
            for student, user_row, grade in rows
        ],
    }


@router.post("/assessments/{assessment_id}/grades")
def upload_grades(
    assessment_id: int,
    file: UploadFile = File(...),
    user: User = Depends(teacher_only),
    db: Session = Depends(get_db),
):
    assessment = _get_taught_assessment(db, user, assessment_id)
    content = file.file.read()
    if not content:
        raise HTTPException(422, {"errors": ["File is empty"]})
    result = import_scores(db, assessment_id, content, file.filename or "", user.id)
    if not result["ok"]:
        raise HTTPException(422, {"errors": result["errors"]})
    log_action(
        db,
        user.id,
        "grades_imported",
        "assessment",
        assessment.id,
        {
            "filename": file.filename,
            "saved": result["saved"],
            "class_id": assessment.class_id,
            "subject_id": assessment.subject_id,
            "term": assessment.term,
        },
    )
    db.commit()
    updated = refresh_predictions(db, assessment.class_id, assessment.term)
    return {"saved": result["saved"], "predictions_updated": updated}


@router.put("/assessments/{assessment_id}/grades")
def manual_grades(
    assessment_id: int,
    body: GradeEntriesIn,
    user: User = Depends(teacher_only),
    db: Session = Depends(get_db),
):
    assessment = _get_taught_assessment(db, user, assessment_id)
    result = save_manual_scores(
        db, assessment_id, [entry.model_dump() for entry in body.entries], user.id
    )
    if not result["ok"]:
        raise HTTPException(422, {"errors": result["errors"]})
    for change in result["changes"]:
        log_action(
            db,
            user.id,
            "grade_saved",
            "grade",
            change["grade_id"],
            {
                "assessment_id": assessment.id,
                "student_id": change["student_id"],
                "student_number": change["student_number"],
                "old": change["old"],
                "new": change["new"],
            },
        )
    db.commit()
    updated = refresh_predictions(db, assessment.class_id, assessment.term)
    return {"saved": result["saved"], "predictions_updated": updated}


@router.get("/classes/{class_id}/overview")
def class_overview(
    class_id: int,
    term: int = Query(...),
    subject_id: int | None = None,
    user: User = Depends(teacher_only),
    db: Session = Depends(get_db),
):
    require_teacher_class(db, user, class_id)
    if subject_id is not None:
        _require_taught_subject(db, user, class_id, subject_id)
    return svc.class_overview(db, class_id, term, subject_id=subject_id)


@router.get("/classes/{class_id}/risk")
def class_risk(
    class_id: int,
    term: int = Query(...),
    subject_id: int | None = None,
    labels: str = "high,medium",
    user: User = Depends(teacher_only),
    db: Session = Depends(get_db),
):
    require_teacher_class(db, user, class_id)
    if subject_id is not None:
        _require_taught_subject(db, user, class_id, subject_id)
    cleaned = labels.strip().lower()
    if cleaned == "all":
        label_filter = None
    else:
        parts = tuple(p.strip() for p in cleaned.split(",") if p.strip())
        if not parts or set(parts) - set(RISK_LABELS):
            raise HTTPException(422, "labels must be low, medium, high (comma-separated) or all")
        label_filter = parts
    return svc.latest_predictions(db, class_id, term, subject_id=subject_id, labels=label_filter)


@router.get("/classes/{class_id}/students/{student_id}")
def student_drilldown(
    class_id: int,
    student_id: int,
    term: int | None = None,
    user: User = Depends(teacher_only),
    db: Session = Depends(get_db),
):
    require_teacher_class(db, user, class_id)
    student = _class_student(db, class_id, student_id)
    return {
        "summary": svc.student_summary(db, student, term=term),
        "risk": svc.student_risk(db, student_id, term=term),
        "interventions": _interventions(db, student_id),
    }


@router.post("/classes/{class_id}/students/{student_id}/interventions", status_code=201)
def add_intervention(
    class_id: int,
    student_id: int,
    body: InterventionIn,
    user: User = Depends(teacher_only),
    db: Session = Depends(get_db),
):
    require_teacher_class(db, user, class_id)
    student = _class_student(db, class_id, student_id)
    note = body.note.strip()
    if not note:
        raise HTTPException(422, "Note cannot be empty")
    if len(note) > 2000:
        raise HTTPException(422, "Note is too long (max 2000 characters)")
    item = Intervention(student_id=student.id, teacher_id=user.id, note=note)
    db.add(item)
    db.flush()
    log_action(
        db,
        user.id,
        "intervention_created",
        "intervention",
        item.id,
        {"student_id": student.id, "class_id": class_id},
    )
    db.commit()
    db.refresh(item)
    return {
        "id": item.id,
        "note": item.note,
        "teacher_id": item.teacher_id,
        "teacher_name": user.display_name,
        "created_at": item.created_at,
    }


@router.post("/classes/{class_id}/predictions/refresh")
def refresh_class_predictions(
    class_id: int,
    term: int = Query(...),
    user: User = Depends(teacher_only),
    db: Session = Depends(get_db),
):
    require_teacher_class(db, user, class_id)
    updated = refresh_predictions(db, class_id, term)
    log_action(
        db,
        user.id,
        "predictions_refreshed",
        "class",
        class_id,
        {"term": term, "updated": updated},
    )
    db.commit()
    return {"predictions_updated": updated}


@router.get("/classes/{class_id}/weekly-summary")
def weekly_summary(
    class_id: int,
    term: int = Query(...),
    subject_id: int | None = None,
    user: User = Depends(teacher_only),
    db: Session = Depends(get_db),
):
    require_teacher_class(db, user, class_id)
    subject_ids = None
    if subject_id is not None:
        _require_taught_subject(db, user, class_id, subject_id)
        subject_ids = [subject_id]
    result = summary_service.weekly_summary(db, class_id, term, subject_ids=subject_ids)
    log_action(
        db,
        user.id,
        "weekly_summary_generated",
        "class",
        class_id,
        {"term": term, "subject_id": subject_id, "ai_generated": result["ai_generated"]},
    )
    db.commit()
    return result


@router.get("/classes/{class_id}/export")
def export_class(
    class_id: int,
    term: int = Query(...),
    subject_id: int | None = None,
    user: User = Depends(teacher_only),
    db: Session = Depends(get_db),
):
    require_teacher_class(db, user, class_id)
    if subject_id is not None:
        _require_taught_subject(db, user, class_id, subject_id)
    students = (
        db.query(Student)
        .filter(Student.class_id == class_id)
        .order_by(Student.student_number)
        .all()
    )
    predictions = svc.latest_predictions(db, class_id, term, subject_id=subject_id, labels=None)
    risk_by = {(r["student_id"], r["subject_id"]): r for r in predictions}

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "student_number", "student_name", "subject", "average", "latest", "lowest",
            "highest", "assessments", "trend", "below_pass_mark", "risk_label",
            "risk_probability",
        ]
    )
    for student in students:
        summary = svc.student_summary(db, student, term=term)
        name = _csv_safe(summary["student"]["name"])
        for subject in summary["subjects"]:
            if subject_id is not None and subject["subject_id"] != subject_id:
                continue
            risk = risk_by.get((student.id, subject["subject_id"]))
            writer.writerow(
                [
                    student.student_number,
                    name,
                    _csv_safe(subject["subject"]),
                    _cell(subject["average"]),
                    _cell(subject["latest"]),
                    _cell(subject["lowest"]),
                    _cell(subject["highest"]),
                    subject["assessments"],
                    subject["trend"],
                    subject["below_pass_mark"],
                    risk["label"] if risk else "",
                    round(risk["probability"], 3) if risk else "",
                ]
            )
    filename = f"class-{class_id}-term-{term}.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
