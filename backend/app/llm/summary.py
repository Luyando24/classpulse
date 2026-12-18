import logging

from sqlalchemy.orm import Session

from app.db import Student, User
from app.llm import groq_client
from app.services import analytics as svc

logger = logging.getLogger(__name__)

SUMMARY_SYSTEM_PROMPT = (
    "You write a short, professional weekly summary for a teacher from the FACTS only. "
    "Group students by subject, suggest one practical action per group, and refer to students "
    "only by the codes given. Do not invent students, numbers or links. Under 200 words."
)


def _display_name(db: Session, student: Student) -> str:
    user = db.get(User, student.user_id)
    return user.display_name if user is not None else student.student_number


def _facts(overview: dict, flagged: list[dict], students_by_number: dict, subject_ids) -> str:
    allowed = set(subject_ids) if subject_ids is not None else None
    lines = [
        f"Class has {overview['student_count']} students.",
        f"Support flags this week: {len(flagged)}.",
    ]
    if overview["average"] is not None:
        lines.append(f"Class average: {overview['average']}%.")
    lines.append(
        f"Improving students: {overview['improving_students']}; "
        f"declining students: {overview['declining_students']}."
    )
    for row in overview["subject_comparison"]:
        if allowed is not None and row["subject_id"] not in allowed:
            continue
        if row["average"] is None:
            continue
        pass_rate = round((row["pass_rate"] or 0) * 100, 1)
        lines.append(f"{row['subject']}: average {row['average']}%, pass rate {pass_rate}%.")
    for r in flagged[:15]:
        s = students_by_number.get(r["student_number"])
        if s is None:
            continue
        reasons = "; ".join(r["reasons"]) if r["reasons"] else "none recorded"
        lines.append(f"{s.public_code}: {r['subject']}, risk {r['label']}, reasons: {reasons}")
    return "\n".join(lines)


def template_summary(overview: dict, flagged: list[dict], display_by_number: dict) -> str:
    parts = [
        f"This week the class has {overview['student_count']} students with {len(flagged)} support flags."
    ]
    if overview["average"] is not None:
        parts.append(f"The class average is {overview['average']}%.")
    parts.append(
        f"{overview['improving_students']} students are improving and "
        f"{overview['declining_students']} are declining."
    )
    grouped: dict[str, list[str]] = {}
    for r in flagged:
        grouped.setdefault(r["subject"], []).append(display_by_number.get(r["student_number"], r["student_number"]))
    for subject in sorted(grouped):
        names = grouped[subject]
        shown = ", ".join(names[:10])
        more = "" if len(names) <= 10 else f" and {len(names) - 10} more"
        parts.append(f"{subject}: {len(names)} student{'s' if len(names) != 1 else ''} to check in with ({shown}{more}).")
    return "\n".join(parts)


def weekly_summary(db: Session, class_id: int, term: int, subject_ids: list[int] | None = None) -> dict:
    overview = svc.class_overview(db, class_id, term)
    flagged = svc.latest_predictions(db, class_id, term, labels=("high", "medium"))
    if subject_ids is not None:
        allowed = set(subject_ids)
        flagged = [r for r in flagged if r["subject_id"] in allowed]
    students = db.query(Student).filter_by(class_id=class_id).all()
    students_by_number = {s.student_number: s for s in students}
    by_code = {s.public_code: _display_name(db, s) for s in students}
    display_by_number = {s.student_number: by_code[s.public_code] for s in students}

    facts = _facts(overview, flagged, students_by_number, subject_ids)
    prompt = [
        {"role": "system", "content": SUMMARY_SYSTEM_PROMPT},
        {"role": "user", "content": "FACTS:\n" + facts},
    ]
    ai_generated = False
    try:
        text = groq_client.chat(prompt, temperature=0.3, max_tokens=500)
        if not text or not text.strip():
            raise RuntimeError("empty summary from model")
        ai_generated = True
        for code, name in by_code.items():
            text = text.replace(code, name)
    except Exception:
        logger.warning("Weekly summary LLM unavailable; using template fallback", exc_info=True)
        text = template_summary(overview, flagged, display_by_number)
    return {
        "summary": text,
        "ai_generated": ai_generated,
        "flag_count": len(flagged),
        "student_count": overview["student_count"],
        "term": term,
    }
