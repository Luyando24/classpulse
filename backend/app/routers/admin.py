import re

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.audit import log_action
from app.auth import get_db, hash_password, require_role
from app.retention import purge_expired
from app.db import (
    Assessment,
    AuditLog,
    Enrolment,
    Grade,
    SchoolClass,
    Student,
    Subject,
    User,
)

router = APIRouter(prefix="/admin", tags=["admin"])
admin_only = require_role("admin")

ROLES = ("admin", "teacher", "student")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class CreateUserIn(BaseModel):
    email: str
    password: str
    role: str
    display_name: str
    class_id: int | None = None
    student_number: str | None = None


class UpdateUserIn(BaseModel):
    display_name: str | None = None
    password: str | None = None
    class_id: int | None = None
    student_number: str | None = None


class ClassIn(BaseModel):
    name: str
    year: int


class SubjectIn(BaseModel):
    name: str
    pass_mark: float = 50.0


class SubjectUpdateIn(BaseModel):
    name: str | None = None
    pass_mark: float | None = None


class EnrolmentIn(BaseModel):
    class_id: int
    subject_id: int
    teacher_id: int


def _count(db: Session, model, *criteria) -> int:
    return int(db.query(func.count(model.id)).filter(*criteria).scalar() or 0)


def _user_out(db: Session, user: User) -> dict:
    out = {
        "id": user.id,
        "email": user.email,
        "role": user.role,
        "display_name": user.display_name,
        "created_at": user.created_at,
    }
    student = db.query(Student).filter_by(user_id=user.id).one_or_none()
    if student is not None:
        klass = db.get(SchoolClass, student.class_id)
        out["student"] = {
            "id": student.id,
            "class_id": student.class_id,
            "class_name": klass.name if klass is not None else None,
            "student_number": student.student_number,
            "public_code": student.public_code,
            "chat_consent": student.chat_consent,
        }
    return out


def _clean_email(email: str) -> str:
    cleaned = email.strip().lower()
    if not EMAIL_RE.match(cleaned):
        raise HTTPException(422, "Invalid email address")
    return cleaned


def _clean_password(password: str) -> str:
    if len(password) < 8:
        raise HTTPException(422, "Password must be at least 8 characters")
    return password


def _class_or_404(db: Session, class_id: int) -> SchoolClass:
    klass = db.get(SchoolClass, class_id)
    if klass is None:
        raise HTTPException(404, "Class not found")
    return klass


def _subject_or_404(db: Session, subject_id: int) -> Subject:
    subject = db.get(Subject, subject_id)
    if subject is None:
        raise HTTPException(404, "Subject not found")
    return subject


@router.get("/overview")
def overview(user: User = Depends(admin_only), db: Session = Depends(get_db)):
    return {
        "users": _count(db, User),
        "admins": _count(db, User, User.role == "admin"),
        "teachers": _count(db, User, User.role == "teacher"),
        "students": _count(db, User, User.role == "student"),
        "classes": _count(db, SchoolClass),
        "subjects": _count(db, Subject),
        "assessments": _count(db, Assessment),
        "grades": _count(db, Grade),
    }


@router.get("/users")
def list_users(
    role: str | None = None,
    user: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    if role is not None and role not in ROLES:
        raise HTTPException(422, f"role must be one of: {', '.join(ROLES)}")
    query = db.query(User)
    if role is not None:
        query = query.filter(User.role == role)
    return [_user_out(db, row) for row in query.order_by(User.role, User.display_name, User.id)]


@router.post("/users", status_code=201)
def create_user(body: CreateUserIn, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    email = _clean_email(body.email)
    if body.role not in ROLES:
        raise HTTPException(422, f"role must be one of: {', '.join(ROLES)}")
    display_name = body.display_name.strip()
    if not display_name:
        raise HTTPException(422, "display_name is required")
    password = _clean_password(body.password)
    if db.query(User.id).filter(func.lower(User.email) == email).first() is not None:
        raise HTTPException(409, "A user with this email already exists")

    klass = None
    student_number = None
    if body.role == "student":
        if body.class_id is None or not (body.student_number or "").strip():
            raise HTTPException(422, "Students need class_id and student_number")
        klass = _class_or_404(db, body.class_id)
        student_number = body.student_number.strip()
        if db.query(Student.id).filter(Student.student_number == student_number).first() is not None:
            raise HTTPException(409, "Student number already exists")

    new_user = User(
        email=email,
        password_hash=hash_password(password),
        role=body.role,
        display_name=display_name,
    )
    db.add(new_user)
    db.flush()
    if klass is not None:
        db.add(Student(user_id=new_user.id, class_id=klass.id, student_number=student_number))
    db.flush()
    log_action(
        db,
        user.id,
        "user_created",
        "user",
        new_user.id,
        {"role": body.role, "email": email},
    )
    db.commit()
    db.refresh(new_user)
    return _user_out(db, new_user)


@router.patch("/users/{user_id}")
def update_user(
    user_id: int,
    body: UpdateUserIn,
    user: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(404, "User not found")
    changed: list[str] = []

    if body.display_name is not None:
        display_name = body.display_name.strip()
        if not display_name:
            raise HTTPException(422, "display_name cannot be empty")
        target.display_name = display_name
        changed.append("display_name")

    if body.password is not None:
        target.password_hash = hash_password(_clean_password(body.password))
        changed.append("password")

    if body.class_id is not None or body.student_number is not None:
        student = db.query(Student).filter_by(user_id=target.id).one_or_none()
        if student is None:
            raise HTTPException(422, "Only student accounts have a class and student number")
        if body.class_id is not None:
            klass = _class_or_404(db, body.class_id)
            student.class_id = klass.id
            changed.append("class_id")
        if body.student_number is not None:
            student_number = body.student_number.strip()
            if not student_number:
                raise HTTPException(422, "student_number cannot be empty")
            clash = (
                db.query(Student.id)
                .filter(Student.student_number == student_number, Student.id != student.id)
                .first()
            )
            if clash is not None:
                raise HTTPException(409, "Student number already exists")
            student.student_number = student_number
            changed.append("student_number")

    if not changed:
        raise HTTPException(422, "No fields to update")
    log_action(db, user.id, "user_updated", "user", target.id, {"fields": changed})
    db.commit()
    return _user_out(db, target)


@router.get("/classes")
def list_classes(user: User = Depends(admin_only), db: Session = Depends(get_db)):
    classes = db.query(SchoolClass).order_by(SchoolClass.name, SchoolClass.id).all()
    counts = dict(db.query(Student.class_id, func.count(Student.id)).group_by(Student.class_id).all())
    enrolments = (
        db.query(Enrolment, Subject, User)
        .join(Subject, Subject.id == Enrolment.subject_id)
        .join(User, User.id == Enrolment.teacher_id)
        .order_by(Subject.name)
        .all()
    )
    by_class: dict[int, list[dict]] = {}
    for enrolment, subject, teacher in enrolments:
        by_class.setdefault(enrolment.class_id, []).append(
            {
                "id": enrolment.id,
                "subject_id": subject.id,
                "subject": subject.name,
                "teacher_id": teacher.id,
                "teacher_name": teacher.display_name,
            }
        )
    return [
        {
            "id": klass.id,
            "name": klass.name,
            "year": klass.year,
            "student_count": counts.get(klass.id, 0),
            "enrolments": by_class.get(klass.id, []),
        }
        for klass in classes
    ]


@router.post("/classes", status_code=201)
def create_class(body: ClassIn, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    name = body.name.strip()
    if not name:
        raise HTTPException(422, "name is required")
    if not 1 <= body.year <= 2100:
        raise HTTPException(422, "year must be between 1 and 2100")
    klass = SchoolClass(name=name, year=body.year)
    db.add(klass)
    db.flush()
    log_action(db, user.id, "class_created", "class", klass.id, {"name": name, "year": body.year})
    db.commit()
    return {"id": klass.id, "name": klass.name, "year": klass.year, "student_count": 0, "enrolments": []}


@router.get("/subjects")
def list_subjects(user: User = Depends(admin_only), db: Session = Depends(get_db)):
    subjects = db.query(Subject).order_by(Subject.name).all()
    return [{"id": s.id, "name": s.name, "pass_mark": s.pass_mark} for s in subjects]


@router.post("/subjects", status_code=201)
def create_subject(body: SubjectIn, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    name = body.name.strip()
    if not name:
        raise HTTPException(422, "name is required")
    if not 0 <= body.pass_mark <= 100:
        raise HTTPException(422, "pass_mark must be between 0 and 100")
    if db.query(Subject.id).filter(func.lower(Subject.name) == name.lower()).first() is not None:
        raise HTTPException(409, "Subject already exists")
    subject = Subject(name=name, pass_mark=float(body.pass_mark))
    db.add(subject)
    db.flush()
    log_action(db, user.id, "subject_created", "subject", subject.id, {"name": name, "pass_mark": subject.pass_mark})
    db.commit()
    return {"id": subject.id, "name": subject.name, "pass_mark": subject.pass_mark}


@router.patch("/subjects/{subject_id}")
def update_subject(
    subject_id: int,
    body: SubjectUpdateIn,
    user: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    subject = _subject_or_404(db, subject_id)
    changed: list[str] = []
    if body.name is not None:
        name = body.name.strip()
        if not name:
            raise HTTPException(422, "name cannot be empty")
        clash = (
            db.query(Subject.id)
            .filter(func.lower(Subject.name) == name.lower(), Subject.id != subject.id)
            .first()
        )
        if clash is not None:
            raise HTTPException(409, "Subject already exists")
        subject.name = name
        changed.append("name")
    if body.pass_mark is not None:
        if not 0 <= body.pass_mark <= 100:
            raise HTTPException(422, "pass_mark must be between 0 and 100")
        subject.pass_mark = float(body.pass_mark)
        changed.append("pass_mark")
    if not changed:
        raise HTTPException(422, "No fields to update")
    log_action(db, user.id, "subject_updated", "subject", subject.id, {"fields": changed})
    db.commit()
    return {"id": subject.id, "name": subject.name, "pass_mark": subject.pass_mark}


@router.get("/enrolments")
def list_enrolments(user: User = Depends(admin_only), db: Session = Depends(get_db)):
    rows = (
        db.query(Enrolment, SchoolClass, Subject, User)
        .join(SchoolClass, SchoolClass.id == Enrolment.class_id)
        .join(Subject, Subject.id == Enrolment.subject_id)
        .join(User, User.id == Enrolment.teacher_id)
        .order_by(SchoolClass.name, Subject.name, User.display_name)
        .all()
    )
    return [
        {
            "id": e.id,
            "class_id": klass.id,
            "class_name": klass.name,
            "subject_id": subject.id,
            "subject": subject.name,
            "teacher_id": teacher.id,
            "teacher_name": teacher.display_name,
        }
        for e, klass, subject, teacher in rows
    ]


@router.post("/enrolments", status_code=201)
def create_enrolment(body: EnrolmentIn, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    klass = _class_or_404(db, body.class_id)
    subject = _subject_or_404(db, body.subject_id)
    teacher = db.get(User, body.teacher_id)
    if teacher is None or teacher.role != "teacher":
        raise HTTPException(422, "teacher_id must be a teacher account")
    existing = (
        db.query(Enrolment)
        .filter_by(class_id=klass.id, subject_id=subject.id, teacher_id=teacher.id)
        .one_or_none()
    )
    if existing is not None:
        raise HTTPException(409, "Teacher is already assigned to this class and subject")
    enrolment = Enrolment(class_id=klass.id, subject_id=subject.id, teacher_id=teacher.id)
    db.add(enrolment)
    db.flush()
    log_action(
        db,
        user.id,
        "enrolment_created",
        "enrolment",
        enrolment.id,
        {"class_id": klass.id, "subject_id": subject.id, "teacher_id": teacher.id},
    )
    db.commit()
    return {
        "id": enrolment.id,
        "class_id": klass.id,
        "class_name": klass.name,
        "subject_id": subject.id,
        "subject": subject.name,
        "teacher_id": teacher.id,
        "teacher_name": teacher.display_name,
    }


@router.delete("/enrolments/{enrolment_id}")
def delete_enrolment(enrolment_id: int, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    enrolment = db.get(Enrolment, enrolment_id)
    if enrolment is None:
        raise HTTPException(404, "Enrolment not found")
    details = {
        "class_id": enrolment.class_id,
        "subject_id": enrolment.subject_id,
        "teacher_id": enrolment.teacher_id,
    }
    db.delete(enrolment)
    log_action(db, user.id, "enrolment_deleted", "enrolment", enrolment_id, details)
    db.commit()
    return {"deleted": True}


@router.post("/retention/purge")
def run_retention(
    dry_run: bool = False,
    days: int | None = Query(default=None, ge=0),
    user: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    return purge_expired(db, days=days, dry_run=dry_run, actor_id=user.id)


@router.get("/audit")
def audit_log(
    action: str | None = None,
    entity: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    user: User = Depends(admin_only),
    db: Session = Depends(get_db),
):
    query = (
        db.query(AuditLog, User.display_name)
        .outerjoin(User, User.id == AuditLog.actor_id)
    )
    if action is not None:
        query = query.filter(AuditLog.action == action)
    if entity is not None:
        query = query.filter(AuditLog.entity == entity)
    rows = query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit).all()
    return [
        {
            "id": entry.id,
            "actor_id": entry.actor_id,
            "actor_name": actor_name,
            "action": entry.action,
            "entity": entry.entity,
            "entity_id": entry.entity_id,
            "details": entry.details,
            "created_at": entry.created_at,
        }
        for entry, actor_name in rows
    ]
