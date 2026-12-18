from sqlalchemy.orm import Session

from app.analytics import subject_summary
from app.config import settings
from app.db import Student
from app.services import analytics as svc
from app.services.analytics import student_grades_df


def grades_facts(db: Session, student: Student, term: int | None = None) -> str:
    df = student_grades_df(db, student.id, term)
    if df.empty:
        return "No grades have been recorded for this student yet."
    summary = subject_summary(df, settings.PASS_MARK)
    lines = []
    for _, r in summary.iterrows():
        note = " (below pass mark)" if r["below_pass_mark"] else ""
        lines.append(
            f"{r['subject']}: average {r['average']}%{note}; latest {r['latest']}%; "
            f"trend {r['trend']} ({r['trend_points_per_test']} points per test); "
            f"{r['assessments']} assessments"
        )
    return "SUBJECT SUMMARY (percent):\n" + "\n".join(lines)


def support_facts(db: Session, student: Student, term: int | None = None) -> str:
    flagged = [r for r in svc.student_risk(db, student.id, term) if r["label"] in ("high", "medium")]
    if not flagged:
        return ""
    lines = []
    for r in flagged:
        reasons = "; ".join(r["reasons"]) if r["reasons"] else "no specific reason recorded"
        lines.append(f"- {r['subject']}: extra support may help (reasons: {reasons})")
    return (
        "SUPPORT NOTES (use gentle wording only; these are support signals, not failure predictions):\n"
        + "\n".join(lines)
    )


def whatif_facts(db: Session, student: Student, subject_name: str, target: float) -> str:
    result = svc.what_if(db, student, subject_name, float(target))
    if not result["ok"]:
        if "current_average" in result:
            return (
                f"WHAT-IF for {result['subject']}: current weighted average "
                f"{result['current_average']}%. {result['message']}"
            )
        return result["message"]
    nxt = result["next_assessment"]
    note = f" {result['note']}." if result["note"] else ""
    return (
        f"WHAT-IF for {result['subject']}: current weighted average {result['current_average']}% "
        f"over weight {result['current_weight']:g}. Next assessment: {nxt['title']} "
        f"(weight {nxt['weight']:g}, on {nxt['held_on']}). Target {result['target_percent']:g}%. "
        f"Score needed on it: {result['needed']}%. Reachable: {result['reachable']}.{note}"
    )
