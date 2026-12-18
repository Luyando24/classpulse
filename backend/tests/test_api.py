import csv
import io

import pandas as pd
import pytest

from app.auth import make_token
from app.db import Assessment, AuditLog, Grade, Intervention, Student, User


def auth(user):
    return {"Authorization": f"Bearer {make_token(user)}"}


def assessment_id(client, school, title):
    res = client.get(
        f"/api/teacher/classes/{school['class_a'].id}/assessments", headers=auth(school["teacher"])
    )
    return next(a["id"] for a in res.json() if a["title"] == title)


@pytest.fixture
def admin(db, school):
    user = User(email="admin@example.com", password_hash="x", role="admin", display_name="Admin User")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def refresh_calls(monkeypatch):
    calls = []

    def fake_refresh(db, class_id, term, model_path=None):
        calls.append((class_id, term))
        return 7

    monkeypatch.setattr("app.routers.teacher.refresh_predictions", fake_refresh)
    return calls


# ---------- auth and role boundaries ----------


def test_missing_or_wrong_role_tokens_are_rejected(client, school):
    assert client.get("/api/teacher/classes").status_code == 401
    assert client.get("/api/student/me/summary").status_code == 401
    assert client.get("/api/admin/overview").status_code == 401
    assert client.get("/api/teacher/classes", headers=auth(school["amina"].user)).status_code == 403
    assert client.get("/api/student/me/summary", headers=auth(school["teacher"])).status_code == 403
    assert client.get("/api/admin/overview", headers=auth(school["teacher"])).status_code == 403
    assert client.get("/api/admin/overview", headers=auth(school["amina"].user)).status_code == 403


# ---------- teacher ----------


def test_teacher_classes_lists_only_own_classes_and_subjects(client, school):
    res = client.get("/api/teacher/classes", headers=auth(school["teacher"]))
    assert res.status_code == 200
    classes = res.json()
    assert len(classes) == 1
    assert classes[0]["id"] == school["class_a"].id
    assert classes[0]["name"] == "Grade 10A"
    assert [s["name"] for s in classes[0]["subjects"]] == ["English", "Mathematics"]

    res2 = client.get("/api/teacher/classes", headers=auth(school["teacher2"]))
    assert [s["name"] for s in res2.json()[0]["subjects"]] == ["Mathematics"]


def test_teacher_roster_and_class_isolation(client, school):
    res = client.get(
        f"/api/teacher/classes/{school['class_a'].id}/students", headers=auth(school["teacher"])
    )
    assert res.status_code == 200
    roster = res.json()
    assert [r["student_number"] for r in roster] == ["S0001", "S0002", "S0003"]
    assert roster[0]["name"] == "Amina Banda"
    assert roster[0]["public_code"]

    other = client.get(
        f"/api/teacher/classes/{school['class_a'].id}/overview?term=1", headers=auth(school["teacher2"])
    )
    assert other.status_code == 200
    denied = client.get(
        f"/api/teacher/classes/{school['class_b'].id}/overview?term=1", headers=auth(school["teacher"])
    )
    assert denied.status_code == 403
    denied_students = client.get(
        f"/api/teacher/classes/{school['class_a'].id}/students/{school['dora'].id}",
        headers=auth(school["teacher"]),
    )
    assert denied_students.status_code == 404


def test_teacher_overview_and_subject_scoping(client, school):
    url = f"/api/teacher/classes/{school['class_a'].id}/overview?term=1"
    res = client.get(url, headers=auth(school["teacher"]))
    assert res.status_code == 200
    data = res.json()
    assert data["student_count"] == 3
    assert data["average"] == 63.1
    assert data["at_risk_count"] == 2
    assert {r["band"]: r["count"] for r in data["distribution"]} == {"A": 0, "B": 2, "C": 0, "D": 0, "F": 1}
    assert [s["subject"] for s in data["subject_comparison"]] == ["English", "Mathematics"]

    maths = client.get(url + f"&subject_id={school['maths'].id}", headers=auth(school["teacher"]))
    assert maths.status_code == 200
    assert maths.json()["average"] == 62.1
    assert maths.json()["at_risk_count"] == 1

    forbidden = client.get(url + f"&subject_id={school['english'].id}", headers=auth(school["teacher2"]))
    assert forbidden.status_code == 403


def test_teacher_risk_list_and_label_filter(client, school):
    base = f"/api/teacher/classes/{school['class_a'].id}/risk?term=1"
    res = client.get(base, headers=auth(school["teacher"]))
    assert res.status_code == 200
    rows = res.json()
    assert [(r["student_number"], r["subject"], r["label"]) for r in rows] == [
        ("S0002", "Mathematics", "high"),
        ("S0003", "English", "medium"),
    ]
    assert rows[0]["probability"] == 0.82
    assert rows[0]["reasons"] == ["average so far is 44%", "scores are changing by +2.0 points per test"]

    everything = client.get(base + "&labels=all", headers=auth(school["teacher"])).json()
    assert len(everything) == 3
    assert everything[-1]["student_number"] == "S0001"
    assert everything[-1]["label"] == "low"

    high_only = client.get(base + "&labels=high", headers=auth(school["teacher"])).json()
    assert [r["student_number"] for r in high_only] == ["S0002"]

    english = client.get(base + f"&subject_id={school['english'].id}", headers=auth(school["teacher"])).json()
    assert [r["student_number"] for r in english] == ["S0003"]

    bad = client.get(base + "&labels=extreme", headers=auth(school["teacher"]))
    assert bad.status_code == 422
    scoped = client.get(base + f"&subject_id={school['english'].id}", headers=auth(school["teacher2"]))
    assert scoped.status_code == 403


def test_teacher_student_drilldown_and_interventions(client, db, school):
    base = f"/api/teacher/classes/{school['class_a'].id}/students/{school['brian'].id}"
    res = client.get(base, headers=auth(school["teacher"]))
    assert res.status_code == 200
    data = res.json()
    assert data["summary"]["student"]["name"] == "Brian Phiri"
    assert data["risk"][0]["label"] == "high"
    assert data["interventions"] == []

    created = client.post(base + "/interventions", json={"note": "  Check homework  "}, headers=auth(school["teacher"]))
    assert created.status_code == 201
    body = created.json()
    assert body["note"] == "Check homework"
    assert body["teacher_name"] == "Ms Teacher"

    after = client.get(base, headers=auth(school["teacher"])).json()
    assert [i["note"] for i in after["interventions"]] == ["Check homework"]

    db.expire_all()
    rows = db.query(Intervention).all()
    assert len(rows) == 1 and rows[0].teacher_id == school["teacher"].id
    assert db.query(AuditLog).filter_by(action="intervention_created").count() == 1

    blank = client.post(base + "/interventions", json={"note": "   "}, headers=auth(school["teacher"]))
    assert blank.status_code == 422
    wrong_class = client.post(
        f"/api/teacher/classes/{school['class_a'].id}/students/{school['dora'].id}/interventions",
        json={"note": "x"},
        headers=auth(school["teacher"]),
    )
    assert wrong_class.status_code == 404


def test_teacher_assessments_list_create_and_scope(client, school):
    base = f"/api/teacher/classes/{school['class_a'].id}/assessments"
    all_res = client.get(base, headers=auth(school["teacher"])).json()
    assert len(all_res) == 9
    assert {a["subject"] for a in all_res} == {"English", "Mathematics"}

    maths_only = client.get(base + f"?subject_id={school['maths'].id}", headers=auth(school["teacher"])).json()
    assert len(maths_only) == 6
    first = next(a for a in maths_only if a["title"] == "Test 1")
    assert first["graded"] == 3
    upcoming = next(a for a in maths_only if a["title"] == "Term test")
    assert upcoming["graded"] == 0

    forbidden = client.get(base + f"?subject_id={school['english'].id}", headers=auth(school["teacher2"]))
    assert forbidden.status_code == 403

    payload = {
        "subject_id": school["english"].id,
        "title": "  Oral exam  ",
        "kind": "exam",
        "max_score": 50,
        "weight": 15,
        "held_on": "2026-12-01",
        "term": 1,
    }
    created = client.post(base, json=payload, headers=auth(school["teacher"]))
    assert created.status_code == 201
    body = created.json()
    assert body["title"] == "Oral exam" and body["subject"] == "English" and body["max_score"] == 50.0

    denied = client.post(base, json=payload, headers=auth(school["teacher2"]))
    assert denied.status_code == 403

    bad_kind = client.post(base, json={**payload, "kind": "project"}, headers=auth(school["teacher"]))
    assert bad_kind.status_code == 422
    blank_title = client.post(base, json={**payload, "title": "  "}, headers=auth(school["teacher"]))
    assert blank_title.status_code == 422


def test_teacher_assessment_grades_sheet(client, school):
    m1 = assessment_id(client, school, "Test 1")
    res = client.get(f"/api/teacher/assessments/{m1}/grades", headers=auth(school["teacher"]))
    assert res.status_code == 200
    data = res.json()
    assert data["assessment"]["title"] == "Test 1"
    assert data["assessment"]["graded"] == 3
    scores = {g["student_number"]: g["score"] for g in data["grades"]}
    assert scores == {"S0001": 70.0, "S0002": 38.0, "S0003": 80.0}

    upcoming = client.get(
        f"/api/teacher/assessments/{school['upcoming'].id}/grades", headers=auth(school["teacher"])
    ).json()
    assert {g["score"] for g in upcoming["grades"]} == {None}

    english_assessment = (
        client.get(
            f"/api/teacher/classes/{school['class_a'].id}/assessments?subject_id={school['english'].id}",
            headers=auth(school["teacher"]),
        )
        .json()[0]["id"]
    )
    assert client.get(
        f"/api/teacher/assessments/{english_assessment}/grades", headers=auth(school["teacher2"])
    ).status_code == 403
    assert client.get("/api/teacher/assessments/999999/grades", headers=auth(school["teacher"])).status_code == 404


def test_teacher_manual_grade_entry_validates_saves_audits_and_refreshes(client, db, school, refresh_calls):
    url = f"/api/teacher/assessments/{school['upcoming'].id}/grades"
    headers = auth(school["teacher"])
    good = {
        "entries": [
            {"student_number": "S0001", "score": 75},
            {"student_number": "S0003", "score": 91},
        ]
    }
    res = client.put(url, json=good, headers=headers)
    assert res.status_code == 200
    assert res.json() == {"saved": 2, "predictions_updated": 7}
    assert refresh_calls == [(school["class_a"].id, 1)]

    db.expire_all()
    saved = db.query(Grade).filter_by(assessment_id=school["upcoming"].id).all()
    assert len(saved) == 2
    assert all(g.entered_by == school["teacher"].id for g in saved)

    update = {"entries": [{"student_number": "S0001", "score": 80}]}
    assert client.put(url, json=update, headers=headers).status_code == 200
    db.expire_all()
    amina_grade = (
        db.query(Grade)
        .join(Student, Student.id == Grade.student_id)
        .filter(Grade.assessment_id == school["upcoming"].id, Student.student_number == "S0001")
        .one()
    )
    assert amina_grade.score == 80.0
    audits = db.query(AuditLog).filter_by(action="grade_saved").order_by(AuditLog.id).all()
    assert len(audits) == 3
    assert audits[0].details["old"] is None and audits[0].details["new"] == 75.0
    assert audits[-1].details["old"] == 75.0 and audits[-1].details["new"] == 80.0

    bad_range = client.put(url, json={"entries": [{"student_number": "S0001", "score": 101}]}, headers=headers)
    assert bad_range.status_code == 422
    assert bad_range.json()["detail"]["errors"] == ["Entry 1: score 101.0 is outside 0 to 100.0"]

    unknown = client.put(url, json={"entries": [{"student_number": "S9999", "score": 50}]}, headers=headers)
    assert unknown.status_code == 422
    assert unknown.json()["detail"]["errors"] == ["Entry 1: unknown student S9999"]

    not_number = client.put(url, json={"entries": [{"student_number": "S0001", "score": "abc"}]}, headers=headers)
    assert not_number.status_code == 422
    assert not_number.json()["detail"]["errors"] == ["Entry 1: score is not a number"]

    duplicate = client.put(
        url,
        json={"entries": [{"student_number": "S0001", "score": 50}, {"student_number": "S0001", "score": 60}]},
        headers=headers,
    )
    assert duplicate.status_code == 422
    assert duplicate.json()["detail"]["errors"] == ["Duplicate student number: S0001"]

    empty = client.put(url, json={"entries": []}, headers=headers)
    assert empty.status_code == 422


def test_teacher_csv_and_xlsx_import(client, db, school, refresh_calls):
    url = f"/api/teacher/assessments/{school['upcoming'].id}/grades"
    headers = auth(school["teacher"])

    csv_bytes = b"student_number,score\nS0001,66\nS0003,77\n"
    res = client.post(url, files={"file": ("scores.csv", csv_bytes, "text/csv")}, headers=headers)
    assert res.status_code == 200
    assert res.json() == {"saved": 2, "predictions_updated": 7}
    assert refresh_calls == [(school["class_a"].id, 1)]
    db.expire_all()
    assert db.query(Grade).filter_by(assessment_id=school["upcoming"].id).count() == 2
    audit = db.query(AuditLog).filter_by(action="grades_imported").one()
    assert audit.details["filename"] == "scores.csv" and audit.details["saved"] == 2

    # xlsx round-trip on another assessment: Test 2 (S0001=64, S0002=42, S0003=80 initially)
    m2 = assessment_id(client, school, "Test 2")
    xlsx_url = f"/api/teacher/assessments/{m2}/grades"
    buf = io.BytesIO()
    pd.DataFrame({"student_number": ["S0001", "S0003"], "score": [71, 82]}).to_excel(buf, index=False)
    res_xlsx = client.post(
        xlsx_url,
        files={"file": ("scores.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=headers,
    )
    assert res_xlsx.status_code == 200
    assert res_xlsx.json()["saved"] == 2
    db.expire_all()
    assert db.query(Grade).filter_by(assessment_id=m2).count() == 3

    bad_cols = client.post(url, files={"file": ("scores.csv", b"student_number\nS0001\n", "text/csv")}, headers=headers)
    assert bad_cols.status_code == 422
    assert bad_cols.json()["detail"]["errors"] == ["CSV must have columns: student_number, score"]

    blank = client.post(url, files={"file": ("scores.csv", b"", "text/csv")}, headers=headers)
    assert blank.status_code == 422
    assert blank.json()["detail"]["errors"] == ["File is empty"]

    bad_rows = b"student_number,score\nS0001,abc\nS9999,50\nS0003,150\n"
    rejected = client.post(url, files={"file": ("scores.csv", bad_rows, "text/csv")}, headers=headers)
    assert rejected.status_code == 422
    assert rejected.json()["detail"]["errors"] == [
        "Line 2: score is not a number",
        "Line 3: unknown student S9999",
        "Line 4: score 150.0 is outside 0 to 100.0",
    ]
    db.expire_all()
    assert db.query(Grade).filter_by(assessment_id=school["upcoming"].id).count() == 2

    duplicates = b"student_number,score\nS0001,70\nS0001,80\n"
    dup = client.post(url, files={"file": ("scores.csv", duplicates, "text/csv")}, headers=headers)
    assert dup.status_code == 422
    assert dup.json()["detail"]["errors"] == ["Duplicate student number: S0001"]

    other_teacher = client.post(
        f"/api/teacher/assessments/{m2}/grades",
        files={"file": ("scores.csv", csv_bytes, "text/csv")},
        headers=auth(school["teacher2"]),
    )
    assert other_teacher.status_code == 200  # teacher2 also teaches maths in class_a

    english_assessment = (
        client.get(
            f"/api/teacher/classes/{school['class_a'].id}/assessments?subject_id={school['english'].id}",
            headers=auth(school["teacher"]),
        )
        .json()[0]["id"]
    )
    denied = client.post(
        f"/api/teacher/assessments/{english_assessment}/grades",
        files={"file": ("scores.csv", csv_bytes, "text/csv")},
        headers=auth(school["teacher2"]),
    )
    assert denied.status_code == 403


def test_teacher_predictions_refresh_endpoint(client, db, school, refresh_calls):
    url = f"/api/teacher/classes/{school['class_a'].id}/predictions/refresh?term=1"
    res = client.post(url, headers=auth(school["teacher"]))
    assert res.status_code == 200
    assert res.json() == {"predictions_updated": 7}
    assert refresh_calls == [(school["class_a"].id, 1)]
    audit = db.query(AuditLog).filter_by(action="predictions_refreshed").one()
    assert audit.details == {"term": 1, "updated": 7}


def test_teacher_weekly_summary_swaps_codes_and_falls_back(client, school, monkeypatch):
    url = f"/api/teacher/classes/{school['class_a'].id}/weekly-summary?term=1"
    seen = {}

    def fake_chat(messages, **kwargs):
        seen["messages"] = messages
        return (
            f"Focus on Maths with {school['brian'].public_code}. "
            f"Support {school['chanda'].public_code} in English."
        )

    monkeypatch.setattr("app.llm.summary.groq_client.chat", fake_chat)
    res = client.get(url, headers=auth(school["teacher"]))
    assert res.status_code == 200
    body = res.json()
    assert body["ai_generated"] is True
    assert body["flag_count"] == 2 and body["student_count"] == 3
    assert "Brian Phiri" in body["summary"] and "Chanda Zulu" in body["summary"]
    assert school["brian"].public_code not in body["summary"]
    facts = seen["messages"][1]["content"]
    assert f"{school['brian'].public_code}: Mathematics, risk high" in facts
    assert "Brian Phiri" not in facts and "Chanda Zulu" not in facts

    filtered = client.get(url + f"&subject_id={school['english'].id}", headers=auth(school["teacher"])).json()
    assert filtered["flag_count"] == 1

    def broken_chat(messages, **kwargs):
        raise RuntimeError("no key")

    monkeypatch.setattr("app.llm.summary.groq_client.chat", broken_chat)
    fallback = client.get(url, headers=auth(school["teacher"])).json()
    assert fallback["ai_generated"] is False
    assert "English: 1 student to check in with (Chanda Zulu)." in fallback["summary"]
    assert "Mathematics: 1 student to check in with (Brian Phiri)." in fallback["summary"]


def test_teacher_csv_export(client, school):
    url = f"/api/teacher/classes/{school['class_a'].id}/export?term=1"
    res = client.get(url, headers=auth(school["teacher"]))
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/csv")
    assert f"class-{school['class_a'].id}-term-1.csv" in res.headers["content-disposition"]
    rows = list(csv.reader(io.StringIO(res.text)))
    assert rows[0][:4] == ["student_number", "student_name", "subject", "average"]
    brian_maths = next(r for r in rows[1:] if r[0] == "S0002" and r[2] == "Mathematics")
    assert brian_maths[1] == "Brian Phiri"
    assert brian_maths[3:10] == ["45.2", "52.0", "38.0", "52.0", "5", "improving", "True"]
    assert brian_maths[10:] == ["high", "0.82"]

    maths_only = client.get(url + f"&subject_id={school['maths'].id}", headers=auth(school["teacher"]))
    maths_rows = list(csv.reader(io.StringIO(maths_only.text)))[1:]
    assert len(maths_rows) == 3 and {r[2] for r in maths_rows} == {"Mathematics"}


# ---------- student ----------


def test_student_summary_risk_and_what_if(client, school):
    headers = auth(school["amina"].user)
    summary = client.get("/api/student/me/summary", headers=headers)
    assert summary.status_code == 200
    data = summary.json()
    assert data["student"]["name"] == "Amina Banda"
    assert [s["subject"] for s in data["subjects"]] == ["English", "Mathematics"]
    assert data["subjects"][1]["average"] == 61.0
    assert data["weakest_subject"] == "Mathematics"

    risk = client.get("/api/student/me/risk", headers=headers).json()
    assert len(risk) == 1 and risk[0]["subject"] == "Mathematics" and risk[0]["label"] == "low"

    whatif = client.get("/api/student/me/what-if?subject=Mathematics&target=70", headers=headers)
    assert whatif.status_code == 200
    body = whatif.json()
    assert body["ok"] is True
    assert body["needed"] == 88.0 and body["reachable"] is True
    assert body["next_assessment"]["title"] == "Term test"

    missing = client.get("/api/student/me/what-if?subject=History&target=70", headers=headers).json()
    assert missing["ok"] is False

    bad_target = client.get("/api/student/me/what-if?subject=Mathematics&target=150", headers=headers)
    assert bad_target.status_code == 422


def test_student_goals_upsert_and_validation(client, db, school):
    headers = auth(school["amina"].user)
    res = client.put("/api/student/me/goals", json={"subject_id": school["maths"].id, "target_percent": 75}, headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["subject"] == "Mathematics" and body["target_percent"] == 75.0

    summary = client.get("/api/student/me/summary", headers=headers).json()
    maths = next(s for s in summary["subjects"] if s["subject"] == "Mathematics")
    assert maths["goal"] == {"target_percent": 75.0, "gap": 14.0, "on_track": False}

    assert client.put("/api/student/me/goals", json={"subject_id": school["maths"].id, "target_percent": 0}, headers=headers).status_code == 422
    assert client.put("/api/student/me/goals", json={"subject_id": 999999, "target_percent": 60}, headers=headers).status_code == 404
    assert client.put("/api/student/me/goals", json={"subject_id": school["maths"].id, "target_percent": 60}, headers=auth(school["teacher"])).status_code == 403
    db.expire_all()
    assert db.query(AuditLog).filter_by(action="goal_set").count() == 1


def test_student_consent_toggle(client, db, school):
    headers = auth(school["chanda"].user)
    assert school["chanda"].chat_consent is False
    res = client.put("/api/student/me/consent", json={"chat_consent": True}, headers=headers)
    assert res.status_code == 200 and res.json() == {"chat_consent": True}
    me = client.get("/api/auth/me", headers=headers).json()
    assert me["student"]["chat_consent"] is True
    off = client.put("/api/student/me/consent", json={"chat_consent": False}, headers=headers)
    assert off.json() == {"chat_consent": False}
    db.expire_all()
    assert db.get(Student, school["chanda"].id).chat_consent is False
    assert db.query(AuditLog).filter_by(action="chat_consent_changed").count() == 2


def test_student_chat_endpoint_rate_limit_and_wrapping(client, school, monkeypatch):
    headers = auth(school["amina"].user)
    captured = {}

    def fake_answer(db, student, message, display_name=""):
        captured.update(student_id=student.id, message=message, display_name=display_name)
        return {"reply": "You are doing fine.", "intent": "small_talk", "sources": [], "verified": True}

    monkeypatch.setattr("app.llm.chatbot.answer", fake_answer)
    res = client.post("/api/student/me/chat", json={"message": "hello"}, headers=headers)
    assert res.status_code == 200
    assert res.json()["reply"] == "You are doing fine."
    assert captured == {"student_id": school["amina"].id, "message": "hello", "display_name": "Amina Banda"}

    def limited(db, student, message, display_name=""):
        from app.llm.chatbot import RateLimitExceeded

        raise RateLimitExceeded("Daily chat limit reached. Please try again tomorrow.")

    monkeypatch.setattr("app.llm.chatbot.answer", limited)
    over = client.post("/api/student/me/chat", json={"message": "hello"}, headers=headers)
    assert over.status_code == 429
    assert over.json()["detail"] == "Daily chat limit reached. Please try again tomorrow."
    assert client.post("/api/student/me/chat", json={"message": "hi"}, headers=auth(school["teacher"])).status_code == 403


# ---------- admin ----------


def test_admin_overview_and_users(client, db, school, admin):
    headers = auth(admin)
    overview = client.get("/api/admin/overview", headers=headers)
    assert overview.status_code == 200
    assert overview.json() == {
        "users": 7, "admins": 1, "teachers": 2, "students": 4,
        "classes": 2, "subjects": 2, "assessments": 9, "grades": 23,
    }

    students = client.get("/api/admin/users?role=student", headers=headers).json()
    assert len(students) == 4
    amina = next(u for u in students if u["email"] == "amina@example.com")
    assert amina["student"]["student_number"] == "S0001"
    assert amina["student"]["class_name"] == "Grade 10A"
    assert "student" not in client.get("/api/admin/users?role=teacher", headers=headers).json()[0]
    assert client.get("/api/admin/users?role=janitor", headers=headers).status_code == 422

    created = client.post(
        "/api/admin/users",
        json={
            "email": " New.Teacher@Example.com ",
            "password": "secret-pass-1",
            "role": "teacher",
            "display_name": " New Teacher ",
        },
        headers=headers,
    )
    assert created.status_code == 201
    assert created.json()["email"] == "new.teacher@example.com"
    assert created.json()["display_name"] == "New Teacher"
    login = client.post("/api/auth/login", json={"email": "new.teacher@example.com", "password": "secret-pass-1"})
    assert login.status_code == 200 and login.json()["role"] == "teacher"

    duplicate = client.post(
        "/api/admin/users",
        json={"email": "AMINA@example.com", "password": "secret-pass-1", "role": "student",
              "display_name": "Dup", "class_id": school["class_a"].id, "student_number": "S9000"},
        headers=headers,
    )
    assert duplicate.status_code == 409
    missing_class = client.post(
        "/api/admin/users",
        json={"email": "nostu@example.com", "password": "secret-pass-1", "role": "student", "display_name": "No"},
        headers=headers,
    )
    assert missing_class.status_code == 422
    short_pw = client.post(
        "/api/admin/users",
        json={"email": "short@example.com", "password": "short", "role": "teacher", "display_name": "S"},
        headers=headers,
    )
    assert short_pw.status_code == 422
    bad_email = client.post(
        "/api/admin/users",
        json={"email": "not-an-email", "password": "secret-pass-1", "role": "teacher", "display_name": "S"},
        headers=headers,
    )
    assert bad_email.status_code == 422

    new_student = client.post(
        "/api/admin/users",
        json={"email": "new.student@example.com", "password": "secret-pass-1", "role": "student",
              "display_name": "New Student", "class_id": school["class_b"].id, "student_number": "S0100"},
        headers=headers,
    )
    assert new_student.status_code == 201
    assert new_student.json()["student"]["class_name"] == "Grade 10B"
    assert new_student.json()["student"]["chat_consent"] is False

    dup_number = client.post(
        "/api/admin/users",
        json={"email": "another@example.com", "password": "secret-pass-1", "role": "student",
              "display_name": "Another", "class_id": school["class_b"].id, "student_number": "S0100"},
        headers=headers,
    )
    assert dup_number.status_code == 409

    user_id = created.json()["id"]
    updated = client.patch(f"/api/admin/users/{user_id}", json={"display_name": "Renamed", "password": "new-secret-2"}, headers=headers)
    assert updated.status_code == 200 and updated.json()["display_name"] == "Renamed"
    assert client.post("/api/auth/login", json={"email": "new.teacher@example.com", "password": "new-secret-2"}).status_code == 200
    assert client.patch(f"/api/admin/users/{user_id}", json={"class_id": school["class_a"].id}, headers=headers).status_code == 422
    assert client.patch(f"/api/admin/users/{user_id}", json={}, headers=headers).status_code == 422
    assert client.patch("/api/admin/users/999999", json={"display_name": "x"}, headers=headers).status_code == 404

    sid = new_student.json()["id"]
    moved = client.patch(f"/api/admin/users/{sid}", json={"class_id": school["class_a"].id, "student_number": "S0101"}, headers=headers)
    assert moved.status_code == 200
    assert moved.json()["student"]["class_name"] == "Grade 10A"
    assert moved.json()["student"]["student_number"] == "S0101"
    assert client.patch(f"/api/admin/users/{sid}", json={"student_number": "S0001"}, headers=headers).status_code == 409
    audit_actions = {a.action for a in db.query(AuditLog).all()}
    assert {"user_created", "user_updated"} <= audit_actions


def test_admin_classes_subjects_enrolments(client, db, school, admin):
    headers = auth(admin)
    classes = client.get("/api/admin/classes", headers=headers).json()
    assert [c["name"] for c in classes] == ["Grade 10A", "Grade 10B"]
    grade10a = classes[0]
    assert grade10a["student_count"] == 3
    assert [e["subject"] for e in grade10a["enrolments"]] == ["English", "Mathematics", "Mathematics"]
    assert classes[1]["student_count"] == 1 and classes[1]["enrolments"] == []

    created_class = client.post("/api/admin/classes", json={"name": "Grade 11A", "year": 11}, headers=headers)
    assert created_class.status_code == 201
    assert created_class.json()["name"] == "Grade 11A"
    assert client.post("/api/admin/classes", json={"name": "  ", "year": 11}, headers=headers).status_code == 422

    subject = client.post("/api/admin/subjects", json={"name": "Physics", "pass_mark": 45}, headers=headers)
    assert subject.status_code == 201 and subject.json()["pass_mark"] == 45.0
    assert client.post("/api/admin/subjects", json={"name": "physics", "pass_mark": 45}, headers=headers).status_code == 409
    assert client.post("/api/admin/subjects", json={"name": "Chem", "pass_mark": 150}, headers=headers).status_code == 422
    patched = client.patch(f"/api/admin/subjects/{subject.json()['id']}", json={"pass_mark": 55}, headers=headers)
    assert patched.status_code == 200 and patched.json()["pass_mark"] == 55.0
    assert client.patch("/api/admin/subjects/999999", json={"pass_mark": 55}, headers=headers).status_code == 404

    enrolment = client.post(
        "/api/admin/enrolments",
        json={"class_id": school["class_b"].id, "subject_id": school["english"].id, "teacher_id": school["teacher"].id},
        headers=headers,
    )
    assert enrolment.status_code == 201
    body = enrolment.json()
    assert body["class_name"] == "Grade 10B" and body["subject"] == "English" and body["teacher_name"] == "Ms Teacher"

    duplicate = client.post(
        "/api/admin/enrolments",
        json={"class_id": school["class_b"].id, "subject_id": school["english"].id, "teacher_id": school["teacher"].id},
        headers=headers,
    )
    assert duplicate.status_code == 409
    not_teacher = client.post(
        "/api/admin/enrolments",
        json={"class_id": school["class_b"].id, "subject_id": school["maths"].id, "teacher_id": school["amina"].user_id},
        headers=headers,
    )
    assert not_teacher.status_code == 422
    missing_class = client.post(
        "/api/admin/enrolments",
        json={"class_id": 999999, "subject_id": school["maths"].id, "teacher_id": school["teacher"].id},
        headers=headers,
    )
    assert missing_class.status_code == 404

    listed = client.get("/api/admin/enrolments", headers=headers).json()
    assert len(listed) == 4
    deleted = client.delete(f"/api/admin/enrolments/{body['id']}", headers=headers)
    assert deleted.status_code == 200 and deleted.json() == {"deleted": True}
    assert client.delete(f"/api/admin/enrolments/{body['id']}", headers=headers).status_code == 404
    assert len(client.get("/api/admin/enrolments", headers=headers).json()) == 3
    actions = [a.action for a in db.query(AuditLog).order_by(AuditLog.id).all()]
    assert {"class_created", "subject_created", "subject_updated", "enrolment_created", "enrolment_deleted"} <= set(actions)


def test_admin_audit_log_listing(client, school, admin):
    headers = auth(admin)
    client.post("/api/admin/classes", json={"name": "Grade 11A", "year": 11}, headers=headers)
    client.post("/api/admin/classes", json={"name": "Grade 11B", "year": 11}, headers=headers)

    entries = client.get("/api/admin/audit?limit=2", headers=headers)
    assert entries.status_code == 200
    rows = entries.json()
    assert len(rows) == 2
    assert rows[0]["action"] == "class_created" and rows[0]["actor_name"] == "Admin User"
    assert rows[0]["details"]["name"] == "Grade 11B"

    created = client.get("/api/admin/audit?action=class_created", headers=headers).json()
    assert [r["details"]["name"] for r in created] == ["Grade 11B", "Grade 11A"]
    assert client.get("/api/admin/audit?entity=class", headers=headers).status_code == 200
    assert client.get("/api/admin/audit?limit=0", headers=headers).status_code == 422
    assert client.get("/api/admin/audit", headers=auth(school["teacher"])).status_code == 403
