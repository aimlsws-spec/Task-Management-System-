"""Process notifications and email right after a change (ADR 007). Runs after the HTTP response was sent, takes the same named
lock as the cron job (so the two never overlap) and never raises. Skips lock/writes completely when nothing is queued."""

import logging

log = logging.getLogger("tms.kick")


def _has_pending_work(send_email: bool) -> bool:
    """Fast read-only check so mutations that produced no notifications/emails do zero locking or writes."""
    from sqlalchemy import select

    from app.core import clock
    from app.core.db import SessionLocal
    from app.modules.notifications.models import EmailLog, OutboxEvent

    try:
        with SessionLocal() as db:
            if db.scalar(select(OutboxEvent.id).where(OutboxEvent.status == "pending").limit(1)) is not None:
                return True
            if send_email:
                now = clock.utcnow()
                if db.scalar(select(EmailLog.id).where(EmailLog.status == "queued", EmailLog.next_attempt_at <= now).limit(1)) is not None:
                    return True
    except Exception:  # noqa: BLE001
        return True
    return False


def kick(send_email: bool = True) -> None:
    try:
        if not _has_pending_work(send_email):
            return
        from app.core.db import SessionLocal
        from app.jobs.scheduler import run_locked

        # Keep HTTP post-response kicks lightweight: relay outbox + fast pooled SMTP batch (max 10 emails); cron handles periodic scans.
        run_locked(SessionLocal, scan=False, send_email=send_email, email_limit=10, update_status=False)
    except Exception:  # noqa: BLE001 - the change itself already succeeded; cron will pick the work up
        log.exception("post-request job pass failed")
