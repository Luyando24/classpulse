import jwt
import pytest
from fastapi import Depends, FastAPI, HTTPException
from fastapi.testclient import TestClient

from app.auth import (
    decode_token,
    get_db,
    hash_password,
    make_token,
    require_role,
    verify_password,
)
from app.db import AuditLog, SchoolClass, Student, User


def make_user(db, email="teacher@example.com", password="CorrectHorse1", role="teacher", name="Teacher"):
    user = User(email=email, password_hash=hash_password(password), role=role, display_name=name)
    db.add(user)
    db.commit()
    return user


def test_password_hash_is_salted_and_verifies():
    first = hash_password("CorrectHorse1")
    second = hash_password("CorrectHorse1")
    assert first != second
    assert first.count("$") == 1
    assert verify_password("CorrectHorse1", first)
    assert not verify_password("wrong", first)


def test_verify_password_rejects_malformed_hash():
    assert not verify_password("anything", "not-a-valid-hash")
    assert not verify_password("anything", "zz$zz")


def test_token_roundtrip_tamper_and_expiry():
    user = User(id=42, email="t@example.com", password_hash="x", role="teacher", display_name="T")
    token = make_token(user)
    assert decode_token(token)["sub"] == "42"
    assert decode_token(token)["role"] == "teacher"

    tampered = token[:-2] + ("aa" if token[-2:] != "aa" else "bb")
    with pytest.raises(HTTPException) as err:
        decode_token(tampered)
    assert err.value.status_code == 401

    with pytest.raises(jwt.PyJWTError):
        jwt.decode(token, "some-other-secret-that-is-long-enough-0000", algorithms=["HS256"])

    expired = make_token(user, expires_hours=-1)
    with pytest.raises(HTTPException) as err:
        decode_token(expired)
    assert err.value.status_code == 401
    assert "expired" in err.value.detail.lower()


def test_login_returns_token_and_me_returns_profile(client, db):
    make_user(db, email="teacher@example.com", password="CorrectHorse1", role="teacher", name="Demo Teacher")

    res = client.post("/api/auth/login", json={"email": "Teacher@Example.com", "password": "CorrectHorse1"})
    assert res.status_code == 200
    data = res.json()
    assert data["role"] == "teacher"
    assert data["name"] == "Demo Teacher"
    assert data["token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {data['token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == "teacher@example.com"
    assert me.json()["role"] == "teacher"

    db.expire_all()
    actions = [row.action for row in db.query(AuditLog).order_by(AuditLog.id).all()]
    assert actions == ["login"]


def test_student_me_includes_student_profile(client, db):
    student_user = make_user(db, email="student1@example.com", password="CorrectHorse1", role="student", name="Student 1")
    klass = SchoolClass(name="Grade 10A", year=10)
    db.add(klass)
    db.flush()
    student = Student(user_id=student_user.id, class_id=klass.id, student_number="S0001")
    db.add(student)
    db.commit()

    token = client.post(
        "/api/auth/login", json={"email": "student1@example.com", "password": "CorrectHorse1"}
    ).json()["token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    body = me.json()
    assert body["student"]["student_number"] == "S0001"
    assert body["student"]["class_id"] == klass.id


def test_login_rejects_bad_credentials_and_audits(client, db):
    make_user(db, email="teacher@example.com", password="CorrectHorse1")

    wrong = client.post("/api/auth/login", json={"email": "teacher@example.com", "password": "nope"})
    unknown = client.post("/api/auth/login", json={"email": "ghost@example.com", "password": "nope"})
    assert wrong.status_code == 401
    assert unknown.status_code == 401
    assert wrong.json()["detail"] == unknown.json()["detail"] == "Wrong email or password"

    db.expire_all()
    rows = db.query(AuditLog).all()
    assert len(rows) == 2
    assert all(row.action == "login_failed" for row in rows)


def test_me_rejects_missing_garbage_and_expired_tokens(client, db):
    user = make_user(db, email="teacher@example.com", password="CorrectHorse1")
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-token"}).status_code == 401
    expired = make_token(user, expires_hours=-1)
    res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert res.status_code == 401


def test_require_role_blocks_wrong_role_and_allows_right_role(session_factory):
    db = session_factory()
    teacher = make_user(db, email="teacher@example.com", role="teacher")
    student = make_user(db, email="student@example.com", role="student")
    teacher_token = make_token(teacher)
    student_token = make_token(student)
    db.close()

    guarded = FastAPI()

    def override():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    guarded.dependency_overrides[get_db] = override

    @guarded.get("/teacher-only")
    def teacher_only(user: User = Depends(require_role("teacher"))):
        return {"id": user.id}

    with TestClient(guarded) as c:
        blocked = c.get("/teacher-only", headers={"Authorization": f"Bearer {student_token}"})
        allowed = c.get("/teacher-only", headers={"Authorization": f"Bearer {teacher_token}"})
    assert blocked.status_code == 403
    assert allowed.status_code == 200
    assert allowed.json()["id"] == teacher.id
