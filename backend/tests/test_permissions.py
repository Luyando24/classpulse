from datetime import date

import pytest
from fastapi import HTTPException

from app.auth import hash_password
from app.db import Assessment, Enrolment, SchoolClass, Student, Subject, User
from app.permissions import (
    get_student_profile,
    require_teacher_assessment,
    require_teacher_class,
    teacher_subject_ids,
    teacher_teaches_assessment,
    teacher_teaches_class,
)


@pytest.fixture
def setup(db):
    klass = SchoolClass(name="Grade 10A", year=10)
    other_class = SchoolClass(name="Grade 11B", year=11)
    maths = Subject(name="Mathematics", pass_mark=50)
    science = Subject(name="Science", pass_mark=50)
    teacher = User(email="t@example.com", password_hash="x", role="teacher", display_name="T")
    other_teacher = User(email="t2@example.com", password_hash="x", role="teacher", display_name="T2")
    db.add_all([klass, other_class, maths, science, teacher, other_teacher])
    db.flush()
    db.add_all(
        [
            Enrolment(class_id=klass.id, subject_id=maths.id, teacher_id=teacher.id),
            Enrolment(class_id=klass.id, subject_id=science.id, teacher_id=teacher.id),
            Enrolment(class_id=other_class.id, subject_id=maths.id, teacher_id=other_teacher.id),
        ]
    )
    maths_assessment = Assessment(
        subject_id=maths.id,
        class_id=klass.id,
        title="Test 1",
        kind="test",
        max_score=100,
        weight=10,
        held_on=date.today(),
        term=1,
    )
    db.add(maths_assessment)
    db.commit()
    return {
        "class": klass,
        "other_class": other_class,
        "maths": maths,
        "science": science,
        "teacher": teacher,
        "other_teacher": other_teacher,
        "assessment": maths_assessment,
    }


def test_teacher_teaches_class_is_scoped_to_enrolments(db, setup):
    assert teacher_teaches_class(db, setup["teacher"].id, setup["class"].id)
    assert not teacher_teaches_class(db, setup["teacher"].id, setup["other_class"].id)
    assert not teacher_teaches_class(db, setup["other_teacher"].id, setup["class"].id)


def test_teacher_subject_ids_lists_only_own_subjects(db, setup):
    ids = teacher_subject_ids(db, setup["teacher"].id, setup["class"].id)
    assert set(ids) == {setup["maths"].id, setup["science"].id}


def test_require_teacher_class_raises_403_for_unassigned_class(db, setup):
    require_teacher_class(db, setup["teacher"], setup["class"].id)
    with pytest.raises(HTTPException) as err:
        require_teacher_class(db, setup["teacher"], setup["other_class"].id)
    assert err.value.status_code == 403


def test_teacher_teaches_assessment_checks_class_and_subject(db, setup):
    assert teacher_teaches_assessment(db, setup["teacher"].id, setup["assessment"])
    assert not teacher_teaches_assessment(db, setup["other_teacher"].id, setup["assessment"])
    require_teacher_assessment(db, setup["teacher"], setup["assessment"])

    unrelated = Assessment(
        subject_id=setup["science"].id,
        class_id=setup["other_class"].id,
        title="Test",
        kind="test",
        max_score=100,
        weight=10,
        held_on=date.today(),
        term=1,
    )
    db.add(unrelated)
    db.commit()
    with pytest.raises(HTTPException) as err:
        require_teacher_assessment(db, setup["teacher"], unrelated)
    assert err.value.status_code == 403


def test_get_student_profile_only_for_own_student_account(db, setup):
    student_user = User(
        email="s@example.com", password_hash=hash_password("x"), role="student", display_name="Student"
    )
    db.add(student_user)
    db.flush()
    student = Student(user_id=student_user.id, class_id=setup["class"].id, student_number="S0001")
    db.add(student)
    db.commit()

    assert get_student_profile(db, student_user).id == student.id

    with pytest.raises(HTTPException) as err:
        get_student_profile(db, setup["teacher"])
    assert err.value.status_code == 403

    orphan = User(email="s2@example.com", password_hash="x", role="student", display_name="Orphan")
    db.add(orphan)
    db.commit()
    with pytest.raises(HTTPException) as err:
        get_student_profile(db, orphan)
    assert err.value.status_code == 404
