"""Timer use cases: start / pause / stop / switch, heartbeat, check-ins, manual daily hours, and daily/average summaries.

Rules: server timestamps only; ONE running timer per employee (row lock + a database unique key); sessions of one
employee never overlap; every change to recorded time leaves a correction row, nothing is silently overwritten."""

from datetime import UTC, date, datetime, time, timedelta

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import get_settings
from app.core.errors import AppError, Conflict, Forbidden, NotFound
from app.modules.audit import service as audit
from app.modules.org.models import Department, Employee
from app.modules.rbac.models import Role, UserRole
from app.modules.rbac.policy import Principal
from app.modules.tasks import state_machine as sm
from app.modules.tasks.models import Project, Task
from app.modules.tasks.service import z
from app.modules.timetracking import queries as q
from app.modules.timetracking.models import TimeCorrection, TimeLog, TimerCheckin
from app.modules.workcal import service as cal

MAX_MANUAL_SECONDS = 16 * 3600
MAX_BACKDATE_DAYS = 14
STARTABLE = ("assigned", "acknowledged", "reopened", "in_progress")


def naive_utc(dt: datetime) -> datetime:
    return dt.astimezone(UTC).replace(tzinfo=None) if dt.tzinfo else dt


def _log(db, p, action, t, before=None, after=None, request=None):
    audit.log(db, p.user.id, action, "task", t.id, before=before, after=after, request=request, task_id=t.id)


def _need_assignee(p: Principal, t: Task) -> Employee:
    if p.employee is None or t.assignee_id != p.employee.id:
        raise Forbidden("Only the person this task is assigned to can do that")
    return p.employee


def _can_track_project(db: Session, p: Principal, pr: Project) -> Employee:
    from app.modules.tasks import projects as proj

    if p.employee is None:
        raise Forbidden("Only an employee can log time on a project")
    emp = p.employee
    allowed = (
        pr.assignee_id == emp.id
        or emp.id in proj.team_ids(db, pr)
        or emp.id in proj.project_qa_ids(db, pr)
        or emp.id in proj.loop.project_head_ids(db, pr)
        or proj.is_leadership(p)
    )
    if not allowed:
        raise Forbidden("You are not assigned to this project")
    return emp


def enforce_cap(db: Session, log: TimeLog | None, now: datetime) -> bool:
    """Close a forgotten timer once it passes its hard cap. The time is kept but flagged as provisional."""
    if log is None or log.ended_at is not None or now < q.cap_for(db, log):
        return False
    q.close(db, log, q.cap_for(db, log), "auto_timeout", source="auto_closed", confirmed=False)
    audit.log(db, None, "TIMER_AUTO_CLOSED", "time_log", log.id, after={"task_id": log.task_id, "project_id": log.project_id, "ended_at": z(log.ended_at)}, task_id=log.task_id)
    return True


def _answer_checkins(db: Session, log: TimeLog, response: str, now: datetime) -> None:
    for c in db.scalars(select(TimerCheckin).where(TimerCheckin.time_log_id == log.id, TimerCheckin.responded_at.is_(None))):
        c.responded_at, c.response = now, response


# ---------------------------------------------------------------- timer (task & project)


def start_timer(db: Session, p: Principal, t: Task, switch: bool, request: Request) -> TimeLog | None:
    emp = _need_assignee(p, t)
    if t.due_at is None:
        raise Conflict("DEADLINE_PENDING", "Waiting for Head to set the task deadline before starting")
    if t.status not in STARTABLE:
        why = {"on_hold": "It is on hold: resume it first.", "blocked": "It is blocked.", "under_review": "It is under review.",
               "completed": "It is already completed.", "cancelled": "It was cancelled."}.get(t.status, "")  # fmt: skip
        raise AppError("TASK_NOT_STARTABLE", f"You cannot start work on this task. {why}".strip(), 409)
    now = clock.utcnow()
    if not get_settings().time_tracking:  # deadlines only: starting just moves the task to "in progress"
        if t.status != "in_progress":
            sm.transition(db, t, "in_progress", p.user.id, "assignee")
        if t.first_started_at is None:
            t.first_started_at = now
            _log(db, p, "TASK_STARTED", t, request=request)
        return None
    q.lock_employee(db, emp.id)
    cur = q.open_session(db, emp.id, lock=True)
    if enforce_cap(db, cur, now):
        cur = None
    if cur is not None:
        other_task = db.get(Task, cur.task_id) if cur.task_id else None
        other_proj = db.get(Project, cur.project_id) if cur.project_id else None
        same_target = cur.task_id == t.id
        if same_target or not switch:
            label = (
                " on this task."
                if same_target
                else f" on {other_task.task_no}."
                if other_task
                else f" on project {other_proj.name}."
                if other_proj
                else "."
            )
            details = (
                {"task_id": other_task.id, "task_no": other_task.task_no, "title": other_task.title}
                if other_task
                else {"project_id": other_proj.id, "project_name": other_proj.name}
                if other_proj
                else {}
            )
            raise AppError("TIMER_ALREADY_ACTIVE", "A timer is already running" + label, 409, details)
        q.close(db, cur, now, "switched")
        _answer_checkins(db, cur, "stop", now)
        if other_task:
            _log(db, p, "TIMER_SWITCHED", other_task, after={"to_task": t.task_no}, request=request)
        else:
            audit.log(db, p.user.id, "TIMER_SWITCHED", "time_log", cur.id, after={"to_task": t.task_no}, request=request)
    if t.status != "in_progress":
        sm.transition(db, t, "in_progress", p.user.id, "assignee")
    if t.first_started_at is None:
        t.first_started_at = now
        _log(db, p, "TASK_STARTED", t, request=request)  # only the FIRST start: managers hear about it once
    local_day = cal.utc_to_local(db, now).date()
    log = TimeLog(
        task_id=t.id,
        project_id=t.project_id,
        employee_id=emp.id,
        work_date=local_day,
        started_at=now,
        source="timer",
        continuous_since=now,
        last_heartbeat_at=now,
        created_by_user_id=p.user.id,
    )
    try:
        with db.begin_nested():
            db.add(log)
            db.flush()
    except IntegrityError as exc:  # another request got in first: the DB unique key is the last line of defence
        raise AppError("TIMER_ALREADY_ACTIVE", "A timer is already running", 409) from exc
    _log(db, p, "TIMER_STARTED", t, after={"time_log_id": log.id}, request=request)
    return log


def stop_timer(db: Session, p: Principal, t: Task, reason: str, request: Request) -> TimeLog:
    """reason is 'paused' or 'stopped' (both end the running session; 'paused' signals intent to continue)."""
    emp = _need_assignee(p, t)
    if not get_settings().time_tracking:
        raise AppError("TIMER_DISABLED", "Time tracking is switched off. Only deadlines matter.", 409)
    now = clock.utcnow()
    q.lock_employee(db, emp.id)
    cur = q.open_session(db, emp.id, lock=True)
    if enforce_cap(db, cur, now):
        raise AppError("NO_ACTIVE_TIMER", "Your timer was already stopped automatically (it ran past the daily limit). Check your time page.", 409)
    if cur is None or cur.task_id != t.id:
        raise AppError("NO_ACTIVE_TIMER", "No timer is running on this task", 409)
    q.close(db, cur, now, reason)
    _answer_checkins(db, cur, "stop", now)
    _log(db, p, "TIMER_PAUSED" if reason == "paused" else "TIMER_STOPPED", t, after={"time_log_id": cur.id, "seconds": cur.duration_seconds}, request=request)
    return cur


def start_project_timer(db: Session, p: Principal, pr: Project, switch: bool, request: Request) -> TimeLog:
    emp = _can_track_project(db, p, pr)
    if pr.status not in ("active", "on_hold"):
        raise AppError("PROJECT_NOT_STARTABLE", "You cannot track time on a completed or archived project.", 409)
    if not get_settings().time_tracking:
        raise AppError("TIMER_DISABLED", "Time tracking is switched off.", 409)
    now = clock.utcnow()
    q.lock_employee(db, emp.id)
    cur = q.open_session(db, emp.id, lock=True)
    if enforce_cap(db, cur, now):
        cur = None
    if cur is not None:
        other_task = db.get(Task, cur.task_id) if cur.task_id else None
        other_proj = db.get(Project, cur.project_id) if cur.project_id else None
        same_project = cur.task_id is None and cur.project_id == pr.id
        if same_project or not switch:
            label = (
                " on this project."
                if same_project
                else f" on {other_task.task_no}."
                if other_task
                else f" on project {other_proj.name}."
                if other_proj
                else "."
            )
            details = (
                {"task_id": other_task.id, "task_no": other_task.task_no, "title": other_task.title}
                if other_task
                else {"project_id": other_proj.id, "project_name": other_proj.name}
                if other_proj
                else {}
            )
            raise AppError("TIMER_ALREADY_ACTIVE", "A timer is already running" + label, 409, details)
        q.close(db, cur, now, "switched")
        _answer_checkins(db, cur, "stop", now)
        if other_task:
            _log(db, p, "TIMER_SWITCHED", other_task, after={"to_project": pr.name}, request=request)
        else:
            audit.log(db, p.user.id, "TIMER_SWITCHED", "time_log", cur.id, after={"to_project": pr.name}, request=request)

    local_day = cal.utc_to_local(db, now).date()
    log = TimeLog(
        task_id=None,
        project_id=pr.id,
        employee_id=emp.id,
        work_date=local_day,
        started_at=now,
        source="timer",
        continuous_since=now,
        last_heartbeat_at=now,
        created_by_user_id=p.user.id,
    )
    try:
        with db.begin_nested():
            db.add(log)
            db.flush()
    except IntegrityError as exc:
        raise AppError("TIMER_ALREADY_ACTIVE", "A timer is already running", 409) from exc
    audit.log(db, p.user.id, "TIMER_STARTED", "project", pr.id, after={"time_log_id": log.id}, request=request)
    return log


def stop_project_timer(db: Session, p: Principal, pr: Project, reason: str, request: Request) -> TimeLog:
    emp = _can_track_project(db, p, pr)
    if not get_settings().time_tracking:
        raise AppError("TIMER_DISABLED", "Time tracking is switched off.", 409)
    now = clock.utcnow()
    q.lock_employee(db, emp.id)
    cur = q.open_session(db, emp.id, lock=True)
    if enforce_cap(db, cur, now):
        raise AppError("NO_ACTIVE_TIMER", "Your timer was already stopped automatically (it ran past the daily limit). Check your time page.", 409)
    if cur is None or not (cur.project_id == pr.id and cur.task_id is None):
        raise AppError("NO_ACTIVE_TIMER", "No timer is running on this project", 409)
    q.close(db, cur, now, reason)
    _answer_checkins(db, cur, "stop", now)
    audit.log(
        db,
        p.user.id,
        "TIMER_PAUSED" if reason == "paused" else "TIMER_STOPPED",
        "project",
        pr.id,
        after={"time_log_id": cur.id, "seconds": cur.duration_seconds},
        request=request,
    )
    return cur


def heartbeat(db: Session, p: Principal) -> dict:
    """Sent every few minutes while the app is open. Only a HINT for the end time of a forgotten timer."""
    if p.employee is None:
        return {"active": False}
    now = clock.utcnow()
    cur = q.open_session(db, p.employee.id)
    if enforce_cap(db, cur, now) or cur is None:
        return {"active": False}
    cur.last_heartbeat_at = now
    return {"active": True}


def continue_session(db: Session, p: Principal) -> dict:
    """'Still working?' -> Continue: the continuous-session clock restarts (check-ins and the cap count from now)."""
    if p.employee is None:
        raise NotFound("Timer")
    now = clock.utcnow()
    q.lock_employee(db, p.employee.id)
    cur = q.open_session(db, p.employee.id, lock=True)
    if enforce_cap(db, cur, now) or cur is None:
        raise AppError("NO_ACTIVE_TIMER", "There is no running timer", 409)
    cur.continuous_since = now
    _answer_checkins(db, cur, "continue", now)
    audit.log(db, p.user.id, "TIMER_CONTINUED", "time_log", cur.id, task_id=cur.task_id)
    return {"continuous_since": z(now), "cap_at": z(q.cap_for(db, cur))}


def active_view(db: Session, p: Principal) -> dict:
    now = clock.utcnow()
    out: dict = {"active": None, "server_time": z(now)}
    if p.employee is None:
        return out
    cur = q.open_session(db, p.employee.id)
    if enforce_cap(db, cur, now):
        cur = None
    if cur is None:
        return out
    t = db.get(Task, cur.task_id) if cur.task_id else None
    pid = cur.project_id or (t.project_id if t else None)
    pr = db.get(Project, pid) if pid else None
    pending = db.scalar(select(TimerCheckin).where(TimerCheckin.time_log_id == cur.id, TimerCheckin.responded_at.is_(None)).order_by(TimerCheckin.id.desc()))
    out["active"] = {
        "time_log_id": cur.id,
        "task": {"id": t.id, "task_no": t.task_no, "title": t.title} if t else None,
        "project": {"id": pr.id, "code": pr.code, "name": pr.name} if pr else None,
        "started_at": z(cur.started_at),
        "elapsed_seconds": q.seconds(db, cur, now),
        "continuous_since": z(cur.continuous_since),
        "cap_at": z(q.cap_for(db, cur)),
        "checkin": {"kind": pending.kind, "at": z(pending.created_at)} if pending else None,
    }
    return out


# ---------------------------------------------------------------- summaries


def _aggregate_logs(db: Session, logs: list[TimeLog], now: datetime, today_local: date) -> dict:
    total = 0
    today_sec = 0
    timer_sec = 0
    manual_sec = 0
    days: set[date] = set()
    for lg in logs:
        secs = q.seconds(db, lg, now)
        total += secs
        wday = q.work_date_for(db, lg)
        days.add(wday)
        if wday == today_local:
            today_sec += secs
        if lg.source == "manual":
            manual_sec += secs
        else:
            timer_sec += secs
    days_count = len(days)
    sess_count = len(logs)
    return {
        "total_seconds": total,
        "today_seconds": today_sec,
        "timer_seconds": timer_sec,
        "manual_seconds": manual_sec,
        "days_worked": days_count,
        "avg_daily_seconds": int(round(total / days_count)) if days_count > 0 else 0,
        "session_count": sess_count,
        "avg_session_seconds": int(round(total / sess_count)) if sess_count > 0 else 0,
    }


def task_time(db: Session, t: Task) -> dict:
    now = clock.utcnow()
    today_local = cal.utc_to_local(db, now).date()
    logs = db.scalars(select(TimeLog).where(TimeLog.task_id == t.id, TimeLog.status == "approved").order_by(TimeLog.started_at.desc())).all()
    agg = _aggregate_logs(db, logs, now, today_local)
    active = agg["total_seconds"]
    end = t.completed_at or t.cancelled_at or now
    running = next((lg for lg in logs if lg.ended_at is None), None)
    from app.modules.collab.blockers import blocked_seconds  # imported here: collab builds on this module

    return {
        "blocked_seconds": blocked_seconds(db, t.id, now),  # waiting on others: reported beside, never inside, active time
        "estimated_seconds": t.estimated_seconds,
        "active_seconds": active,
        "today_seconds": agg["today_seconds"],
        "timer_seconds": agg["timer_seconds"],
        "manual_seconds": agg["manual_seconds"],
        "days_worked": agg["days_worked"],
        "avg_daily_seconds": agg["avg_daily_seconds"],
        "session_count": agg["session_count"],
        "avg_session_seconds": agg["avg_session_seconds"],
        "provisional_seconds": q.provisional_seconds(db, t.id),
        "remaining_seconds": max(0, t.estimated_seconds - active),
        "elapsed_seconds": max(0, int((end - t.assigned_at).total_seconds())),
        "assign_to_start_seconds": int((t.first_started_at - t.assigned_at).total_seconds()) if t.first_started_at else None,
        "running": running is not None,
        "sessions": [session_dict(db, lg, now) for lg in sorted(logs, key=lambda x: x.started_at)],
    }


def project_time(db: Session, pr: Project, viewer_emp_id: int | None = None) -> dict:
    now = clock.utcnow()
    today_local = cal.utc_to_local(db, now).date()
    task_ids = list(db.scalars(select(Task.id).where(Task.project_id == pr.id)))
    cond = TimeLog.project_id == pr.id
    if task_ids:
        cond = cond | TimeLog.task_id.in_(task_ids)
    logs = db.scalars(select(TimeLog).where(cond, TimeLog.status == "approved").order_by(TimeLog.started_at.desc())).all()
    agg = _aggregate_logs(db, logs, now, today_local)

    # Per-task & per-employee breakdown
    tasks_with_time: set[int] = set()
    by_emp: dict[int, list[TimeLog]] = {}
    for lg in logs:
        if lg.task_id:
            tasks_with_time.add(lg.task_id)
        by_emp.setdefault(lg.employee_id, []).append(lg)

    emp_names = (
        dict(db.execute(select(Employee.id, Employee.full_name).where(Employee.id.in_(by_emp.keys()))).all())
        if by_emp
        else {}
    )
    task_map = (
        {t.id: t for t in db.scalars(select(Task).where(Task.id.in_(tasks_with_time)))}
        if tasks_with_time
        else {}
    )

    emp_rows = []
    for eid, elogs in by_emp.items():
        eagg = _aggregate_logs(db, elogs, now, today_local)
        emp_rows.append(
            {
                "employee_id": eid,
                "full_name": emp_names.get(eid, f"Employee #{eid}"),
                "today_seconds": eagg["today_seconds"],
                "total_seconds": eagg["total_seconds"],
                "timer_seconds": eagg["timer_seconds"],
                "manual_seconds": eagg["manual_seconds"],
                "days_worked": eagg["days_worked"],
                "avg_daily_seconds": eagg["avg_daily_seconds"],
            }
        )
    emp_rows.sort(key=lambda r: (r["today_seconds"], r["total_seconds"]), reverse=True)

    direct_running = bool(
        viewer_emp_id
        and any(lg.employee_id == viewer_emp_id and lg.ended_at is None and lg.task_id is None and lg.project_id == pr.id for lg in logs)
    )
    avg_per_task = int(round(agg["total_seconds"] / len(tasks_with_time))) if tasks_with_time else 0
    return {
        "total_seconds": agg["total_seconds"],
        "today_seconds": agg["today_seconds"],
        "timer_seconds": agg["timer_seconds"],
        "manual_seconds": agg["manual_seconds"],
        "days_worked": agg["days_worked"],
        "avg_daily_seconds": agg["avg_daily_seconds"],
        "tasks_with_time": len(tasks_with_time),
        "avg_per_task_seconds": avg_per_task,
        "running": direct_running,
        "by_employee": emp_rows,
        "sessions": [
            {
                **session_dict(db, lg, now),
                "employee_name": emp_names.get(lg.employee_id),
                "task_no": task_map[lg.task_id].task_no if lg.task_id and lg.task_id in task_map else None,
                "task_title": task_map[lg.task_id].title if lg.task_id and lg.task_id in task_map else None,
            }
            for lg in logs[:50]
        ],
    }


def session_dict(db: Session, lg: TimeLog, now: datetime) -> dict:
    return {
        "id": lg.id,
        "task_id": lg.task_id,
        "project_id": lg.project_id,
        "employee_id": lg.employee_id,
        "work_date": q.work_date_for(db, lg).isoformat(),
        "started_at": z(lg.started_at),
        "ended_at": z(lg.ended_at),
        "seconds": q.seconds(db, lg, now),
        "source": lg.source,
        "end_reason": lg.end_reason,
        "confirmed": lg.confirmed,
        "running": lg.ended_at is None,
        "note": lg.note,
    }


# ---------------------------------------------------------------- manual daily hours + corrections


def _validate_range(start: datetime, end: datetime, now: datetime) -> None:
    if end <= start:
        raise AppError("INVALID_TIME_RANGE", "The end must be after the start", 422)
    if (end - start).total_seconds() > MAX_MANUAL_SECONDS:
        raise AppError("TIME_RANGE_TOO_LONG", "A single entry can be at most 16 hours", 422)
    if end > now:
        raise AppError("TIME_IN_FUTURE", "You cannot record time in the future", 422)
    if start < now - timedelta(days=MAX_BACKDATE_DAYS):
        raise AppError("TIME_TOO_OLD", f"Time can only be added for the last {MAX_BACKDATE_DAYS} days", 422)


def log_manual_daily(
    db: Session,
    p: Principal,
    *,
    task_id: int | None,
    project_id: int | None,
    hours: int,
    minutes: int,
    work_date: date | None,
    note: str,
    request: Request,
) -> TimeLog:
    """Simple daily hours entry when an employee forgot to click Start/End on an assigned task or project."""
    from app.modules.tasks import projects as proj_mod
    from app.modules.tasks import service as task_service

    if p.employee is None:
        raise Forbidden("Only an employee profile can log work hours")
    emp = p.employee
    total_seconds = int(hours) * 3600 + int(minutes) * 60
    if total_seconds < 60:
        raise AppError("INVALID_DURATION", "Enter at least 1 minute of work.", 422)
    if total_seconds > MAX_MANUAL_SECONDS:
        raise AppError("TIME_RANGE_TOO_LONG", "A single manual entry can be at most 16 hours.", 422)

    clean_note = (note or "").strip()
    if len(clean_note) < 3:
        raise AppError("NOTE_REQUIRED", "Add a brief note describing what you worked on.", 422)

    now = clock.utcnow()
    today_local = cal.utc_to_local(db, now).date()
    wdate = work_date or today_local
    if wdate > today_local:
        raise AppError("TIME_IN_FUTURE", "You cannot log hours for a future date.", 422)
    if wdate < today_local - timedelta(days=MAX_BACKDATE_DAYS):
        raise AppError("TIME_TOO_OLD", f"Manual hours can only be logged for today or the last {MAX_BACKDATE_DAYS} days.", 422)

    if task_id is None and project_id is None:
        raise AppError("TARGET_REQUIRED", "Select a task or project to log hours against.", 422)

    target_task: Task | None = None
    target_project_id: int | None = project_id
    if task_id is not None:
        target_task = task_service.get_visible_task(db, p, task_id)
        if target_task.assignee_id != emp.id and not proj_mod.is_leadership(p):
            raise Forbidden("You can only log work hours on tasks assigned to you.")
        target_project_id = target_task.project_id or project_id
    elif project_id is not None:
        pr = proj_mod.visible_project(db, p, project_id)
        _can_track_project(db, p, pr)
        target_project_id = pr.id

    # Guard total manual hours on a single day <= 24h
    existing_manual = int(
        db.scalar(
            select(func.coalesce(func.sum(TimeLog.duration_seconds), 0)).where(
                TimeLog.employee_id == emp.id,
                TimeLog.work_date == wdate,
                TimeLog.source == "manual",
                TimeLog.status == "approved",
            )
        )
        or 0
    )
    if existing_manual + total_seconds > 24 * 3600:
        raise AppError("DAILY_LIMIT_EXCEEDED", "Total manual hours for a single day cannot exceed 24 hours.", 422)

    # Anchor ended_at / started_at cleanly inside `wdate`
    if wdate == today_local:
        end_utc = now
    else:
        end_utc = cal.local_to_utc(db, datetime.combine(wdate, time(18, 0)))
    start_utc = end_utc - timedelta(seconds=total_seconds)

    if target_task is not None:
        if target_task.status == "assigned" and target_task.assignee_id == emp.id:
            sm.transition(db, target_task, "in_progress", p.user.id, "assignee")
        if target_task.first_started_at is None:
            target_task.first_started_at = start_utc

    lg = TimeLog(
        task_id=target_task.id if target_task else None,
        project_id=target_project_id,
        employee_id=emp.id,
        work_date=wdate,
        started_at=start_utc,
        ended_at=end_utc,
        duration_seconds=total_seconds,
        source="manual",
        end_reason="manual_daily",
        status="approved",
        confirmed=True,
        note=clean_note,
        created_by_user_id=p.user.id,
    )
    db.add(lg)
    db.flush()
    audit.log(
        db,
        p.user.id,
        "MANUAL_DAILY_TIME_ADDED",
        "task" if target_task else "project",
        target_task.id if target_task else target_project_id,
        after={
            "time_log_id": lg.id,
            "work_date": wdate.isoformat(),
            "seconds": total_seconds,
            "note": clean_note,
        },
        request=request,
        task_id=target_task.id if target_task else None,
    )
    return lg


def delete_manual_log(db: Session, p: Principal, lg: TimeLog, request: Request) -> None:
    if lg.source != "manual":
        raise AppError("CANNOT_DELETE_TIMER", "Timer sessions cannot be deleted; ask your manager to adjust them if needed.", 409)
    is_owner_entry = p.employee is not None and lg.employee_id == p.employee.id
    today_local = cal.utc_to_local(db, clock.utcnow()).date()
    if is_owner_entry:
        if q.work_date_for(db, lg) != today_local:
            raise Forbidden("You can only remove your own manual entry on the same day.")
    elif not _can_decide(p, lg.employee_id):
        raise NotFound("Time entry")
    audit.log(
        db,
        p.user.id,
        "MANUAL_TIME_DELETED",
        "time_log",
        lg.id,
        before={"seconds": lg.duration_seconds, "work_date": q.work_date_for(db, lg).isoformat(), "note": lg.note},
        task_id=lg.task_id,
        request=request,
    )
    db.delete(lg)
    db.flush()


def daily_summary(
    db: Session,
    p: Principal,
    *,
    target_date: date | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    employee_id: int | None = None,
    project_id: int | None = None,
    company_id: int | None = None,
) -> dict:
    """Team/Self daily hours breakdown (Today + Avg/Day + Avg/Task + Project/Task drill-down)."""
    now = clock.utcnow()
    today_local = cal.utc_to_local(db, now).date()
    tdate = target_date or today_local
    d_to = date_to or tdate
    d_from = date_from or (d_to - timedelta(days=6))
    if d_from > d_to:
        d_from, d_to = d_to, d_from

    scope_ids = p.scope_employee_ids("time.view")
    emp_q = select(Employee, Department.name).outerjoin(Department, Department.id == Employee.department_id).where(Employee.status != "inactive")
    if scope_ids is not None:
        emp_q = emp_q.where(Employee.id.in_(scope_ids) if scope_ids else Employee.id == -1)
    if employee_id is not None:
        emp_q = emp_q.where(Employee.id == employee_id)
    if company_id is not None:
        if not p.can_access_company(company_id):
            raise Forbidden("Access denied for this company")
        emp_q = emp_q.where(Employee.company_id == company_id)

    visible_emps: list[tuple[Employee, str | None]] = []
    for emp, dname in db.execute(emp_q.order_by(Employee.full_name)).all():
        if company_id is None and getattr(emp, "company_id", None) and not p.can_access_company(emp.company_id):
            continue
        visible_emps.append((emp, dname))

    emp_ids = [e.id for e, _ in visible_emps]
    if not emp_ids:
        return {
            "date": tdate.isoformat(),
            "date_from": d_from.isoformat(),
            "date_to": d_to.isoformat(),
            "summary": {
                "employees_logged_today": 0,
                "total_today_seconds": 0,
                "avg_hours_per_active_employee": 0,
                "period_total_seconds": 0,
                "avg_daily_seconds": 0,
            },
            "employees": [],
        }

    # Fetch logs covering [d_from, d_to] OR tdate OR currently running
    earliest = min(d_from, tdate)
    latest = max(d_to, tdate)
    log_stmt = select(TimeLog).where(
        TimeLog.employee_id.in_(emp_ids),
        TimeLog.status == "approved",
        (
            (TimeLog.work_date >= earliest) & (TimeLog.work_date <= latest)
            | (TimeLog.work_date.is_(None) & (TimeLog.started_at >= cal.local_to_utc(db, datetime.combine(earliest, time.min))))
            | TimeLog.ended_at.is_(None)
        ),
    )
    all_logs = db.scalars(log_stmt.order_by(TimeLog.started_at.desc())).all()

    task_ids = {lg.task_id for lg in all_logs if lg.task_id}
    task_map = {t.id: t for t in db.scalars(select(Task).where(Task.id.in_(task_ids)))} if task_ids else {}
    proj_ids = {lg.project_id for lg in all_logs if lg.project_id} | {t.project_id for t in task_map.values() if t.project_id}
    proj_map = {pr.id: pr for pr in db.scalars(select(Project).where(Project.id.in_(proj_ids)))} if proj_ids else {}

    logs_by_emp: dict[int, list[TimeLog]] = {}
    for lg in all_logs:
        t = task_map.get(lg.task_id) if lg.task_id else None
        effective_pid = lg.project_id or (t.project_id if t else None)
        if project_id is not None and effective_pid != project_id:
            continue
        logs_by_emp.setdefault(lg.employee_id, []).append(lg)

    rows = []
    total_today_all = 0
    total_period_all = 0
    active_emp_today = 0

    for emp, dept_name in visible_emps:
        elogs = logs_by_emp.get(emp.id, [])
        today_timer = 0
        today_manual = 0
        period_total = 0
        days_worked: set[date] = set()
        tasks_period: set[int] = set()
        active_timer = None
        breakdown_map: dict[tuple[int | None, int | None], dict] = {}

        for lg in elogs:
            secs = q.seconds(db, lg, now)
            wday = q.work_date_for(db, lg)
            t = task_map.get(lg.task_id) if lg.task_id else None
            pid = lg.project_id or (t.project_id if t else None)
            pr = proj_map.get(pid) if pid else None

            if lg.ended_at is None:
                active_timer = {
                    "time_log_id": lg.id,
                    "task_id": t.id if t else None,
                    "task_no": t.task_no if t else None,
                    "title": t.title if t else None,
                    "project_id": pr.id if pr else None,
                    "project_name": pr.name if pr else None,
                    "started_at": z(lg.started_at),
                    "elapsed_seconds": secs,
                }

            if d_from <= wday <= d_to:
                period_total += secs
                days_worked.add(wday)
                if lg.task_id:
                    tasks_period.add(lg.task_id)

            if wday == tdate:
                if lg.source == "manual":
                    today_manual += secs
                else:
                    today_timer += secs
                key = (lg.task_id, pid)
                b = breakdown_map.setdefault(
                    key,
                    {
                        "task_id": t.id if t else None,
                        "task_no": t.task_no if t else None,
                        "task_title": t.title if t else None,
                        "project_id": pr.id if pr else None,
                        "project_name": pr.name if pr else None,
                        "total_seconds": 0,
                        "timer_seconds": 0,
                        "manual_seconds": 0,
                        "entries": [],
                    },
                )
                b["total_seconds"] += secs
                if lg.source == "manual":
                    b["manual_seconds"] += secs
                else:
                    b["timer_seconds"] += secs
                b["entries"].append(
                    {
                        "id": lg.id,
                        "seconds": secs,
                        "source": lg.source,
                        "note": lg.note,
                        "started_at": z(lg.started_at),
                        "ended_at": z(lg.ended_at),
                        "running": lg.ended_at is None,
                    }
                )

        today_total = today_timer + today_manual
        if today_total > 0:
            active_emp_today += 1
        total_today_all += today_total
        total_period_all += period_total

        avg_daily = int(round(period_total / len(days_worked))) if days_worked else 0
        avg_task = int(round(period_total / len(tasks_period))) if tasks_period else 0

        rows.append(
            {
                "employee_id": emp.id,
                "employee_code": emp.employee_code,
                "full_name": emp.full_name,
                "job_title": emp.job_title,
                "department_name": dept_name,
                "today_seconds": today_total,
                "today_timer_seconds": today_timer,
                "today_manual_seconds": today_manual,
                "period_seconds": period_total,
                "days_worked": len(days_worked),
                "avg_daily_seconds": avg_daily,
                "tasks_worked_count": len(tasks_period),
                "avg_task_seconds": avg_task,
                "active_timer": active_timer,
                "today_breakdown": sorted(breakdown_map.values(), key=lambda x: x["total_seconds"], reverse=True),
            }
        )

    rows.sort(key=lambda r: (r["today_seconds"], r["active_timer"] is not None, r["period_seconds"]), reverse=True)
    avg_emp_today = int(round(total_today_all / active_emp_today)) if active_emp_today else 0
    avg_daily_team = int(round(sum(r["avg_daily_seconds"] for r in rows if r["days_worked"] > 0) / max(1, sum(1 for r in rows if r["days_worked"] > 0))))
    return {
        "date": tdate.isoformat(),
        "date_from": d_from.isoformat(),
        "date_to": d_to.isoformat(),
        "summary": {
            "employees_logged_today": active_emp_today,
            "total_today_seconds": total_today_all,
            "avg_hours_per_active_employee": avg_emp_today,
            "period_total_seconds": total_period_all,
            "avg_daily_seconds": avg_daily_team,
        },
        "employees": rows,
    }


def request_missing_time(db: Session, p: Principal, t: Task, start: datetime, end: datetime, reason: str, request: Request) -> TimeCorrection:
    emp = _need_assignee(p, t)
    start, end, now = naive_utc(start), naive_utc(end), clock.utcnow()
    _validate_range(start, end, now)
    if len(reason.strip()) < 5:
        raise AppError("REASON_REQUIRED", "Please explain why this time was not recorded", 422)
    if q.overlapping(db, emp.id, start, end, now):
        raise AppError("TIME_OVERLAP", "That period overlaps time you already recorded", 409)
    c = TimeCorrection(task_id=t.id, employee_id=emp.id, kind="add", new_started_at=start, new_ended_at=end, reason=reason.strip(),
                       requested_by_user_id=p.user.id)  # fmt: skip
    db.add(c)
    db.flush()
    _log(db, p, "TIME_CORRECTION_REQUESTED", t, after={"correction_id": c.id, "from": z(start), "to": z(end)}, request=request)
    return c


def correction_dict(c: TimeCorrection) -> dict:
    return {
        "id": c.id, "task_id": c.task_id, "employee_id": c.employee_id, "time_log_id": c.time_log_id, "kind": c.kind,
        "old_started_at": z(c.old_started_at), "old_ended_at": z(c.old_ended_at), "new_started_at": z(c.new_started_at),
        "new_ended_at": z(c.new_ended_at), "reason": c.reason, "status": c.status, "decision_note": c.decision_note,
        "created_at": z(c.created_at), "decided_at": z(c.decided_at),
    }  # fmt: skip


def _can_decide(p: Principal, employee_id: int) -> bool:
    return p.has("time.correct.approve") and p.can_see("time.correct.approve", employee_id) and not (p.employee and p.employee.id == employee_id)


def decide_correction(db: Session, p: Principal, c: TimeCorrection, approve: bool, note: str | None, request: Request) -> TimeCorrection:
    if not _can_decide(p, c.employee_id):
        raise NotFound("Correction")  # outside scope looks like missing; nobody approves their own time
    if c.status != "pending":
        raise Conflict("ALREADY_DECIDED", "This request was already decided")
    now = clock.utcnow()
    if approve:
        q.lock_employee(db, c.employee_id)
        if q.overlapping(db, c.employee_id, c.new_started_at, c.new_ended_at, now):
            raise AppError("TIME_OVERLAP", "That period now overlaps recorded time; ask the employee to adjust the request", 409)
        t = db.get(Task, c.task_id)
        wdate = cal.utc_to_local(db, c.new_started_at).date()
        db.add(
            TimeLog(
                task_id=c.task_id,
                project_id=t.project_id if t else None,
                employee_id=c.employee_id,
                work_date=wdate,
                started_at=c.new_started_at,
                ended_at=c.new_ended_at,
                duration_seconds=int((c.new_ended_at - c.new_started_at).total_seconds()),
                source="manual",
                end_reason="stopped",
                confirmed=True,
                note=c.reason,
                created_by_user_id=c.requested_by_user_id,
            )
        )
    c.status = "approved" if approve else "rejected"
    c.decided_by_user_id, c.decided_at, c.decision_note = p.user.id, now, (note or None)
    audit.log(db, p.user.id, "TIME_CORRECTION_APPROVED" if approve else "TIME_CORRECTION_REJECTED", "time_correction", c.id,
              after={"employee_id": c.employee_id, "note": note}, task_id=c.task_id, request=request)  # fmt: skip
    return c


def adjust_log(db: Session, p: Principal, lg: TimeLog, start: datetime, end: datetime, reason: str, request: Request) -> TimeLog:
    """A manager corrects a closed session directly. The old values are kept in a correction row."""
    if not _can_decide(p, lg.employee_id):
        raise NotFound("Time entry")
    if lg.ended_at is None:
        raise AppError("SESSION_RUNNING", "Stop the timer before adjusting this entry", 409)
    start, end, now = naive_utc(start), naive_utc(end), clock.utcnow()
    _validate_range(start, end, now)
    if len(reason.strip()) < 5:
        raise AppError("REASON_REQUIRED", "A reason is required", 422)
    q.lock_employee(db, lg.employee_id)
    if q.overlapping(db, lg.employee_id, start, end, now, exclude_log_id=lg.id):
        raise AppError("TIME_OVERLAP", "That period overlaps another recorded session", 409)
    db.add(TimeCorrection(task_id=lg.task_id, employee_id=lg.employee_id, time_log_id=lg.id, kind="edit",
                          old_started_at=lg.started_at, old_ended_at=lg.ended_at, new_started_at=start, new_ended_at=end,
                          reason=reason.strip(), status="approved", requested_by_user_id=p.user.id,
                          decided_by_user_id=p.user.id, decided_at=now))  # fmt: skip
    lg.started_at, lg.ended_at, lg.duration_seconds, lg.confirmed = start, end, int((end - start).total_seconds()), True
    lg.work_date = cal.utc_to_local(db, start).date()
    audit.log(db, p.user.id, "TIME_LOG_ADJUSTED", "time_log", lg.id, after={"from": z(start), "to": z(end), "reason": reason}, task_id=lg.task_id, request=request)
    return lg


def confirm_log(db: Session, p: Principal, lg: TimeLog, new_end: datetime | None, request: Request) -> TimeLog:
    """The employee confirms an auto-closed session. They may SHORTEN it freely (that only lowers hours);
    anything longer needs a manager (adjust / missing-time request)."""
    if p.employee is None or lg.employee_id != p.employee.id:
        raise NotFound("Time entry")
    if lg.source != "auto_closed" or lg.confirmed or lg.ended_at is None:
        raise Conflict("NOT_UNCONFIRMED", "This entry does not need confirmation")
    end = naive_utc(new_end) if new_end else lg.ended_at
    if end > lg.ended_at:
        raise AppError("EXTENSION_NEEDS_APPROVAL", "You can shorten an auto-closed session here. To add time, request missing time.", 422)
    if end < lg.started_at:
        raise AppError("INVALID_TIME_RANGE", "The end cannot be before the start", 422)
    if end != lg.ended_at:
        db.add(TimeCorrection(task_id=lg.task_id, employee_id=lg.employee_id, time_log_id=lg.id, kind="trim",
                              old_started_at=lg.started_at, old_ended_at=lg.ended_at, new_started_at=lg.started_at, new_ended_at=end,
                              reason="Employee confirmed an auto-closed timer and shortened it", status="approved",
                              requested_by_user_id=p.user.id, decided_by_user_id=p.user.id, decided_at=clock.utcnow()))  # fmt: skip
        lg.ended_at, lg.duration_seconds = end, int((end - lg.started_at).total_seconds())
    lg.confirmed = True
    audit.log(db, p.user.id, "TIME_LOG_CONFIRMED", "time_log", lg.id, after={"ended_at": z(lg.ended_at)}, task_id=lg.task_id, request=request)
    return lg


def unconfirmed_for(db: Session, p: Principal) -> list[dict]:
    if p.employee is None:
        return []
    now = clock.utcnow()
    rows = db.scalars(select(TimeLog).where(TimeLog.employee_id == p.employee.id, TimeLog.source == "auto_closed", TimeLog.confirmed.is_(False),
                                            TimeLog.ended_at.is_not(None), TimeLog.status == "approved").order_by(TimeLog.started_at)).all()  # fmt: skip
    out = []
    for lg in rows:
        t = db.get(Task, lg.task_id) if lg.task_id else None
        pid = lg.project_id or (t.project_id if t else None)
        pr = db.get(Project, pid) if pid else None
        hint = lg.last_heartbeat_at or lg.started_at  # last moment we saw the app open: a SUGGESTED end only
        out.append(
            {
                **session_dict(db, lg, now),
                "task": {"id": t.id, "task_no": t.task_no, "title": t.title} if t else None,
                "project": {"id": pr.id, "code": pr.code, "name": pr.name} if pr else None,
                "suggested_end": z(min(max(hint, lg.started_at), lg.ended_at)),
            }
        )
    return out
