import re

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE = re.compile(r"[+]?[0-9][0-9 -]{7,}[0-9]")


def scrub_text(text: str, known_names=None) -> str:
    """Remove emails, phone numbers and known names from free text."""
    text = EMAIL.sub("[email]", text or "")
    text = PHONE.sub("[number]", text)
    for name in known_names or []:
        for part in str(name).split():
            if len(part) > 2:
                text = re.sub(re.escape(part), "the student", text, flags=re.IGNORECASE)
    return text


def safe_student_context(student, class_year: int) -> dict:
    """Only fields that are safe to share with an external model."""
    return {"student_code": student.public_code, "year_group": class_year}
