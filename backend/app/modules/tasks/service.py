"""Task use cases. Authorization = permission AND scope AND object rules (rank, ownership, status machine)."""

from datetime import date, datetime, time, timedelta

from fastapi import Request
from sqlalchemy import and_, case, false, func, or_, select, true
from sqlalchemy.orm import Session, aliased

from app.core import clock
from app.core.config import get_settings
from app.core.errors import AppError, Forbidden, NotFound
from app.core.grace import late_cutoff
from app.modules.audit import service as audit
from app.modules.audit.models import ActivityLog
from app.modules.auth.models import User
from app.modules.org.models import Department, Employee
from app.modules.rbac.models import Role, UserRole
from app.modules.rbac.policy import Principal, user_max_rank
from app.modules.tasks import loop
from app.modules.tasks import state_machine as sm
from app.modules.tasks.models import (
    OPEN_STATUSES,
    PRIORITIES,
    PRIORITY_RANK,
    TERMINAL,
    ExtensionRequest,
    Project,
    ProjectHead,
    ProjectQAMember,
    Task,
    TaskAssignment,
    TaskCategory,
    TaskDeadlineHistory,
    TaskHead,
    TaskQAMember,
    TaskStatusHistory,
    TaskType,
)
from app.modules.timetracking import queries as tq
from app.modules.workcal import service as cal

DEFAULT_ESTIMATE_HOURS = 8  # nobody types an effort estimate any more; this keeps workload numbers defined
SELF_STATES = ("active", "on_leave")  # employees who can hold tasks
LEADERSHIP_ROLES = {"owner", "ceo"}
PEER_LEADER_ROLES = {"ceo", "department_head", "sub_head"}


def is_leadership(p: Principal) -> bool:
    return bool(set(p.roles) & LEADERSHIP_ROLES) or getattr(p, "is_owner", False)


def can_edit_task(p: Principal, t: Task) -> bool:
    """CEO and Founder can edit any task in their company; other creators (COO/Head/SubHead) may edit only tasks they created."""
    if not p.can_access_company(getattr(t, "company_id", 1)):
        return False
    if is_leadership(p) and can_manage(p, t, "task.edit"):
        return True
    return bool(
        p.employee is not None
        and t.assigned_by_id == p.employee.id
        and (p.has("task.edit") or p.has("task.create"))
    )


def can_delete_task(p: Principal, t: Task) -> bool:
    """Only CEO and Founder have authority to permanently delete tasks."""
    return is_leadership(p) and p.can_access_company(getattr(t, "company_id", 1))


def z(dt: datetime | None) -> str | None:
    return dt.isoformat() + "Z" if dt else None


# ------------------------------------------------------------------ visibility / authorization


def visible_clause(p: Principal):
    """Tasks I may see: held by someone in my `task.view` scope, or created (assigned) by me, or where I am head/subhead/QA."""
    cids = p.company_ids()
    company_filter = Task.company_id.in_(cids) if cids is not None else true()
    ids = p.scope_employee_ids("task.view")
    if ids is None:
        return company_filter
    me = p.employee.id if p.employee else -1
    heads_project = Task.project_id.in_(
        select(Project.id).where(
            or_(
                Project.head_employee_id == me,
                Project.sub_head_employee_id == me,
                Project.qa_employee_id == me,
                Project.id.in_(select(ProjectQAMember.project_id).where(ProjectQAMember.employee_id == me)),
                Project.id.in_(select(ProjectHead.project_id).where(ProjectHead.employee_id == me)),
            )
        )
    )
    from app.modules.org.models import DepartmentHead, ReportingRelationship

    tests_dept = Task.assignee_id.in_(
        select(Employee.id).where(
            Employee.department_id.in_(
                select(Department.id).where(
                    or_(
                        Department.qa_employee_id == me,
                        Department.head_employee_id == me,
                        Department.sub_head_employee_id == me,
                        Department.id.in_(select(DepartmentHead.department_id).where(DepartmentHead.employee_id == me)),
                    )
                )
            )
        )
    )
    managed = p.managed_department_ids()
    direct_reports = (
        and_(
            Task.department_id.in_(managed),
            Task.assignee_id.in_(
                select(ReportingRelationship.employee_id).where(
                    ReportingRelationship.reports_to_id == me,
                    ReportingRelationship.effective_to.is_(None),
                )
            ),
        )
        if managed is not None
        else Task.assignee_id.in_(
            select(ReportingRelationship.employee_id).where(
                ReportingRelationship.reports_to_id == me,
                ReportingRelationship.effective_to.is_(None),
            )
        )
    )
    task_qa = Task.id.in_(select(TaskQAMember.task_id).where(TaskQAMember.employee_id == me))
    task_head = Task.id.in_(select(TaskHead.task_id).where(TaskHead.employee_id == me))
    from app.modules.collab.models import TaskBlocker
    blocker_owner = Task.id.in_(select(TaskBlocker.task_id).where(TaskBlocker.owner_user_id == p.user.id))
    return and_(
        company_filter,
        or_(
            and_(Task.assignee_id.in_(ids), or_(Task.due_at.is_not(None), Task.assigned_by_id == me)),
            Task.assigned_by_id == me,
            Task.head_employee_id == me,
            Task.sub_head_employee_id == me,
            task_head,
            Task.qa_employee_id == me,
            task_qa,
            blocker_owner,
            heads_project,
            tests_dept,
            direct_reports,
        ),
    )


def get_visible_task(db: Session, p: Principal, task_id: int) -> Task:
    t = db.get(Task, task_id)
    if t is None or not p.can_access_company(getattr(t, "company_id", 1)):
        raise NotFound("Task")
    ids = p.scope_employee_ids("task.view")
    if ids is None:
        return t
    me = p.employee.id if p.employee else -1
    if t.due_at is None and t.assigned_by_id != me and me not in loop.deadline_head_ids_for_task(db, t):
        if not (set(p.roles) & {"owner", "ceo", "manager"}):
            raise NotFound("Task")
    if (
        (t.assignee_id in ids and (t.due_at is not None or t.assigned_by_id == me or me in loop.deadline_head_ids_for_task(db, t)))
        or t.assigned_by_id == me
        or t.head_employee_id == me
        or getattr(t, "sub_head_employee_id", None) == me
        or t.qa_employee_id == me
    ):
        return t
    if db.scalar(select(TaskHead.task_id).where(TaskHead.task_id == t.id, TaskHead.employee_id == me)):
        return t
    if me in loop.deadline_head_ids_for_task(db, t):
        return t
    if db.scalar(select(TaskQAMember.task_id).where(TaskQAMember.task_id == t.id, TaskQAMember.employee_id == me)):
        return t
    if t.project_id is not None:
        heads_it = db.scalar(
            select(Project.id).where(
                Project.id == t.project_id,
                or_(
                    Project.head_employee_id == me,
                    Project.sub_head_employee_id == me,
                    Project.qa_employee_id == me,
                    Project.id.in_(select(ProjectQAMember.project_id).where(ProjectQAMember.employee_id == me)),
                ),
            )
        ) is not None
        if heads_it:
            return t
    from app.modules.org.models import DepartmentHead

    dept_match = db.scalar(
        select(Employee.id).join(Department, Department.id == Employee.department_id).where(
            Employee.id == t.assignee_id,
            or_(
                Department.qa_employee_id == me,
                Department.head_employee_id == me,
                Department.sub_head_employee_id == me,
                Department.id.in_(select(DepartmentHead.department_id).where(DepartmentHead.employee_id == me)),
            ),
        )
    ) is not None
    if dept_match:
        return t
    from app.modules.collab.models import TaskBlocker
    if db.scalar(select(TaskBlocker.id).where(TaskBlocker.task_id == t.id, TaskBlocker.owner_user_id == p.user.id)) is not None:
        return t
    raise NotFound("Task")


def can_manage(p: Principal, t: Task, perm: str) -> bool:
    """Holds `perm` and the task belongs to someone in that permission's scope, or I created it, or I am responsible head/subhead/manager in loop."""
    if not p.has(perm):
        return False
    me = p.employee.id if p.employee else -1
    if t.assigned_by_id == me or p.can_see(perm, t.assignee_id):
        return True
    if me > 0:
        if t.head_employee_id == me or getattr(t, "sub_head_employee_id", None) == me:
            return True
        if p.db.scalar(select(TaskHead.task_id).where(TaskHead.task_id == t.id, TaskHead.employee_id == me)):
            return True
        if perm in ("delay.review", "task.deadline.edit") and loop.is_in_approval_loop(p.db, p, t):
            return True
    return False


def is_peer_head(db: Session, p: Principal, assignee: Employee) -> bool:
    """Heads, Sub-Heads, and CEO may assign or transfer tasks to each other within shared companies."""
    if not p.has("task.assign") or not (set(p.roles) & PEER_LEADER_ROLES):
        return False
    from app.modules.notifications.resolver import role_codes

    if p.employee and assignee:
        from app.modules.org import models as org_models
        p_cids = org_models.employee_company_ids(db, p.employee)
        a_cids = org_models.employee_company_ids(db, assignee)
        if p_cids is not None and a_cids is not None and not (p_cids & a_cids):
            return False
    target_roles = role_codes(db, assignee.user_id)
    if "owner" in target_roles or "admin" in target_roles:
        return False
    return bool(target_roles & PEER_LEADER_ROLES)


def assert_assignable(db: Session, p: Principal, assignee: Employee | None) -> Employee:
    """Who may receive a task from this person: in their assign-scope or peer leadership (Heads/SubHeads/CEO), not Founder/Admin, not themselves."""
    if assignee is None:
        raise NotFound("Employee")  # outside scope == not found
    from app.modules.org import models as org_models
    emp_cids = org_models.employee_company_ids(db, assignee)
    if emp_cids is not None and p.company_ids() is not None:
        if not (emp_cids & set(p.company_ids())):
            raise NotFound("Employee")
    peer_allowed = is_peer_head(db, p, assignee)
    if not (p.can_see("task.assign", assignee.id) or peer_allowed):
        raise NotFound("Employee")  # outside scope == not found
    if p.employee is not None and assignee.id == p.employee.id:
        raise AppError("SELF_ASSIGN_NOT_ALLOWED", "You cannot assign a task to yourself", 422)
    assignee_roles = set(db.scalars(select(Role.code).join(UserRole, UserRole.role_id == Role.id).where(UserRole.user_id == assignee.user_id)))
    if "owner" in assignee_roles:
        raise Forbidden("No one can assign tasks to the Founder")
    user = db.get(User, assignee.user_id)
    if not user.is_active or assignee.status not in SELF_STATES or not assignee.can_receive_tasks:
        raise AppError("ASSIGNEE_UNAVAILABLE", "This person cannot receive tasks right now", 422)
    if "admin" in assignee_roles:
        raise Forbidden("The Administrator is not an employee and cannot be assigned tasks")
    if not peer_allowed and user_max_rank(db, assignee.user_id) > p.rank:
        raise Forbidden("Tasks cannot be assigned upward to someone who outranks you")
    return assignee


# ------------------------------------------------------------------ deadlines


def resolve_due(db: Session, due_date: date) -> datetime:
    """A deadline is a DATE: it falls at the end of that working day (EOD, 18:30 by default). There is no deadline time."""
    return cal.resolve_eod_utc(db, due_date)


# ------------------------------------------------------------------ serialization


def _person(e: Employee | None) -> dict | None:
    if e is None:
        return None
    return {"id": e.id, "full_name": e.full_name, "job_title": e.job_title, "department_id": e.department_id,
            "employee_code": e.employee_code}  # fmt: skip


def is_overdue(t: Task, now: datetime | None = None) -> bool:
    return bool(t.due_at is not None and t.status not in TERMINAL and t.due_at < late_cutoff(now or clock.utcnow()))


def task_dict(db: Session, t: Task, assignee: Employee | None = None, assigner: Employee | None = None, detail: bool = False) -> dict:
    now = clock.utcnow()
    assignee = assignee or db.get(Employee, t.assignee_id)
    assigner = assigner or db.get(Employee, t.assigned_by_id)
    from app.modules.org.models import Company
    comp = db.get(Company, getattr(t, "company_id", 1)) if getattr(t, "company_id", None) else None
    company_obj = {"id": comp.id, "name": comp.name, "code": comp.code} if comp else None
    out = {
        "id": t.id, "task_no": t.task_no, "title": t.title, "status": t.status, "priority": t.priority,
        "company_id": getattr(t, "company_id", 1),
        "company": company_obj,
        "assignee": _person(assignee), "assigned_by": _person(assigner), "department_id": t.department_id,
        "head": _person(db.get(Employee, loop.head_id(db, t))) if loop.head_id(db, t) else None,
        "sub_head": _person(db.get(Employee, loop.sub_head_id(db, t))) if loop.sub_head_id(db, t) else None,
        "heads": [_person(db.get(Employee, eid)) for eid in loop.effective_heads(db, t)],
        "qa": _person(db.get(Employee, loop.qa_id(db, t))) if loop.qa_id(db, t) else None,
        "qa_members": [_person(db.get(Employee, eid)) for eid in loop.qa_ids(db, t)],
        "project_id": t.project_id, "category_id": t.category_id, "type_id": t.type_id,
        "assigned_at": z(t.assigned_at), "start_date": t.start_date.isoformat() if t.start_date else None,
        "original_due_at": z(t.original_due_at), "due_at": z(t.due_at),
        "deadline_pending": bool(getattr(t, "deadline_pending", False) or t.due_at is None),
        "extension_count": t.extension_count,
        "estimated_hours": round(t.estimated_seconds / 3600, 2), "progress_pct": t.progress_pct,
        "is_overdue": is_overdue(t, now), "requires_review": t.requires_review, "version": t.version, "review_stage": t.review_stage,
        "acknowledged_at": z(t.acknowledged_at), "completed_at": z(t.completed_at),
    }  # fmt: skip
    if detail:
        from app.modules.tasks import voice_notes

        assignments = db.scalars(select(TaskAssignment).where(TaskAssignment.task_id == t.id).order_by(TaskAssignment.assigned_at.asc())).all()
        history = []
        for a in assignments:
            assignee_emp = db.get(Employee, a.assignee_id)
            assigner_emp = db.get(Employee, a.assigned_by_id)
            history.append({
                "id": a.id,
                "assignee": _person(assignee_emp),
                "assigned_by": _person(assigner_emp),
                "assigned_at": z(a.assigned_at),
                "unassigned_at": z(a.unassigned_at),
                "reason": a.reason,
            })
        out |= {"description": t.description, "instructions": t.instructions, "special_note": t.instructions, "deadline_version": t.deadline_version,
                "cancelled_at": z(t.cancelled_at), "cancel_reason": t.cancel_reason,
                "assignment_history": history,
                "project": db.scalar(select(Project.name).where(Project.id == t.project_id)) if t.project_id else None,
                "category": db.scalar(select(TaskCategory.name).where(TaskCategory.id == t.category_id)) if t.category_id else None,
                "type": db.scalar(select(TaskType.name).where(TaskType.id == t.type_id)) if t.type_id else None,
                "voice_notes": voice_notes.list_for_task(db, t.id)}  # fmt: skip
    return out


def self_blocked(p: Principal, t: Task) -> bool:
    """Nobody verifies, reviews or reverts their own work (the Owner is the one exception)."""
    return bool(p.employee and p.employee.id == t.assignee_id and p.rank < 100)


def allowed_actions(p: Principal, t: Task) -> list[str]:
    acts: list[str] = []
    me = p.employee.id if p.employee else -1
    mine = t.assignee_id == me
    if t.due_at is None or getattr(t, "deadline_pending", False):
        from app.modules.tasks import deadlines

        if t.status in OPEN_STATUSES:
            if deadlines.can_set_initial_deadline(p.db, p, t):
                acts.append("set_deadline")
            if can_edit_task(p, t):
                acts.append("edit")
            is_owner = "owner" in p.roles or getattr(p, "is_owner", False)
            if not is_owner and can_manage(p, t, "task.reassign"):
                acts.append("reassign")
            if can_manage(p, t, "task.priority.change"):
                acts.append("change_priority")
            if is_leadership(p) and can_manage(p, t, "task.cancel"):
                acts.append("cancel")
        if can_delete_task(p, t):
            acts.append("delete")
        return acts
    if mine:  # the employee's own work
        if get_settings().time_tracking:
            running = tq.open_session(p.db, me)
            running_here = running is not None and running.task_id == t.id
            if t.status in ("assigned", "acknowledged", "reopened", "in_progress") and not running_here:
                acts.append("start")
            if running_here:
                acts += ["pause", "stop"]
        elif t.status in ("assigned", "acknowledged", "reopened"):  # deadlines only: "start" just begins the work
            acts.append("start")
        if t.status in ("acknowledged", "in_progress", "on_hold", "blocked", "reopened"):
            acts.append("progress")
        if t.status == "in_progress":
            acts.append("hold")
            if not t.requires_review:
                acts.append("complete")
            acts.append("submit_for_review")
    if mine and t.status in ("assigned", "acknowledged", "in_progress", "on_hold", "reopened", "blocked") and p.has("blocker.raise"):
        acts.append("raise_blocker")
    manages_hold = can_manage(p, t, "task.assign")
    if not mine and manages_hold and t.status in ("in_progress", "on_hold"):
        acts.append("hold" if t.status == "in_progress" else "unhold")
    if mine and t.status == "on_hold":
        acts.append("unhold")
    from app.modules.tasks import projects as proj  # imported here: projects builds on this module

    if t.review_stage:  # project work: it is the project head's turn, then the CEO's or Owner's
        if proj.my_turn_to_review(p.db, p, t):
            acts.append("review")
    elif can_manage(p, t, "task.verify") and not self_blocked(p, t) and t.status == "under_review":
        acts.append("review")
    if can_manage(p, t, "task.verify") and not self_blocked(p, t):  # management's side of finished work
        if t.status == "completed":
            acts.append("revert")
            if t.verified_at is None:
                acts.append("verify")
    if t.status in OPEN_STATUSES:
        if can_edit_task(p, t):
            acts.append("edit")
        is_owner = "owner" in p.roles or getattr(p, "is_owner", False)
        if not is_owner and can_manage(p, t, "task.reassign"):
            acts.append("reassign")
        if can_manage(p, t, "task.priority.change"):
            acts.append("change_priority")
        if is_leadership(p) and can_manage(p, t, "task.cancel"):
            acts.append("cancel")
        if "ceo" in p.roles and p.can_access_company(t.company_id):
            acts.append("submit_to_owner")
    # --- deadlines and delay accountability (Phase 5)
    from app.modules.tasks import delays  # imported here: delays itself builds on this module

    st = delays.state_for(p.db, t)
    if mine and t.status in delays.REQUIRED_STATUSES:
        if st["overdue"] or st["explanations"]:
            acts.append("explain_delay")
        pending = p.db.scalar(select(ExtensionRequest.id).where(ExtensionRequest.task_id == t.id, ExtensionRequest.status == "pending"))
        if pending is None:
            acts.append("request_extension")
    if t.status in OPEN_STATUSES and can_manage(p, t, "task.deadline.edit"):
        acts.append("change_deadline")
    pending_for_me = st["escalated"] if delays.is_leadership(p) else st["awaiting_review"]  # CEO/Owner: only what was escalated up
    if pending_for_me and not st["required"] and can_manage(p, t, "delay.review") and not (mine and p.rank < 100):
        acts.append("review_delay")
    if can_delete_task(p, t):
        acts.append("delete")
    return acts


# ------------------------------------------------------------------ use cases


def _log(db, p, action, t, before=None, after=None, request=None):
    audit.log(db, p.user.id, action, "task", t.id, before=before, after=after, request=request, task_id=t.id)


def create_task(db: Session, p: Principal, d: dict, request: Request) -> tuple[Task, list[str]]:
    from app.modules.tasks import voice_notes

    assignee = assert_assignable(db, p, db.get(Employee, d["assignee_id"]))
    desc_text = (d.get("description") or "").strip()
    vn_ids = d.get("voice_note_ids") or []
    cloned_notes = d.get("_cloned_voice_notes") or []
    draft_notes = [] if cloned_notes else voice_notes.validate_draft_ids(db, p, vn_ids)
    if len(desc_text) < 3 and not draft_notes and not cloned_notes:
        raise AppError("DESCRIPTION_REQUIRED", "Provide a task description (at least 3 characters) or attach a voice note", 422)
    now = clock.utcnow()
    project_id = d.get("project_id")
    due_date = d.get("due_date")
    if due_date is None and project_id:
        pr = db.get(Project, project_id)
        if pr and pr.ends_on:
            due_date = pr.ends_on
    due = resolve_due(db, due_date) if due_date is not None else None
    if due is not None and due <= now:
        raise AppError("PAST_DEADLINE", "The deadline must be in the future", 422)
    start_date = d.get("start_date") or cal.utc_to_local(db, now).date()
    if due_date is not None and start_date > due_date:
        raise AppError("INVALID_START_DATE", "Start date cannot be after the deadline", 422)

    for model, key, label in ((Project, "project_id", "Project"), (TaskCategory, "category_id", "Category"), (TaskType, "type_id", "Type")):
        if d.get(key) is not None and db.get(model, d[key]) is None:
            raise AppError("INVALID_REFERENCE", f"{label} not found", 422)
    from app.modules.tasks import projects as proj  # imported here: projects builds on this module

    project = proj.assert_can_take_task(db, d["project_id"], assignee.id) if d.get("project_id") else None

    if project:
        company_id = getattr(project, "company_id", 1)
    else:
        company_id = d.get("company_id") or (p.employee.company_id if p.employee and getattr(p.employee, "company_id", None) else getattr(assignee, "company_id", 1))

    if not p.can_access_company(company_id):
        raise Forbidden("You cannot create tasks for this company")

    from app.modules.org import models as org_models
    assignee_cids = org_models.employee_company_ids(db, assignee)
    if assignee_cids is not None and company_id not in assignee_cids:
        raise Forbidden(f"Assignee '{assignee.full_name}' does not belong to the selected company")
    head_ids = d.get("head_employee_ids")
    head_id = d.get("head_employee_id")
    sub_head_id = d.get("sub_head_employee_id")
    qa_id = d.get("qa_employee_id")
    qa_ids = d.get("qa_employee_ids")
    if qa_ids is None and qa_id:
        qa_ids = [qa_id]
    elif qa_ids and not qa_id:
        qa_id = qa_ids[0]

    if not project:
        if not head_ids and not head_id and not sub_head_id:
            from app.modules.org import service as org_service

            mediators = org_service.mediator_ids_between(db, p.employee, assignee)
            if mediators:
                mediator_set = set(mediators)
                caller_emp_id = p.employee.id if p.employee else None
                dept = db.get(Department, assignee.department_id)
                if dept:
                    dl = org_models.department_leaders(db, dept.id)
                    fallback_heads = [
                        h for h in (dl["heads"] + dl["sub_heads"])
                        if h != assignee.id and h != caller_emp_id and (caller_emp_id is None or is_leadership(p) or h in mediator_set)
                    ]
                    if fallback_heads:
                        head_ids = fallback_heads
        if not qa_ids:
            dept = db.get(Department, assignee.department_id)
            if dept and dept.qa_employee_id and dept.qa_employee_id != assignee.id:
                qa_ids = [dept.qa_employee_id]
                qa_id = dept.qa_employee_id

    if head_ids and not head_id:
        head_id = head_ids[0]
        if len(head_ids) > 1 and not sub_head_id:
            sub_head_id = head_ids[1]
    elif not head_ids and (head_id or sub_head_id):
        head_ids = [h for h in (head_id, sub_head_id) if h]

    def _assert_task_emp_company(emp_id: int | None, role_name: str):
        if not emp_id:
            return
        emp = proj.check_person(db, emp_id, role_name)
        cids = org_models.employee_company_ids(db, emp)
        if cids is not None and company_id not in cids:
            raise Forbidden(f"{role_name.capitalize()} '{emp.full_name}' does not belong to the task's company")

    for hid in (head_ids or []):
        _assert_task_emp_company(hid, "head")
    for qid in (qa_ids or []):
        _assert_task_emp_company(qid, "QA")

    creator_emp_id = p.employee.id if p.employee else assignee.id
    ttype = db.get(TaskType, d["type_id"]) if d.get("type_id") else None
    instructions = d.get("special_note") or d.get("instructions")
    t = Task(
        task_no=f"TMP-{now.timestamp()}-{assignee.id}", title=d["title"], description=desc_text,
        instructions=instructions, project_id=d.get("project_id"), department_id=assignee.department_id,
        company_id=company_id, category_id=d.get("category_id"), type_id=d.get("type_id"), assignee_id=assignee.id,
        head_employee_id=head_id, sub_head_employee_id=sub_head_id, qa_employee_id=qa_id, assigned_by_id=creator_emp_id, priority=d["priority"], priority_rank=PRIORITY_RANK[d["priority"]],
        assigned_at=now, start_date=start_date, original_due_at=due, due_at=due,
        deadline_pending=(due is None), deadline_version=(1 if due is not None else 0),
        estimated_seconds=int(round((d.get("estimated_hours") or DEFAULT_ESTIMATE_HOURS) * 3600)), requires_review=bool(ttype and ttype.requires_review),
    )  # fmt: skip
    db.add(t)
    db.flush()
    t.task_no = f"TSK-{t.id:06d}"
    if draft_notes:
        voice_notes.link_to_task(db, p, t, draft_notes, request)
    elif cloned_notes:
        voice_notes.clone_for_task(db, p, t, cloned_notes, request)

    if head_ids:
        for hid in dict.fromkeys(head_ids):
            db.add(TaskHead(task_id=t.id, employee_id=hid))

    if qa_ids:
        for qid in set(qa_ids):
            proj.check_person(db, qid, "QA")
            db.add(TaskQAMember(task_id=t.id, employee_id=qid))

    db.add(TaskAssignment(task_id=t.id, assignee_id=assignee.id, assigned_by_id=creator_emp_id, assigned_at=now))
    db.add(TaskStatusHistory(task_id=t.id, from_status=None, to_status="assigned", changed_by_user_id=p.user.id, created_at=now))
    db.flush()

    if due is None:
        deadline_heads = loop.deadline_head_ids_for_task(
            db, t, assigner_emp_id=(p.employee.id if p.employee else None)
        )
        if not deadline_heads:
            code_err = "DEADLINE_REQUIRED" if p.rank < 70 else "DEADLINE_HEAD_REQUIRED"
            raise AppError(
                code_err,
                "This employee does not have any head between you and them — you need to add a deadline.",
                422,
            )
        head_user_ids = [
            uid for uid in (db.scalar(select(Employee.user_id).where(Employee.id == hid)) for hid in deadline_heads) if uid
        ]
        _log(
            db,
            p,
            "TASK_DEADLINE_NEEDED",
            t,
            after={
                "task_no": t.task_no,
                "title": t.title,
                "assignee_id": assignee.id,
                "assignee_name": assignee.full_name,
                "priority": t.priority,
                "target_user_ids": head_user_ids,
                "company_id": company_id,
            },
            request=request,
        )
        return t, []

    db.add(TaskDeadlineHistory(task_id=t.id, deadline_version=1, previous_due_at=None, new_due_at=due,
                               changed_by_user_id=p.user.id, change_type="initial", created_at=now))  # fmt: skip
    _log(db, p, "TASK_CREATED", t, after={"task_no": t.task_no, "title": t.title, "assignee_id": assignee.id,
                                          "priority": t.priority, "due_at": z(due), "head_employee_id": t.head_employee_id,
                                          "sub_head_employee_id": t.sub_head_employee_id,
                                          "qa_employee_id": t.qa_employee_id}, request=request)  # fmt: skip
    proj.on_task_created(db, p, t, project, request)  # reopens a completed project, tells the head and QA
    warnings = [w for w in (cal.deadline_warning(db, due),) if w]
    db.flush()
    return t, warnings


def create_tasks_for_assignees(db: Session, p: Principal, d: dict, assignee_ids: list[int], request: Request) -> tuple[list[Task], list[str]]:
    from app.modules.tasks.models import VoiceNote

    unique_ids = list(dict.fromkeys(assignee_ids))
    if not unique_ids:
        raise AppError("ASSIGNEE_REQUIRED", "Select at least one person to assign this task to", 422)
    first_data = {**d, "assignee_id": unique_ids[0]}
    first_task, all_warnings = create_task(db, p, first_data, request)
    created = [first_task]
    if len(unique_ids) > 1:
        source_notes = (
            list(db.scalars(select(VoiceNote).where(VoiceNote.task_id == first_task.id).order_by(VoiceNote.id)))
            if d.get("voice_note_ids")
            else []
        )
        for aid in unique_ids[1:]:
            next_data = {**d, "assignee_id": aid, "_cloned_voice_notes": source_notes}
            t_i, w_i = create_task(db, p, next_data, request)
            created.append(t_i)
            for w in w_i:
                if w not in all_warnings:
                    all_warnings.append(w)
    return created, all_warnings


EDITABLE = ("title", "description", "instructions", "start_date", "project_id", "category_id", "type_id", "estimated_hours",
            "head_employee_id", "sub_head_employee_id", "head_employee_ids", "qa_employee_id", "qa_employee_ids", "company_id")


def update_task(db: Session, p: Principal, t: Task, d: dict, request: Request) -> None:
    from app.modules.tasks import voice_notes

    if not can_edit_task(p, t):
        raise Forbidden("Only CEO, Founder, or the task creator can edit this task")
    if t.status not in OPEN_STATUSES:
        raise AppError("TASK_CLOSED", "Completed or cancelled tasks cannot be edited", 409)
    vn_ids = d.get("voice_note_ids")
    linked_notes = voice_notes.validate_draft_ids(db, p, vn_ids, allow_task_id=t.id) if vn_ids is not None else []
    if "description" in d:
        desc_text = (d["description"] or "").strip()
        d["description"] = desc_text
        has_voice = bool(linked_notes) or bool(voice_notes.list_for_task(db, t.id))
        if len(desc_text) < 3 and not has_voice:
            raise AppError("DESCRIPTION_REQUIRED", "Provide a task description (at least 3 characters) or keep a voice note attached", 422)
    if "special_note" in d and d["special_note"] is not None:
        d["instructions"] = d["special_note"]
    target_comp = t.company_id
    if "company_id" in d and d["company_id"] != t.company_id:
        if not p.can_access_company(d["company_id"]):
            raise Forbidden("Access denied for this company")
        target_comp = d["company_id"]

    from app.modules.org import models as org_models

    def _assert_task_emp_company(emp_id: int | None, role_name: str):
        if not emp_id:
            return
        from app.modules.tasks import projects as proj
        emp = proj.check_person(db, emp_id, role_name)
        cids = org_models.employee_company_ids(db, emp)
        if cids is not None and target_comp not in cids:
            raise Forbidden(f"{role_name.capitalize()} '{emp.full_name}' does not belong to the task's company")

    if "head_employee_ids" in d and d["head_employee_ids"] is not None:
        for hid in d["head_employee_ids"]:
            _assert_task_emp_company(hid, "head")
    elif "head_employee_id" in d and d["head_employee_id"]:
        _assert_task_emp_company(d["head_employee_id"], "head")
    if "sub_head_employee_id" in d and d["sub_head_employee_id"]:
        _assert_task_emp_company(d["sub_head_employee_id"], "sub-head")
    if "qa_employee_ids" in d and d["qa_employee_ids"] is not None:
        for qid in d["qa_employee_ids"]:
            _assert_task_emp_company(qid, "QA")
    elif "qa_employee_id" in d and d["qa_employee_id"]:
        _assert_task_emp_company(d["qa_employee_id"], "QA")

    before, after = {}, {}
    if "company_id" in d and d["company_id"] != t.company_id:
        before["company_id"], after["company_id"] = t.company_id, d["company_id"]
        t.company_id = d["company_id"]
    if "head_employee_ids" in d and d["head_employee_ids"] is not None:
        from app.modules.tasks import projects as proj
        wanted = list(dict.fromkeys(d["head_employee_ids"]))
        for hid in wanted:
            proj.check_person(db, hid, "head")
        current = set(db.scalars(select(TaskHead.employee_id).where(TaskHead.task_id == t.id)))
        wanted_set = set(wanted)
        for hid in current - wanted_set:
            db.query(TaskHead).filter(TaskHead.task_id == t.id, TaskHead.employee_id == hid).delete()
        for hid in wanted_set - current:
            db.add(TaskHead(task_id=t.id, employee_id=hid))
        primary_head = wanted[0] if len(wanted) > 0 else None
        primary_sub = wanted[1] if len(wanted) > 1 else None
        t.head_employee_id = primary_head
        t.sub_head_employee_id = primary_sub
        before["heads"], after["heads"] = sorted(current), sorted(wanted_set)
    elif "sub_head_employee_id" in d and d["sub_head_employee_id"] != getattr(t, "sub_head_employee_id", None):
        if d["sub_head_employee_id"] is not None:
            from app.modules.tasks import projects as proj
            proj.check_person(db, d["sub_head_employee_id"], "sub-head")
        before["sub_head_employee_id"], after["sub_head_employee_id"] = getattr(t, "sub_head_employee_id", None), d["sub_head_employee_id"]
        t.sub_head_employee_id = d["sub_head_employee_id"]
    if "qa_employee_ids" in d and d["qa_employee_ids"] is not None:
        from app.modules.tasks import projects as proj
        wanted = set(d["qa_employee_ids"])
        for qid in wanted:
            proj.check_person(db, qid, "QA")
        current = set(db.scalars(select(TaskQAMember.employee_id).where(TaskQAMember.task_id == t.id)))
        for qid in current - wanted:
            db.query(TaskQAMember).filter(TaskQAMember.task_id == t.id, TaskQAMember.employee_id == qid).delete()
        for qid in wanted - current:
            db.add(TaskQAMember(task_id=t.id, employee_id=qid))
        primary_qa = sorted(wanted)[0] if wanted else None
        if t.qa_employee_id != primary_qa:
            t.qa_employee_id = primary_qa
        before["qa_members"], after["qa_members"] = sorted(current), sorted(wanted)

    for k, v in d.items():
        if k not in EDITABLE or k in ("company_id", "sub_head_employee_id", "head_employee_ids", "qa_employee_ids"):
            continue
        if k in ("head_employee_id", "qa_employee_id") and v is not None:
            from app.modules.tasks import projects as proj

            proj.check_person(db, v, "head" if k == "head_employee_id" else "QA")
        if k == "estimated_hours":
            old, new = round(t.estimated_seconds / 3600, 2), v
            if old != new:
                t.estimated_seconds = int(round(v * 3600))
                before[k], after[k] = old, new
            continue
        old = getattr(t, k)
        if old != v:
            setattr(t, k, v)
            before[k], after[k] = (str(old) if isinstance(old, date) else old), (str(v) if isinstance(v, date) else v)
    if linked_notes:
        voice_notes.link_to_task(db, p, t, linked_notes, request)
    if after:
        t.version += 1
        _log(db, p, "TASK_UPDATED", t, before=before, after=after, request=request)
        from app.modules.tasks import projects as proj

        db.flush()
        proj.tell_head_and_qa(db, p, t, db.get(Project, t.project_id) if t.project_id else None, request,
                              only=tuple(w for k, w in (("head_employee_id", "head"), ("qa_employee_id", "qa")) if k in after))  # fmt: skip
        proj.resettle_task(db, p, t, request)


def reassign_task(db: Session, p: Principal, t: Task, new_assignee_id: int, reason: str | None, request: Request) -> None:
    if "owner" in p.roles or getattr(p, "is_owner", False):
        raise Forbidden("Owners do not transfer tasks")
    if not can_manage(p, t, "task.reassign"):
        raise Forbidden()
    if t.status not in OPEN_STATUSES:
        raise AppError("TASK_CLOSED", "Completed or cancelled tasks cannot be reassigned", 409)
    new = assert_assignable(db, p, db.get(Employee, new_assignee_id))
    if new.id == t.assignee_id:
        raise AppError("ALREADY_ASSIGNED", "The task already belongs to this person", 409)
    from app.modules.org import models as org_models
    new_cids = org_models.employee_company_ids(db, new)
    if new_cids is not None and getattr(t, "company_id", 1) not in new_cids:
        raise Forbidden(f"Assignee '{new.full_name}' does not belong to this task's company")
    now = clock.utcnow()
    old_id = t.assignee_id
    tq.close_running_for_task(db, t, "reassigned", now)  # the previous owner's timer stops at the hand-over
    for a in db.scalars(select(TaskAssignment).where(TaskAssignment.task_id == t.id, TaskAssignment.unassigned_at.is_(None))):
        a.unassigned_at = now
    assigned_by_id = p.employee.id if p.employee else t.assigned_by_id
    db.add(TaskAssignment(task_id=t.id, assignee_id=new.id, assigned_by_id=assigned_by_id, assigned_at=now, reason=reason))
    t.assignee_id, t.department_id, t.acknowledged_at = new.id, new.department_id, None
    if t.status == "blocked":  # the new owner inherits the blocked task; it returns to "assigned" once the blocker clears
        t.status_before_block = "assigned"
        t.version += 1
    elif t.status != "assigned":
        t.review_stage = None
        sm.force_status(db, t, "assigned", p.user.id, reason or "Reassigned")
    else:
        t.version += 1
    _log(db, p, "TASK_REASSIGNED", t, before={"assignee_id": old_id}, after={"assignee_id": new.id, "reason": reason}, request=request)


def change_priority(db: Session, p: Principal, t: Task, priority: str, reason: str | None, request: Request) -> None:
    if not can_manage(p, t, "task.priority.change"):
        raise Forbidden()
    if t.status not in OPEN_STATUSES:
        raise AppError("TASK_CLOSED", "Completed or cancelled tasks cannot be changed", 409)
    if priority not in PRIORITIES:
        raise AppError("INVALID_PRIORITY", "Unknown priority", 422)
    if priority == t.priority:
        return
    before = t.priority
    t.priority, t.priority_rank = priority, PRIORITY_RANK[priority]
    t.version += 1
    _log(db, p, "TASK_PRIORITY_CHANGED", t, before={"priority": before}, after={"priority": priority, "reason": reason}, request=request)


def cancel_task(db: Session, p: Principal, t: Task, reason: str, request: Request) -> None:
    if not is_leadership(p) or not can_manage(p, t, "task.cancel"):
        raise Forbidden("Only Owner and CEO have authority to cancel tasks")
    tq.close_running_for_task(db, t, "cancelled", clock.utcnow())  # a cancelled task stops the assignee's clock
    from app.modules.collab import blockers as blk  # imported here: collab builds on this module

    blk.close_all_for_task(db, t, p.user.id, "Task cancelled")  # ...and has no problems left to solve
    sm.transition(db, t, "cancelled", p.user.id, "manager", reason)
    t.review_stage = None
    t.cancelled_at, t.cancel_reason = clock.utcnow(), reason
    _log(db, p, "TASK_CANCELLED", t, after={"reason": reason}, request=request)
    if t.project_id:  # the project may now be fully done
        from app.modules.tasks import projects as proj

        db.flush()
        proj.check_ready(db, proj.get_project(db, t.project_id))


def acknowledge_task(db: Session, p: Principal, t: Task, request: Request) -> None:
    if p.employee is None or t.assignee_id != p.employee.id:
        raise Forbidden("Only the assignee can acknowledge this task")
    sm.transition(db, t, "acknowledged", p.user.id, "assignee")
    t.acknowledged_at = clock.utcnow()
    _log(db, p, "TASK_ACKNOWLEDGED", t, request=request)


def delete_task(db: Session, p: Principal, t: Task, request: Request) -> None:
    """Permanently delete a task and its child records (CEO and Founder only)."""
    if not can_delete_task(p, t):
        raise Forbidden("Only CEO and Founder have authority to delete tasks")

    from app.modules.collab.models import CommentMention, TaskBlocker, TaskBlockerEvent, TaskComment
    from app.modules.notifications.models import ReminderLog
    from app.modules.tasks import attachments as att
    from app.modules.tasks import deadlines
    from app.modules.tasks.models import (
        DelayReason,
        DelayReview,
        ProjectPoint,
        TaskAttachment,
        TaskCompletionAssurance,
        TaskOwnership,
        TaskRevert,
        TaskUpdate,
        TaskVerification,
        VoiceNote,
    )
    from app.modules.timetracking.models import TimeCorrection, TimeLog, TimerCheckin

    task_id = t.id
    assignee_id = t.assignee_id
    project_id = t.project_id
    snapshot = {"task_no": t.task_no, "title": t.title, "assignee_id": assignee_id, "project_id": project_id}

    # Unlink project points referencing this task so they become assignable again.
    db.query(ProjectPoint).filter(ProjectPoint.task_id == task_id).update({"task_id": None}, synchronize_session=False)

    # Clear discussion mentions and threaded comments (self-FK parent_id first).
    cmt_ids = list(db.scalars(select(TaskComment.id).where(TaskComment.task_id == task_id)))
    if cmt_ids:
        db.query(CommentMention).filter(CommentMention.comment_id.in_(cmt_ids)).delete(synchronize_session=False)
        db.query(TaskComment).filter(TaskComment.task_id == task_id).update({"parent_id": None}, synchronize_session=False)
        db.query(TaskComment).filter(TaskComment.task_id == task_id).delete(synchronize_session=False)

    # Clear blockers & blocker events.
    blk_ids = list(db.scalars(select(TaskBlocker.id).where(TaskBlocker.task_id == task_id)))
    if blk_ids:
        db.query(TaskBlockerEvent).filter(TaskBlockerEvent.blocker_id.in_(blk_ids)).delete(synchronize_session=False)
        db.query(TaskBlocker).filter(TaskBlocker.task_id == task_id).delete(synchronize_session=False)

    # Clear deadline reviews, extensions, delay reasons, deadline history (respecting FK order).
    dr_ids = list(db.scalars(select(DelayReason.id).where(DelayReason.task_id == task_id)))
    tdh_ids = list(db.scalars(select(TaskDeadlineHistory.id).where(TaskDeadlineHistory.task_id == task_id)))
    if dr_ids:
        db.query(DelayReview).filter(DelayReview.delay_reason_id.in_(dr_ids)).delete(synchronize_session=False)
    if tdh_ids:
        db.query(DelayReview).filter(DelayReview.deadline_history_id.in_(tdh_ids)).delete(synchronize_session=False)
    db.query(ExtensionRequest).filter(ExtensionRequest.task_id == task_id).delete(synchronize_session=False)
    db.query(TaskDeadlineHistory).filter(TaskDeadlineHistory.task_id == task_id).update({"delay_reason_id": None}, synchronize_session=False)
    db.query(DelayReason).filter(DelayReason.task_id == task_id).delete(synchronize_session=False)
    db.query(TaskDeadlineHistory).filter(TaskDeadlineHistory.task_id == task_id).delete(synchronize_session=False)

    # Clear time tracking rows.
    tl_ids = list(db.scalars(select(TimeLog.id).where(TimeLog.task_id == task_id)))
    if tl_ids:
        db.query(TimerCheckin).filter(TimerCheckin.time_log_id.in_(tl_ids)).delete(synchronize_session=False)
        db.query(TimeCorrection).filter(TimeCorrection.time_log_id.in_(tl_ids)).delete(synchronize_session=False)
    db.query(TimeCorrection).filter(TimeCorrection.task_id == task_id).delete(synchronize_session=False)
    db.query(TimeLog).filter(TimeLog.task_id == task_id).delete(synchronize_session=False)

    # Clear notifications reminder log, attachments, voice notes & disk files.
    db.query(ReminderLog).filter(ReminderLog.task_id == task_id).delete(synchronize_session=False)
    for a in db.scalars(select(TaskAttachment).where(TaskAttachment.task_id == task_id)):
        path = att.path_for(a.stored_key)
        db.delete(a)
        try:
            if path.exists():
                path.unlink()
        except OSError:
            pass
    for vn in db.scalars(select(VoiceNote).where(VoiceNote.task_id == task_id)):
        path = att.path_for(vn.stored_key)
        db.delete(vn)
        try:
            if path.exists():
                path.unlink()
        except OSError:
            pass

    for model in (
        TaskQAMember,
        TaskHead,
        TaskAssignment,
        TaskStatusHistory,
        TaskUpdate,
        TaskCompletionAssurance,
        TaskVerification,
        TaskRevert,
        TaskOwnership,
    ):
        db.query(model).filter(model.task_id == task_id).delete(synchronize_session=False)

    audit.log(db, p.user.id, "TASK_DELETED", "task", task_id, before=snapshot, request=request)
    db.delete(t)
    db.flush()
    deadlines.sync_employee_miss_count(db, assignee_id)
    if project_id:
        from app.modules.tasks import projects as proj

        pr = db.get(Project, project_id)
        if pr:
            proj.check_ready(db, pr)


# ------------------------------------------------------------------ queries


def list_tasks(db: Session, p: Principal, f: dict, page: int, page_size: int) -> dict:
    now = clock.utcnow()
    A, S = aliased(Employee), aliased(Employee)
    stmt = select(Task, A, S).join(A, A.id == Task.assignee_id).join(S, S.id == Task.assigned_by_id).where(visible_clause(p))
    if f.get("mine") and p.employee:
        stmt = stmt.where(Task.assignee_id == p.employee.id)
    for key, col in (("status", Task.status), ("priority", Task.priority), ("assignee_id", Task.assignee_id),
                     ("department_id", Task.department_id), ("project_id", Task.project_id), ("assigned_by_id", Task.assigned_by_id),
                     ("company_id", Task.company_id)):  # fmt: skip
        if f.get(key) not in (None, ""):
            stmt = stmt.where(col == f[key])
    if f.get("awaiting_my_review"):  # project/task work whose review turn is mine
        turns = []
        if p.employee:
            me = p.employee.id
            is_task_qa = Task.id.in_(select(TaskQAMember.task_id).where(TaskQAMember.employee_id == me))
            is_proj_qa = Task.project_id.in_(select(ProjectQAMember.project_id).where(ProjectQAMember.employee_id == me))
            is_dept_qa = Task.assignee_id.in_(select(Employee.id).where(Employee.department_id.in_(select(Department.id).where(Department.qa_employee_id == me))))
            turns.append(and_(Task.review_stage == "qa", Task.assignee_id != me, or_(Task.qa_employee_id == me, is_task_qa, is_proj_qa, is_dept_qa)))

            is_proj_head = Task.project_id.in_(select(Project.id).where(or_(Project.head_employee_id == me, Project.sub_head_employee_id == me)))
            is_dept_head = Task.assignee_id.in_(select(Employee.id).where(Employee.department_id.in_(select(Department.id).where(or_(Department.head_employee_id == me, Department.sub_head_employee_id == me)))))
            turns.append(and_(Task.review_stage == "head", Task.assignee_id != me, or_(Task.head_employee_id == me, Task.sub_head_employee_id == me, is_proj_head, is_dept_head)))

        if set(p.roles) & {"owner", "ceo"}:
            turns.append(Task.review_stage == "leadership")
        stmt = stmt.where(Task.status == "under_review", or_(*turns)) if turns else stmt.where(false())
    if f.get("overdue") is True:
        stmt = stmt.where(Task.due_at.is_not(None), Task.due_at < late_cutoff(now), Task.status.notin_(TERMINAL))
    if f.get("open") is True:
        stmt = stmt.where(Task.status.in_(OPEN_STATUSES))
    if f.get("due_from"):
        stmt = stmt.where(Task.due_at.is_not(None), Task.due_at >= cal.local_to_utc(db, datetime.combine(f["due_from"], time.min)))
    if f.get("due_to"):
        stmt = stmt.where(Task.due_at.is_not(None), Task.due_at < cal.local_to_utc(db, datetime.combine(f["due_to"] + timedelta(days=1), time.min)))
    if f.get("q"):
        like = f"%{f['q'].strip()}%"
        stmt = stmt.where(or_(Task.title.like(like), Task.task_no.like(like)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    closed = case((Task.status.in_(TERMINAL), 1), else_=0)
    pending_dl = case((Task.due_at.is_(None), 0), else_=1)  # awaiting-deadline tasks float to top for Head visibility
    overdue = case((and_(Task.due_at.is_not(None), Task.due_at < late_cutoff(now), Task.status.notin_(TERMINAL)), 1), else_=0)
    # Priority engine: awaiting deadline / open before closed, overdue first, then priority, then earliest deadline.
    rows = db.execute(stmt.order_by(closed, overdue.desc(), pending_dl, Task.priority_rank, Task.due_at, Task.id)
                      .offset((page - 1) * page_size).limit(page_size)).all()  # fmt: skip
    from app.modules.tasks import delays

    states = delays.states_for(db, [t for t, _a, _s in rows], now)
    items = [task_dict(db, t, a, s) | {"explanation_required": states[t.id]["required"], "escalation_level": states[t.id]["escalation_level"]}
             for t, a, s in rows]  # fmt: skip
    return {"items": items, "total": total, "page": page, "page_size": page_size}


def timeline(db: Session, t: Task) -> list[dict]:
    rows = db.execute(
        select(ActivityLog, Employee.full_name)
        .outerjoin(Employee, Employee.user_id == ActivityLog.actor_user_id)
        .where(ActivityLog.task_id == t.id)
        .order_by(ActivityLog.id)
    ).all()
    return [{"id": a.id, "action": a.action, "actor": name, "before": a.before_json, "after": a.after_json,
             "at": z(a.created_at)} for a, name in rows]  # fmt: skip


def status_history(db: Session, t: Task) -> list[dict]:
    return [
        {"from": h.from_status, "to": h.to_status, "reason": h.reason, "at": z(h.created_at)}
        for h in db.scalars(select(TaskStatusHistory).where(TaskStatusHistory.task_id == t.id).order_by(TaskStatusHistory.id))
    ]


# ------------------------------------------------------------------ workload (who has how much)


def workload(db: Session, p: Principal, company_id: int | None = None) -> list[dict]:
    """People you can assign to, with their load (see _workload_rows)."""
    ids = p.scope_employee_ids("task.assign")
    q = select(Employee).where(Employee.status.in_(SELF_STATES), Employee.can_receive_tasks.is_(True))

    # Exclude system Admin (admin is not an employee) and Founder (no one assigns tasks to Founder)
    non_assignable = select(UserRole.user_id).join(Role, Role.id == UserRole.role_id).where(Role.code.in_(["admin", "owner"]))
    q = q.where(Employee.user_id.not_in(non_assignable))

    caller_is_peer_leader = bool(set(p.roles) & PEER_LEADER_ROLES)
    peer_users = select(UserRole.user_id).join(Role, Role.id == UserRole.role_id).where(Role.code.in_(list(PEER_LEADER_ROLES)))

    # Exclude anyone who outranks the assigner (except peer leadership group {ceo, department_head, sub_head})
    outranking = select(UserRole.user_id).join(Role, Role.id == UserRole.role_id).where(Role.rank > p.rank)
    if caller_is_peer_leader:
        q = q.where(Employee.user_id.not_in(outranking) | Employee.user_id.in_(peer_users))
    else:
        q = q.where(Employee.user_id.not_in(outranking))

    # Exclude self (self-assignment is not allowed)
    if p.employee is not None:
        q = q.where(Employee.id != p.employee.id)

    if ids is not None:
        if caller_is_peer_leader:
            peers = select(Employee.id).where(Employee.user_id.in_(peer_users))
            q = q.where(Employee.id.in_(ids) | Employee.id.in_(peers))
        else:
            q = q.where(Employee.id.in_(ids))
    if company_id is not None:
        from app.modules.org.models import EmployeeCompany
        q = q.where(
            or_(
                Employee.company_id == company_id,
                Employee.company_id.is_(None),
                Employee.id.in_(select(EmployeeCompany.employee_id).where(EmployeeCompany.company_id == company_id)),
            )
        )
    elif p.company_ids() is not None:
        allowed_cids = p.company_ids()
        from app.modules.org.models import EmployeeCompany
        q = q.where(
            or_(
                Employee.company_id.in_(allowed_cids),
                Employee.company_id.is_(None),
                Employee.id.in_(select(EmployeeCompany.employee_id).where(EmployeeCompany.company_id.in_(allowed_cids))),
            )
        )
    return _workload_rows(db, p, db.scalars(q).all())


def my_workload(db: Session, p: Principal) -> dict | None:
    """The signed-in employee's own load (for their dashboard)."""
    if p.employee is None:
        return None
    rows = _workload_rows(db, p, [p.employee])
    return rows[0] if rows else None


def _workload_rows(db: Session, p: Principal, people: list[Employee]) -> list[dict]:
    """Per person: open tasks by status/priority, overdue, hours, and load vs. next-7-working-days capacity.
    Load counts what is LEFT to do (estimate minus time already worked), not the full estimate."""
    now = clock.utcnow()
    if not people:
        return []
    pid = [e.id for e in people]
    open_rows = db.execute(
        select(Task.id, Task.assignee_id, Task.status, Task.priority, Task.due_at, Task.estimated_seconds)
        .where(Task.assignee_id.in_(pid), Task.status.in_(OPEN_STATUSES))
    ).all()  # fmt: skip
    worked = tq.active_seconds_map(db, [r.id for r in open_rows], now)

    today = cal.utc_to_local(db, now).date()
    horizon_utc = cal.local_to_utc(db, datetime.combine(today + timedelta(days=7), time.min))
    working_days = [d for d in (today + timedelta(days=i) for i in range(7)) if cal.is_working_day(db, d)]
    from app.modules.org import service as org_service
    from app.modules.workcal.models import EmployeeLeave

    leaves = db.scalars(select(EmployeeLeave).where(EmployeeLeave.employee_id.in_(pid), EmployeeLeave.status == "approved",
                                                    EmployeeLeave.to_date >= today, EmployeeLeave.from_date <= today + timedelta(days=6))).all()  # fmt: skip
    depts = {d.id: d.name for d in db.scalars(select(Department))}
    out = []
    for e in people:
        mine = [r for r in open_rows if r.assignee_id == e.id]
        by_status = {s: 0 for s in OPEN_STATUSES}
        by_priority = {pr: 0 for pr in PRIORITIES}
        overdue = due7 = 0
        hours_all = hours7 = remaining_all = 0.0
        for r in mine:
            by_status[r.status] += 1
            by_priority[r.priority] += 1
            hours_all += r.estimated_seconds / 3600
            h = max(0, r.estimated_seconds - worked.get(r.id, 0)) / 3600  # what is still left to do
            remaining_all += h
            if r.due_at is not None and r.due_at < late_cutoff(now):
                overdue += 1
            if r.due_at is not None and r.due_at < horizon_utc:  # overdue + due within the next 7 days
                due7 += 1
                hours7 += h
        my_leaves = [lv for lv in leaves if lv.employee_id == e.id]
        capacity = sum(float(e.daily_capacity_hours) for d in working_days if not any(lv.from_date <= d <= lv.to_date for lv in my_leaves))
        pct = (hours7 / capacity * 100) if capacity else (999.0 if hours7 else 0.0)
        level = "normal" if pct <= 80 else "high" if pct <= 100 else "overloaded"
        out.append({
            "employee_id": e.id, "full_name": e.full_name, "job_title": e.job_title, "department_id": e.department_id,
            "department": depts.get(e.department_id), "on_leave": e.status == "on_leave",
            "is_me": bool(p.employee and p.employee.id == e.id),
            "has_head": org_service.employee_has_head(db, e, assigner_emp=p.employee),
            "open_tasks": len(mine), "overdue_tasks": overdue, "due_next_7_days": due7,
            "by_status": by_status, "by_priority": by_priority,
            "open_estimated_hours": round(hours_all, 1), "open_remaining_hours": round(remaining_all, 1),
            "next7_estimated_hours": round(hours7, 1),
            "capacity_hours_next_7_days": round(capacity, 1), "load_pct": round(pct, 0), "level": level,
        })  # fmt: skip
    return sorted(out, key=lambda r: (-r["open_tasks"], r["full_name"]))
