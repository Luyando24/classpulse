"""Seed a demonstration class for ClassPulse (Appendix B of the thesis).

Refuses to run with sample passwords unless DEMO_MODE=1. Outside demo mode,
set SEED_ADMIN_PASSWORD, SEED_TEACHER_PASSWORD and SEED_STUDENT_PASSWORD.
"""

import os
import random
import sys
from datetime import date, timedelta
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402

from app.auth import hash_password  # noqa: E402
from app.config import settings  # noqa: E402
from app.db import (  # noqa: E402
    Assessment,
    Enrolment,
    Grade,
    SchoolClass,
    SessionLocal,
    Student,
    Subject,
    User,
)

DEMO_PASSWORD = "ChangeMe123"


def _run_migrations() -> None:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    command.upgrade(cfg, "head")


def _passwords() -> tuple[str, str, str]:
    if settings.DEMO_MODE:
        return DEMO_PASSWORD, DEMO_PASSWORD, DEMO_PASSWORD

    values = []
    for var in ("SEED_ADMIN_PASSWORD", "SEED_TEACHER_PASSWORD", "SEED_STUDENT_PASSWORD"):
        value = os.getenv(var, "")
        if len(value) < 8 or value == DEMO_PASSWORD:
            print(f"Refusing to seed: set {var} to a password of at least 8 characters (not the demo password).")
            sys.exit(1)
        values.append(value)
    return values[0], values[1], values[2]


def main() -> None:
    random.seed(7)
    _run_migrations()

    admin_pw, teacher_pw, student_pw = _passwords()
    db = SessionLocal()
    try:
        if db.query(User).filter_by(email="teacher@example.com").first() is not None:
            print("Database already seeded (teacher@example.com exists). Nothing to do.")
            return

        klass = SchoolClass(name="Grade 10A", year=10)
        maths = Subject(name="Mathematics", pass_mark=settings.PASS_MARK)
        science = Subject(name="Science", pass_mark=settings.PASS_MARK)
        admin = User(
            email="admin@example.com",
            password_hash=hash_password(admin_pw),
            role="admin",
            display_name="Demo Admin",
        )
        teacher = User(
            email="teacher@example.com",
            password_hash=hash_password(teacher_pw),
            role="teacher",
            display_name="Demo Teacher",
        )
        db.add_all([klass, maths, science, admin, teacher])
        db.commit()

        db.add_all(
            [
                Enrolment(class_id=klass.id, subject_id=maths.id, teacher_id=teacher.id),
                Enrolment(class_id=klass.id, subject_id=science.id, teacher_id=teacher.id),
            ]
        )

        students = []
        for i in range(1, 31):
            user = User(
                email=f"student{i}@example.com",
                password_hash=hash_password(student_pw),
                role="student",
                display_name=f"Student {i}",
            )
            db.add(user)
            db.flush()
            student = Student(
                user_id=user.id,
                class_id=klass.id,
                student_number=f"S{i:04d}",
                chat_consent=settings.DEMO_MODE,
            )
            db.add(student)
            students.append(student)
        db.commit()

        today = date.today()
        for subject in (maths, science):
            past = []
            for k in range(6):
                a = Assessment(
                    subject_id=subject.id,
                    class_id=klass.id,
                    title=f"Test {k + 1}",
                    kind="test",
                    max_score=100,
                    weight=10,
                    held_on=today - timedelta(days=(6 - k) * 7),
                    term=1,
                )
                db.add(a)
                past.append(a)
            upcoming = Assessment(
                subject_id=subject.id,
                class_id=klass.id,
                title="Term test",
                kind="test",
                max_score=100,
                weight=20,
                held_on=today + timedelta(days=10),
                term=1,
            )
            db.add(upcoming)
            db.commit()

            for student in students:
                ability = random.gauss(58, 14)
                drift = random.gauss(0, 1.5)
                for k, a in enumerate(past):
                    score = max(0, min(100, ability + drift * k + random.gauss(0, 7)))
                    db.add(
                        Grade(
                            student_id=student.id,
                            assessment_id=a.id,
                            score=round(score, 1),
                            entered_by=teacher.id,
                        )
                    )
            db.commit()

        print("Seeded Grade 10A: 30 students, 2 subjects, 6 past + 1 upcoming assessment per subject.")
        if settings.DEMO_MODE:
            print("DEMO MODE logins (never use these in a real deployment):")
            print(f"  admin@example.com / {admin_pw}")
            print(f"  teacher@example.com / {teacher_pw}")
            print(f"  student1@example.com / {student_pw}")
        else:
            print("Demo logins: admin@example.com, teacher@example.com, student1@example.com")
    finally:
        db.close()


if __name__ == "__main__":
    main()
