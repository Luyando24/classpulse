from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.audit import log_action
from app.auth import (
    DUMMY_HASH,
    current_user,
    get_db,
    make_token,
    verify_password,
)
from app.config import settings
from app.db import Student, User

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginIn(BaseModel):
    email: str
    password: str


def _profile(db: Session, user: User) -> dict:
    out = {
        "id": user.id,
        "email": user.email,
        "role": user.role,
        "display_name": user.display_name,
    }
    if user.role == "student":
        student = db.query(Student).filter_by(user_id=user.id).one_or_none()
        if student is not None:
            out["student"] = {
                "id": student.id,
                "class_id": student.class_id,
                "student_number": student.student_number,
                "public_code": student.public_code,
                "chat_consent": student.chat_consent,
            }
    return out


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    user = db.query(User).filter(func.lower(User.email) == email).one_or_none()

    if user is None:
        verify_password(body.password, DUMMY_HASH)
        log_action(db, None, "login_failed", "user", None, {"reason": "bad_credentials"})
        db.commit()
        raise HTTPException(401, "Wrong email or password")

    if not verify_password(body.password, user.password_hash):
        log_action(db, user.id, "login_failed", "user", user.id, {"reason": "bad_credentials"})
        db.commit()
        raise HTTPException(401, "Wrong email or password")

    token = make_token(user)
    log_action(db, user.id, "login", "user", user.id)
    db.commit()
    return {
        "token": token,
        "role": user.role,
        "name": user.display_name,
        "expires_in": settings.JWT_EXPIRE_HOURS * 3600,
    }


@router.get("/me")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _profile(db, user)
