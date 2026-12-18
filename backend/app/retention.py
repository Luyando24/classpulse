from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.audit import log_action
from app.config import settings
from app.db import AuditLog, ChatDailyUsage, ChatMessage, ChatSession, utcnow


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


def purge_expired(
    db: Session,
    *,
    days: int | None = None,
    now: datetime | None = None,
    dry_run: bool = False,
    actor_id: int | None = None,
) -> dict:
    """Delete chat history and audit entries older than RETENTION_DAYS.

    Chat messages are removed per message; a chat session is removed only when
    it was created before the cutoff and has no messages left. Recent data and
    students/grades/assessments are never touched. The purge itself is logged
    as a `data_retention_purge` audit entry.
    """
    retention_days = settings.RETENTION_DAYS if days is None else int(days)
    if retention_days < 0:
        raise ValueError("days must be zero or positive")
    current = _as_utc(now) if now is not None else utcnow()
    cutoff = current - timedelta(days=retention_days)

    recent_message_sessions = db.query(ChatMessage.session_id).filter(ChatMessage.created_at >= cutoff)
    expiring_sessions = db.query(ChatSession.id).filter(
        ChatSession.created_at < cutoff, ~ChatSession.id.in_(recent_message_sessions)
    )
    summary = {
        "days": retention_days,
        "cutoff": cutoff.isoformat(),
        "dry_run": dry_run,
        "chat_messages": db.query(ChatMessage).filter(ChatMessage.created_at < cutoff).count(),
        "chat_sessions": expiring_sessions.count(),
        "chat_daily_usage": db.query(ChatDailyUsage).filter(ChatDailyUsage.day < cutoff.date()).count(),
        "audit_log": db.query(AuditLog).filter(AuditLog.created_at < cutoff).count(),
    }
    if dry_run:
        return summary

    session_ids = [sid for (sid,) in expiring_sessions.all()]
    db.query(ChatMessage).filter(ChatMessage.created_at < cutoff).delete(synchronize_session=False)
    if session_ids:
        db.query(ChatSession).filter(ChatSession.id.in_(session_ids)).delete(synchronize_session=False)
    db.query(ChatDailyUsage).filter(ChatDailyUsage.day < cutoff.date()).delete(synchronize_session=False)
    db.query(AuditLog).filter(AuditLog.created_at < cutoff).delete(synchronize_session=False)
    log_action(db, actor_id, "data_retention_purge", "system", None, summary)
    db.commit()
    return summary
