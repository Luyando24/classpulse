from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import Base, SchoolClass, Student, User


def make_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_schema_contains_all_designed_tables():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    assert set(Base.metadata.tables) == {
        "users",
        "classes",
        "subjects",
        "students",
        "enrolments",
        "assessments",
        "grades",
        "attendance",
        "risk_predictions",
        "goals",
        "interventions",
        "chat_sessions",
        "chat_messages",
        "chat_daily_usage",
        "audit_log",
    }


def test_student_gets_random_public_code_and_no_chat_consent_by_default():
    db = make_session()
    user = User(email="s@example.com", password_hash="x", role="student", display_name="Student")
    klass = SchoolClass(name="Grade 10A", year=10)
    db.add_all([user, klass])
    db.flush()
    student = Student(user_id=user.id, class_id=klass.id, student_number="S0001")
    db.add(student)
    db.commit()
    assert len(student.public_code) == 10
    assert student.chat_consent is False
    assert student.public_code.isalnum()
