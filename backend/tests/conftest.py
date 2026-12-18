from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import (
    Assessment,
    Base,
    Enrolment,
    Goal,
    Grade,
    RiskPrediction,
    SchoolClass,
    Student,
    Subject,
    User,
)


@pytest.fixture
def engine(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session_factory(engine):
    return sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture
def db(session_factory):
    session = session_factory()
    yield session
    session.close()


@pytest.fixture
def client(engine):
    from app.auth import get_db
    from app.main import app

    TestSession = sessionmaker(bind=engine, expire_on_commit=False)

    def override():
        session = TestSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def school(db):
    """A small school: two classes, two subjects, three students in 10A and one in 10B."""
    today = date.today()
    class_a = SchoolClass(name="Grade 10A", year=2026)
    class_b = SchoolClass(name="Grade 10B", year=2026)
    maths = Subject(name="Mathematics", pass_mark=50.0)
    english = Subject(name="English", pass_mark=50.0)
    teacher = User(email="teacher@example.com", password_hash="x", role="teacher", display_name="Ms Teacher")
    teacher2 = User(email="teacher2@example.com", password_hash="x", role="teacher", display_name="Mr Other")
    db.add_all([class_a, class_b, maths, english, teacher, teacher2])
    db.flush()
    db.add_all(
        [
            Enrolment(class_id=class_a.id, subject_id=maths.id, teacher_id=teacher.id),
            Enrolment(class_id=class_a.id, subject_id=english.id, teacher_id=teacher.id),
            Enrolment(class_id=class_a.id, subject_id=maths.id, teacher_id=teacher2.id),
        ]
    )

    def add_student(email, name, number, class_):
        user = User(email=email, password_hash="x", role="student", display_name=name)
        db.add(user)
        db.flush()
        stu = Student(user_id=user.id, class_id=class_.id, student_number=number)
        db.add(stu)
        db.flush()
        return stu

    amina = add_student("amina@example.com", "Amina Banda", "S0001", class_a)
    brian = add_student("brian@example.com", "Brian Phiri", "S0002", class_a)
    chanda = add_student("chanda@example.com", "Chanda Zulu", "S0003", class_a)
    dora = add_student("dora@example.com", "Dora Mwanza", "S0004", class_b)

    def add_assessment(subject, title, held_on, weight=10.0, term=1, class_=class_a, kind="test"):
        a = Assessment(
            subject_id=subject.id, class_id=class_.id, title=title, kind=kind,
            max_score=100.0, weight=weight, held_on=held_on, term=term,
        )
        db.add(a)
        db.flush()
        return a

    m1 = add_assessment(maths, "Test 1", today - timedelta(days=40))
    m2 = add_assessment(maths, "Test 2", today - timedelta(days=33))
    m3 = add_assessment(maths, "Test 3", today - timedelta(days=26))
    m4 = add_assessment(maths, "Test 4", today - timedelta(days=19))
    m5 = add_assessment(maths, "Test 5", today - timedelta(days=12))
    upcoming = add_assessment(maths, "Term test", today + timedelta(days=7), weight=20.0)
    e1 = add_assessment(english, "Essay 1", today - timedelta(days=38))
    e2 = add_assessment(english, "Essay 2", today - timedelta(days=24))
    e3 = add_assessment(english, "Essay 3", today - timedelta(days=10))

    def grade(student, assessment, score):
        db.add(Grade(student_id=student.id, assessment_id=assessment.id, score=score, entered_by=teacher.id))

    for a, s in zip([m1, m2, m3, m4], [70, 64, 58, 52]):
        grade(amina, a, s)
    for a, s in zip([e1, e2, e3], [80, 84, 88]):
        grade(amina, a, s)
    for a, s in zip([m1, m2, m3, m4, m5], [38, 42, 45, 49, 52]):
        grade(brian, a, s)
    for a, s in zip([e1, e2, e3], [55, 50, 45]):
        grade(brian, a, s)
    for a in [m1, m2, m3, m4]:
        grade(chanda, a, 80)
    for a in [e1, e2, e3]:
        grade(chanda, a, 60)
    grade(dora, m1, 99)

    db.add_all(
        [
            Goal(student_id=amina.id, subject_id=english.id, target_percent=90.0),
            Goal(student_id=amina.id, subject_id=maths.id, target_percent=55.0),
        ]
    )

    t0 = datetime.now(timezone.utc) - timedelta(hours=2)
    t1 = datetime.now(timezone.utc) - timedelta(hours=1)

    def pred(student, subject, probability, label, reasons, created_at=t1):
        db.add(
            RiskPrediction(
                student_id=student.id, subject_id=subject.id, term=1, probability=probability,
                label=label, top_factors={"reasons": reasons}, model_version="risk-test-v1",
                created_at=created_at,
            )
        )

    pred(brian, maths, 0.55, "medium", ["old reason"], created_at=t0)
    pred(brian, maths, 0.82, "high", ["average so far is 44%", "scores are changing by +2.0 points per test"])
    pred(amina, maths, 0.2, "low", [])
    pred(chanda, english, 0.61, "medium", ["most recent score is 60%"])
    pred(dora, maths, 0.9, "high", ["average so far is 99%"])
    db.commit()
    db.refresh(amina)
    db.refresh(brian)
    db.refresh(chanda)
    db.refresh(dora)
    return {
        "class_a": class_a, "class_b": class_b, "maths": maths, "english": english,
        "teacher": teacher, "teacher2": teacher2,
        "amina": amina, "brian": brian, "chanda": chanda, "dora": dora,
        "upcoming": upcoming,
    }
