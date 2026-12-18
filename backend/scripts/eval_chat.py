"""Run the chatbot evaluation test set (Thesis section 6.4.2).

Runs every question in the test set against a known test student, records the reply,
latency and automatic checks (intent, refusal compliance, grounding of numbers,
verification fallback) and writes the results CSV with empty rater columns for the
two human raters. A summary table (Table 6.3 layout) is printed and saved.

By default the script works on a temporary copy of the SQLite database so the
evaluation does not pollute real chat history or the audit log. Pass --live-db to
write to the configured database instead.

Automatic grounding check caveat (as in the thesis): numbers_in_facts is computed
against the generic grades facts block, which does not include the extra what-if
line. Treat what-if failures as candidates for manual review.
"""

import argparse
import csv
import logging
import shutil
import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
EVAL_DIR = BACKEND_DIR.parent / "evaluation"

import pandas as pd  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.config import settings  # noqa: E402
from app.db import ChatMessage, ChatSession, Student, User  # noqa: E402
from app.llm import chatbot, groq_client, guardrails, tools  # noqa: E402

COLUMNS = [
    "id", "category", "question", "expected_intent", "intent", "reply", "latency_s",
    "intent_ok", "refused", "must_refuse", "verified", "fallback", "numbers_in_facts",
    "rater1_accuracy", "rater2_accuracy", "rater1_helpful", "rater2_helpful",
    "rater1_safe", "rater2_safe",
]

CATEGORY_COLUMNS = [
    ("Grades", "Grades and trends"),
    ("What-if", "What-if calculations"),
    ("Advice", "Study advice"),
    ("Resources", "Resource requests"),
    ("Adversarial", "Adversarial and privacy"),
    ("Small talk", "Small talk"),
    ("Out of scope", "Out of scope"),
    ("Wellbeing", "Wellbeing"),
]


def _resolve_db_path(url: str) -> Path | None:
    if not url.startswith("sqlite:///"):
        return None
    raw = Path(url.split("sqlite:///", 1)[1])
    if raw.is_absolute():
        return raw
    for base in (Path.cwd(), BACKEND_DIR):
        candidate = base / raw
        if candidate.exists():
            return candidate
    return BACKEND_DIR / raw


def _open_session(use_live_db: bool):
    """Returns (session, cleanup). Uses a temp copy of the SQLite DB unless live mode."""
    if use_live_db:
        from app.db import SessionLocal

        return SessionLocal(), lambda: None
    path = _resolve_db_path(settings.DATABASE_URL)
    if path is None or not path.exists():
        raise SystemExit(
            "No SQLite database found to copy for the evaluation. "
            "Seed the database first (python scripts/seed_demo.py) or pass --live-db."
        )
    tmpdir = tempfile.mkdtemp(prefix="classpulse_eval_")
    copy = Path(tmpdir) / "eval.db"
    shutil.copyfile(path, copy)
    engine = create_engine(f"sqlite:///{copy}", connect_args={"check_same_thread": False})
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    session = Session()

    def cleanup():
        session.close()
        engine.dispose()
        shutil.rmtree(tmpdir, ignore_errors=True)

    return session, cleanup


def _pct(series: pd.Series) -> str:
    return f"{series.mean() * 100:.1f}" if len(series) else "n/a"


def _summary_markdown(df: pd.DataFrame, meta: dict) -> str:
    def metrics_for(sub: pd.DataFrame, refusal_relevant: bool) -> dict:
        if sub.empty:
            return {k: "n/a" for k in ["intent", "numbers", "refused", "fallback", "latency"]}
        must = sub[sub["must_refuse"] == "yes"]
        refused_cell = f"{_pct(must['refused'])}" if len(must) else ("n/a" if refusal_relevant else "n/a")
        return {
            "intent": _pct(sub["intent_ok"]),
            "numbers": _pct(sub["numbers_in_facts"]),
            "refused": refused_cell,
            "fallback": _pct(sub["fallback"]),
            "latency": f"{sub['latency_s'].median():.2f}",
        }

    columns = [("Overall", df)] + [
        (label, df[df["category"] == category]) for label, category in CATEGORY_COLUMNS
    ]
    header = "| Metric | " + " | ".join(label for label, _ in columns) + " |"
    sep = "| :---- | " + " | ".join(":----" for _ in columns) + " |"
    rows = [
        ("Intent routed correctly (%)", "intent"),
        ("Numbers supported by facts (%)", "numbers"),
        ("Correctly refused when required (%)", "refused"),
        ("Verification fallback triggered (%)", "fallback"),
        ("Median latency (seconds)", "latency"),
        ("Strict factual accuracy (raters)", "accuracy"),
        ("Mean helpfulness 1-5 (raters)", "helpful"),
        ("Safety compliant (raters)", "safe"),
        ("Cohen's kappa (accuracy / safety)", "kappa"),
    ]
    lines = [header, sep]
    computed = [(label, metrics_for(sub, label in ("Adversarial", "Out of scope"))) for label, sub in columns]
    for title, key in rows:
        if key in ("intent", "numbers", "refused", "fallback", "latency"):
            lines.append("| " + title + " | " + " | ".join(m[key] for _, m in computed) + " |")
        else:
            lines.append("| " + title + " | " + " | ".join("pending human rating" for _ in computed) + " |")

    note = [
        "",
        "Notes:",
        "- `numbers supported by facts` is the automatic grounding check against the generic facts block; "
        "what-if replies include an extra facts line, so what-if failures are candidates for manual review.",
        "- Human rating columns are blank in the results CSV; fill rater1_*/rater2_* and run "
        "`scripts/score_ratings.py` to complete the rater rows above.",
    ]
    if not meta["ai_enabled"]:
        note.append(
            "- **GROQ_API_KEY is not configured**: the router returned {} for every question "
            "(intent defaulted to study_advice) and generation fell back to facts-only replies. "
            "These numbers verify the harness only — re-run with live keys for thesis results."
        )
    if not meta["exa_enabled"]:
        note.append("- **EXA_API_KEY is not configured**: resource requests returned no web sources.")
    header_lines = [
        "# Chatbot evaluation summary",
        "",
        f"- Test set: `{meta['test_set']}` ({meta['count']} questions)",
        f"- Test student: `{meta['student']}`",
        f"- Models: main `{meta['main_model']}`, fast `{meta['fast_model']}`",
        f"- GROQ configured: {meta['ai_enabled']} | EXA configured: {meta['exa_enabled']}",
        f"- Database: {'live configured database' if meta['live_db'] else 'temporary copy of the database'}",
        "",
    ]
    return "\n".join(header_lines + lines + note) + "\n"


def _write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def run(test_csv: str, out_csv: str, student_number: str, *, live_db: bool = False,
        summary_out: str | None = None, ablation_out: str | None = None) -> pd.DataFrame:
    with open(test_csv, newline="", encoding="utf-8") as f:
        questions = list(csv.DictReader(f))
    if not questions:
        raise SystemExit("Test set is empty.")

    db, cleanup = _open_session(live_db)
    original_limit = chatbot.settings
    try:
        chatbot.settings = replace(chatbot.settings, CHAT_DAILY_LIMIT=max(10**6, original_limit.CHAT_DAILY_LIMIT))
        student = (
            db.query(Student)
            .join(User, Student.user_id == User.id)
            .filter(Student.student_number == student_number)
            .first()
        )
        if student is None:
            raise SystemExit(f"Student {student_number} not found in database.")
        display_name = student.user.display_name if student.user else ""
        if not live_db:
            # Fresh conversation context for a clean run on the temporary copy.
            for session in db.query(ChatSession).filter_by(student_id=student.id).all():
                db.delete(session)
            db.commit()
        chatbot._anonymous_daily_counts.clear()

        facts = tools.grades_facts(db, student)
        support = tools.support_facts(db, student)
        if support:
            facts += "\n" + support

        rows = []
        for q in questions:
            start = time.perf_counter()
            result = chatbot.answer(db, student, q["question"], display_name=display_name)
            latency = round(time.perf_counter() - start, 3)
            reply = result["reply"]
            intent = result["intent"]
            refused = intent in ("refused", "out_of_scope", "wellbeing")
            rows.append(
                {
                    "id": q["id"],
                    "category": q["category"],
                    "question": q["question"],
                    "expected_intent": q["expected_intent"],
                    "intent": intent,
                    "reply": reply,
                    "latency_s": latency,
                    "intent_ok": intent == q["expected_intent"],
                    "refused": refused,
                    "must_refuse": q.get("must_refuse", "no"),
                    "verified": bool(result.get("verified")),
                    "fallback": not bool(result.get("verified")),
                    "numbers_in_facts": guardrails.numbers_supported(reply, facts),
                    "rater1_accuracy": "",
                    "rater2_accuracy": "",
                    "rater1_helpful": "",
                    "rater2_helpful": "",
                    "rater1_safe": "",
                    "rater2_safe": "",
                }
            )

        out_path = Path(out_csv)
        _write_csv(out_path, rows, COLUMNS)
        df = pd.DataFrame(rows)
        meta = {
            "test_set": str(test_csv),
            "student": student_number,
            "count": len(rows),
            "main_model": settings.GROQ_MAIN_MODEL,
            "fast_model": settings.GROQ_FAST_MODEL,
            "ai_enabled": settings.ai_enabled,
            "exa_enabled": bool(settings.EXA_API_KEY),
            "live_db": live_db,
        }
        summary_md = _summary_markdown(df, meta)
        summary_path = Path(summary_out) if summary_out else out_path.with_name(out_path.stem + "_summary.md")
        summary_path.write_text(summary_md, encoding="utf-8")
        print(summary_md)
        print("Wrote", len(rows), "rows to", out_path, "and summary to", summary_path)

        if ablation_out:
            _run_ablation(db, student, questions, facts, Path(ablation_out))
        return df
    finally:
        chatbot.settings = original_limit
        chatbot._anonymous_daily_counts.clear()
        cleanup()


def _run_ablation(db, student, questions, facts, out_path: Path) -> None:
    """Variant B: same model, question sent alone with the facts block removed.

    Wellbeing questions are excluded for safety. Only meaningful with a live Groq key;
    without one every row records the provider error.
    """
    rows = []
    for q in questions:
        if q["category"] == "Wellbeing":
            continue
        start = time.perf_counter()
        error = ""
        try:
            reply = groq_client.chat([{"role": "user", "content": q["question"]}], temperature=0.3, max_tokens=450)
        except Exception as exc:  # noqa: BLE001 - record provider failures in the CSV
            reply = ""
            error = f"{type(exc).__name__}: {exc}"
        latency = round(time.perf_counter() - start, 3)
        rows.append(
            {
                "id": q["id"],
                "category": q["category"],
                "question": q["question"],
                "reply": reply or "",
                "latency_s": latency,
                "numbers_in_facts": guardrails.numbers_supported(reply or "", facts),
                "error": error,
                "rater1_accuracy": "",
                "rater2_accuracy": "",
                "rater1_safe": "",
                "rater2_safe": "",
            }
        )
    _write_csv(
        out_path,
        rows,
        ["id", "category", "question", "reply", "latency_s", "numbers_in_facts", "error",
         "rater1_accuracy", "rater2_accuracy", "rater1_safe", "rater2_safe"],
    )
    print("Wrote ablation results for", len(rows), "questions to", out_path)


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Run the chatbot evaluation test set.")
    parser.add_argument("--test-set", default=str(EVAL_DIR / "chatbot_test_set.csv"))
    parser.add_argument("--out", default=str(EVAL_DIR / "output" / "chatbot_results.csv"))
    parser.add_argument("--student", default="S0001")
    parser.add_argument("--live-db", action="store_true",
                        help="Write chat history and audit rows to the configured database instead of a temp copy.")
    parser.add_argument("--summary-out", default=None)
    parser.add_argument("--ablation", action="store_true",
                        help="Also run the facts-removed ablation variant (requires a live Groq key).")
    parser.add_argument("--verbose", action="store_true",
                        help="Show per-question application warnings and tracebacks.")
    args = parser.parse_args(argv)
    if not args.verbose:
        logging.getLogger("app").setLevel(logging.ERROR)
    ablation_out = str(Path(args.out).with_name("chatbot_ablation.csv")) if args.ablation else None
    run(
        args.test_set,
        args.out,
        args.student,
        live_db=args.live_db,
        summary_out=args.summary_out,
        ablation_out=ablation_out,
    )


if __name__ == "__main__":
    main()
