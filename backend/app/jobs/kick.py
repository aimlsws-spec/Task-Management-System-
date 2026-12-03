"""Process notifications and email right after a change (ADR 007). Runs after the HTTP response was sent, takes the same named
lock as the cron job (so the two never overlap) and never raises. The reminder scan is throttled to once a minute per worker."""

import logging
import time

log = logging.getLogger("tms.kick")
_last_scan = float("-inf")


def should_scan() -> bool:
    return time.monotonic() - _last_scan >= 60


def _recently_scanned() -> bool:
    """Check DB scheduler_status so multiple Passenger workers do not re-run minute scans within 45 s."""
    from datetime import datetime

    from app.core import clock
    from app.core.db import SessionLocal
    from app.modules.audit.models import SystemSetting

    try:
        with SessionLocal() as db:
            st = db.get(SystemSetting, "scheduler_status")
            val = st.value if st and isinstance(st.value, dict) else None
            last = val.get("last_tick_at") if val and val.get("scanned") else None
            if not last:
                return False
            dt = datetime.fromisoformat(str(last).removesuffix("Z"))
            return (clock.utcnow() - dt).total_seconds() < 45
    except Exception:  # noqa: BLE001
        return False


def kick(send_email: bool = True) -> None:
    global _last_scan
    try:
        from app.core.db import SessionLocal
        from app.jobs.scheduler import run_locked

        scan = (time.monotonic() - _last_scan >= 60) and not _recently_scanned()
        result = run_locked(SessionLocal, scan=scan, send_email=send_email)
        if result is not None and (scan or _recently_scanned()):
            _last_scan = time.monotonic()
    except Exception:  # noqa: BLE001 - the change itself already succeeded; cron will pick the work up
        log.exception("post-request job pass failed")
