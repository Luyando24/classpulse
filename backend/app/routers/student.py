from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.audit import log_action
from app.auth import get_db, require_role
from app.db import Goal, Subject, User
from app.llm import chatbot
from app.llm.chatbot import RateLimitExceeded
from app.permissions import get_student_profile
from app.services import analytics as svc

router = APIRouter(prefix="/student", tags=["student"])
student_only = require_role("student")


class GoalIn(BaseModel):
    subject_id: int
    target_percent: float


class ConsentIn(BaseModel):
    chat_consent: bool


class ChatIn(BaseModel):
    message: str


@router.get("/me/summary")
def my_summary(
    term: int | None = None,
    user: User = Depends(student_only),
    db: Session = Depends(get_db),
):
    student = get_student_profile(db, user)
    return svc.student_summary(db, student, term=term)


@router.get("/me/risk")
def my_risk(
    term: int | None = None,
    user: User = Depends(student_only),
    db: Session = Depends(get_db),
):
    student = get_student_profile(db, user)
    return svc.student_risk(db, student.id, term=term)


@router.get("/me/what-if")
def my_what_if(
    subject: str,
    target: float,
    user: User = Depends(student_only),
    db: Session = Depends(get_db),
):
    student = get_student_profile(db, user)
    if not 0 < target <= 100:
        raise HTTPException(422, "target must be between 0 and 100")
    if not subject.strip():
        raise HTTPException(422, "subject is required")
    return svc.what_if(db, student, subject.strip(), target)


@router.put("/me/goals")
def set_goal(body: GoalIn, user: User = Depends(student_only), db: Session = Depends(get_db)):
    student = get_student_profile(db, user)
    if not 0 < body.target_percent <= 100:
        raise HTTPException(422, "target_percent must be between 0 and 100")
    subject = db.get(Subject, body.subject_id)
    if subject is None:
        raise HTTPException(404, "Subject not found")
    goal = Goal(
        student_id=student.id,
        subject_id=subject.id,
        target_percent=float(body.target_percent),
    )
    db.add(goal)
    db.flush()
    log_action(
        db,
        user.id,
        "goal_set",
        "goal",
        goal.id,
        {"student_id": student.id, "subject_id": subject.id, "target_percent": goal.target_percent},
    )
    db.commit()
    db.refresh(goal)
    return {
        "id": goal.id,
        "subject_id": subject.id,
        "subject": subject.name,
        "target_percent": goal.target_percent,
        "created_at": goal.created_at,
    }


@router.put("/me/consent")
def set_consent(body: ConsentIn, user: User = Depends(student_only), db: Session = Depends(get_db)):
    student = get_student_profile(db, user)
    student.chat_consent = bool(body.chat_consent)
    log_action(
        db,
        user.id,
        "chat_consent_changed",
        "student",
        student.id,
        {"chat_consent": student.chat_consent},
    )
    db.commit()
    return {"chat_consent": student.chat_consent}


@router.post("/me/chat")
def chat(body: ChatIn, user: User = Depends(student_only), db: Session = Depends(get_db)):
    student = get_student_profile(db, user)
    try:
        return chatbot.answer(db, student, body.message, display_name=user.display_name)
    except RateLimitExceeded as exc:
        raise HTTPException(status_code=429, detail=str(exc))
