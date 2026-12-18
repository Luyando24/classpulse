from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.db import Assessment, Enrolment, Student, User


def teacher_teaches_class(db: Session, teacher_id: int, class_id: int) -> bool:
    return (
        db.query(Enrolment.id)
        .filter(Enrolment.teacher_id == teacher_id, Enrolment.class_id == class_id)
        .first()
        is not None
    )


def teacher_subject_ids(db: Session, teacher_id: int, class_id: int) -> list[int]:
    rows = (
        db.query(Enrolment.subject_id)
        .filter(Enrolment.teacher_id == teacher_id, Enrolment.class_id == class_id)
        .all()
    )
    return [row[0] for row in rows]


def teacher_teaches_assessment(db: Session, teacher_id: int, assessment: Assessment) -> bool:
    return (
        db.query(Enrolment.id)
        .filter(
            Enrolment.teacher_id == teacher_id,
            Enrolment.class_id == assessment.class_id,
            Enrolment.subject_id == assessment.subject_id,
        )
        .first()
        is not None
    )


def require_teacher_class(db: Session, user: User, class_id: int) -> None:
    if user.role != "teacher" or not teacher_teaches_class(db, user.id, class_id):
        raise HTTPException(403, "You do not teach this class")


def require_teacher_assessment(db: Session, user: User, assessment: Assessment) -> None:
    if user.role != "teacher" or not teacher_teaches_assessment(db, user.id, assessment):
        raise HTTPException(403, "You do not teach this class and subject")


def get_student_profile(db: Session, user: User) -> Student:
    if user.role != "student":
        raise HTTPException(403, "Not allowed")
    student = db.query(Student).filter_by(user_id=user.id).one_or_none()
    if student is None:
        raise HTTPException(404, "No student profile")
    return student
