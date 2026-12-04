"""Projects (ADR 003): expected result, head, team, points added any time, and the review chain's project-level rules.
Routers stay thin; the rules live here. Authorization = `project.manage` (create/edit) and, for sign-off, the Owner/CEO role."""

import re

from fastapi import Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import AppError, Conflict, Forbidden, NotFound
from app.modules.audit import service as audit
from app.modules.notifications import outbox
from app.modules.org.models import Department, Employee
from app.modules.rbac.policy import Principal
from app.modules.tasks import loop
from app.modules.tasks.models import Project, ProjectHead, ProjectMember, ProjectPoint, ProjectQAMember, Task
from app.modules.workcal import service as cal

LEADERSHIP_ROLES = {"owner", "ceo"}
DEADLINE_OPTIONAL_ROLES = {"owner", "ceo", "manager"}
EDITABLE_STATUS = ("active", "on_hold", "archived")


def is_leadership(p: Principal) -> bool:
    """Owner or CEO (the two who sign off). Role-based on purpose: the Admin outranks them but signs nothing off."""
    return bool(set(p.roles) & LEADERSHIP_ROLES)


def can_edit_project(p: Principal, pr: Project) -> bool:
    """CEO and Founder can edit any project in their company; other creators (COO/Head/SubHead) may edit only projects they created."""
    if not p.can_access_company(getattr(pr, "company_id", 1)) or not p.has("project.manage"):
        return False
    if is_leadership(p):
        return True
    return bool(p.employee is not None and getattr(pr, "owner_employee_id", None) == p.employee.id)


def can_delete_project(p: Principal, pr: Project) -> bool:
    """Only CEO and Founder have authority to delete projects."""
    return is_leadership(p) and p.can_access_company(getattr(pr, "company_id", 1))


def can_omit_deadline(p: Principal) -> bool:
    """Founder (Owner), CEO, and COO (Manager) may create projects without specifying a deadline."""
    return bool(set(p.roles) & DEADLINE_OPTIONAL_ROLES) or p.rank >= 80


def _me(p: Principal) -> int:
    return p.employee.id if p.employee else -1


def _z(dt):
    return dt.isoformat() + "Z" if dt else None


# ---------------------------------------------------------------- reading


def get_project(db: Session, project_id: int) -> Project:
    pr = db.get(Project, project_id)
    if pr is None:
        raise NotFound("Project")
    return pr


def team_ids(db: Session, pr: Project) -> set[int]:
    return set(db.scalars(select(ProjectMember.employee_id).where(ProjectMember.project_id == pr.id)))


def project_qa_ids(db: Session, pr: Project) -> set[int]:
    ids = set(db.scalars(select(ProjectQAMember.employee_id).where(ProjectQAMember.project_id == pr.id)))
    if pr.qa_employee_id:
        ids.add(pr.qa_employee_id)
    return ids


def can_view(db: Session, p: Principal, pr: Project) -> bool:
    if not p.can_access_company(getattr(pr, "company_id", 1)):
        return False
    me = _me(p)
    if pr.ends_on is None or getattr(pr, "deadline_pending", False):
        if can_omit_deadline(p) or (me and me == getattr(pr, "owner_employee_id", None)):
            return True
        return bool(me and me in loop.deadline_head_ids_for_project(db, pr))
    if (
        is_leadership(p)
        or me in (pr.assignee_id, pr.head_employee_id, getattr(pr, "sub_head_employee_id", None), pr.qa_employee_id, getattr(pr, "owner_employee_id", None))
        or me in loop.project_head_ids(db, pr)
        or me in team_ids(db, pr)
        or me in project_qa_ids(db, pr)
    ):
        return True
    if p.has("project.manage"):
        managed = p.managed_department_ids()
        if managed is None:
            return True
        if pr.department_id and pr.department_id in managed:
            return True
        if pr.head_employee_id:
            h_emp = db.get(Employee, pr.head_employee_id)
            if h_emp and h_emp.department_id in managed:
                return True
        emp_ids = set(team_ids(db, pr)) | set(loop.project_head_ids(db, pr)) | set(project_qa_ids(db, pr))
        if emp_ids and db.scalar(select(Employee.id).where(Employee.id.in_(emp_ids), Employee.department_id.in_(managed)).limit(1)) is not None:
            return True
    return db.scalar(select(Task.id).where(Task.project_id == pr.id, or_(Task.assignee_id == me, Task.assigned_by_id == me)).limit(1)) is not None


def can_set_project_deadline(db: Session, p: Principal, pr: Project) -> bool:
    """True when the project is waiting on an initial deadline and caller is a responsible Head or Leadership."""
    if pr.status in ("completed", "archived"):
        return False
    if pr.ends_on is not None and not getattr(pr, "deadline_pending", False):
        return False
    if can_omit_deadline(p):
        return True
    me = _me(p)
    return bool(me and me in loop.deadline_head_ids_for_project(db, pr))


def visible_project(db: Session, p: Principal, project_id: int) -> Project:
    pr = db.get(Project, project_id)
    if pr is None or not can_view(db, p, pr):
        raise NotFound("Project")  # not involved == does not exist
    return pr


def _person(db: Session, emp_id: int | None) -> dict | None:
    e = db.get(Employee, emp_id) if emp_id else None
    return None if e is None else {"id": e.id, "full_name": e.full_name, "job_title": e.job_title, "department_id": e.department_id}


def _point_status(point: ProjectPoint, task: Task | None) -> str:
    if point.is_done:
        return "done"
    if point.task_id is None or task is None:
        return "open"
    return {"completed": "done", "cancelled": "cancelled"}.get(task.status, "assigned")


def counts(db: Session, pr: Project) -> dict:
    points = db.scalars(select(ProjectPoint).where(ProjectPoint.project_id == pr.id)).all()
    tasks = {t.id: t for t in db.scalars(select(Task).where(Task.project_id == pr.id))}
    open_points = sum(1 for x in points if _point_status(x, tasks.get(x.task_id)) == "open")
    done_points = sum(1 for x in points if _point_status(x, tasks.get(x.task_id)) == "done")
    live = [t for t in tasks.values() if t.status != "cancelled"]
    done = [t for t in live if t.status == "completed"]
    return {
        "points": len(points), "open_points": open_points, "done_points": done_points, "tasks": len(live), "done_tasks": len(done),
        "awaiting_review": sum(1 for t in live if t.status == "under_review"),
        "ready_for_review": pr.status == "active" and open_points == 0 and ((bool(live) and len(done) == len(live)) or (not live and bool(points) and done_points == len(points))),
    }  # fmt: skip


def summary(db: Session, pr: Project) -> dict:
    c = counts(db, pr)
    head_reviewer = db.scalar(select(Employee.full_name).where(Employee.user_id == pr.head_reviewed_by_user_id)) if getattr(pr, "head_reviewed_by_user_id", None) else None
    from app.modules.org.models import Company
    comp = db.get(Company, getattr(pr, "company_id", 1)) if getattr(pr, "company_id", None) else None
    company_obj = {"id": comp.id, "name": comp.name, "code": comp.code} if comp else None
    return {
        "id": pr.id, "code": pr.code, "name": pr.name, "description": pr.description, "status": pr.status,
        "priority": getattr(pr, "priority", "medium") or "medium",
        "special_note": getattr(pr, "special_note", None),
        "expected_result": pr.expected_result, "head": _person(db, pr.head_employee_id),
        "sub_head": _person(db, getattr(pr, "sub_head_employee_id", None)),
        "heads": [_person(db, hid) for hid in loop.project_head_ids(db, pr)],
        "created_by": _person(db, getattr(pr, "owner_employee_id", None)),
        "qa": _person(db, pr.qa_employee_id),
        "qa_members": [_person(db, qid) for qid in sorted(project_qa_ids(db, pr))],
        "assignee": _person(db, pr.assignee_id), "progress_pct": pr.progress_pct,
        "department_id": pr.department_id,
        "company_id": getattr(pr, "company_id", 1),
        "company": company_obj,
        "head_reviewed_at": _z(getattr(pr, "head_reviewed_at", None)),
        "head_reviewed_by": head_reviewer,
        "head_review_note": getattr(pr, "head_review_note", None),
        "starts_on": pr.starts_on.isoformat() if pr.starts_on else None, "ends_on": pr.ends_on.isoformat() if pr.ends_on else None,
        "deadline_pending": bool(getattr(pr, "deadline_pending", False) or pr.ends_on is None),
        "counts": c, "ready_for_review": c["ready_for_review"],
    }  # fmt: skip


def can_head_submit(db: Session, p: Principal, pr: Project) -> bool:
    if pr.status != "active" or not counts(db, pr)["ready_for_review"] or pr.head_reviewed_at is not None:
        return False
    if is_leadership(p):
        return False
    me = _me(p)
    if not me:
        return False
    if me in loop.project_head_ids(db, pr):
        return True
    if pr.department_id:
        dept = db.get(Department, pr.department_id)
        if dept and me in (dept.head_employee_id, getattr(dept, "sub_head_employee_id", None)):
            return True
    return False


def list_projects(db: Session, p: Principal, company_id: int | None = None) -> list[dict]:
    q = select(Project).order_by(Project.name)
    if company_id is not None:
        q = q.where(Project.company_id == company_id)
    return [summary(db, pr) for pr in db.scalars(q) if can_view(db, p, pr)]


def detail(db: Session, p: Principal, pr: Project) -> dict:
    from app.modules.tasks import service, voice_notes
    from app.modules.timetracking import service as ts

    tasks = service.list_tasks(db, p, {"project_id": pr.id}, 1, 100)["items"]
    by_id = {t["id"]: t for t in tasks}
    out = summary(db, pr)
    points = []
    for x in db.scalars(select(ProjectPoint).where(ProjectPoint.project_id == pr.id).order_by(ProjectPoint.position, ProjectPoint.id)):
        task = db.get(Task, x.task_id) if x.task_id else None
        t = by_id.get(x.task_id)
        points.append({
            "id": x.id, "title": x.title, "details": x.details, "expected_result": x.expected_result, "position": x.position,
            "is_done": x.is_done,
            "status": _point_status(x, task),
            "task": ({"id": t["id"], "task_no": t["task_no"], "status": t["status"], "assignee": t["assignee"], "due_at": t["due_at"],
                      "review_stage": t.get("review_stage")} if t else None),
        })  # fmt: skip
    members = [_person(db, i) for i in sorted(team_ids(db, pr))]
    reviewer = db.scalar(select(Employee.full_name).where(Employee.user_id == pr.reviewed_by_user_id)) if pr.reviewed_by_user_id else None
    me_emp_id = _me(p)
    can_track_time = bool(
        me_emp_id
        and pr.status in ("active", "on_hold")
        and (
            pr.assignee_id == me_emp_id
            or me_emp_id in team_ids(db, pr)
            or me_emp_id in project_qa_ids(db, pr)
            or me_emp_id in loop.project_head_ids(db, pr)
            or is_leadership(p)
        )
    )
    return out | {
        "members": members, "points": points, "tasks": tasks, "completed_at": _z(pr.completed_at), "review_note": pr.review_note,
        "reviewed_by": reviewer, "created_at": _z(pr.created_at),
        "voice_notes": voice_notes.list_for_project(db, pr.id),
        "time": ts.project_time(db, pr, me_emp_id),
        "can_track_time": can_track_time,
        "can_manage": p.has("project.manage"),
        "can_edit": can_edit_project(p, pr),
        "can_delete": can_delete_project(p, pr),
        "can_set_deadline": can_set_project_deadline(db, p, pr),
        "can_head_complete": can_head_submit(db, p, pr),
        "can_complete": is_leadership(p) and p.has("project.manage") and pr.status == "active" and out["ready_for_review"],
    }  # fmt: skip


# ---------------------------------------------------------------- helpers


def _code_for(db: Session, name: str) -> str:
    base = re.sub(r"[^A-Z0-9]+", "-", name.upper()).strip("-")[:20] or "PROJECT"
    code, n = base, 1
    while db.scalar(select(Project.id).where(Project.code == code)):
        n += 1
        code = f"{base}-{n}"
    return code


def check_person(db: Session, emp_id: int, what: str) -> Employee:
    e = db.get(Employee, emp_id)
    if e is None or e.status == "inactive":
        raise AppError("INVALID_EMPLOYEE", f"The {what} must be an active employee", 422)
    return e


_employee = check_person


def _tell(db: Session, p: Principal, event: str, pr: Project, emp: Employee) -> None:
    """One person is told about the project (head named / added to the team)."""
    outbox.emit(db, event, None, p.user.id, {"after": {"project_id": pr.id, "project": pr.name, "user_id": emp.user_id, **_facts(pr)}})


def _facts(pr: Project) -> dict:
    """What a person added to a project needs to know at once: the deadline and the expected result."""
    return {"starts_on": pr.starts_on.isoformat() if pr.starts_on else "", "ends_on": pr.ends_on.isoformat() if pr.ends_on else "",
            "expected_result": (pr.expected_result or "")[:1000]}


def _set_members(db: Session, p: Principal, pr: Project, ids: list[int]) -> None:
    wanted = {i for i in ids}
    for i in wanted:
        _employee(db, i, "team member")
    have = team_ids(db, pr)
    for i in have - wanted:
        db.query(ProjectMember).filter(ProjectMember.project_id == pr.id, ProjectMember.employee_id == i).delete()
    for i in sorted(wanted - have):
        db.add(ProjectMember(project_id=pr.id, employee_id=i))
        if pr.ends_on is not None and not getattr(pr, "deadline_pending", False):
            _tell(db, p, "PROJECT_MEMBER_ADDED", pr, db.get(Employee, i))
    db.flush()


def _set_heads(db: Session, p: Principal, pr: Project, head_ids: list[int] | None, request: Request | None) -> None:
    if head_ids is None:
        return
    wanted = set(head_ids)
    for hid in wanted:
        _employee(db, hid, "project head")
    have = set(db.scalars(select(ProjectHead.employee_id).where(ProjectHead.project_id == pr.id)))
    for hid in have - wanted:
        db.query(ProjectHead).filter(ProjectHead.project_id == pr.id, ProjectHead.employee_id == hid).delete()
    for hid in wanted - have:
        db.add(ProjectHead(project_id=pr.id, employee_id=hid))
        _tell(db, p, "PROJECT_HEAD_NAMED", pr, db.get(Employee, hid))
    ordered = [h for h in head_ids if h in wanted]
    pr.head_employee_id = ordered[0] if len(ordered) > 0 else None
    pr.sub_head_employee_id = ordered[1] if len(ordered) > 1 else None
    db.flush()
    resettle_reviews(db, p, pr, request)


def _set_head(db: Session, p: Principal, pr: Project, head_id: int | None, request: Request | None) -> None:
    if head_id == pr.head_employee_id:
        return
    old_head = pr.head_employee_id
    head = _employee(db, head_id, "project head") if head_id is not None else None
    pr.head_employee_id = head_id
    if old_head:
        db.query(ProjectHead).filter(ProjectHead.project_id == pr.id, ProjectHead.employee_id == old_head).delete()
    if head_id:
        db.add(ProjectHead(project_id=pr.id, employee_id=head_id))
    db.flush()
    if head is not None:
        _tell(db, p, "PROJECT_HEAD_NAMED", pr, head)
    resettle_reviews(db, p, pr, request)


def _set_sub_head(db: Session, p: Principal, pr: Project, sub_head_id: int | None, request: Request | None) -> None:
    if sub_head_id == getattr(pr, "sub_head_employee_id", None):
        return
    old_sub = getattr(pr, "sub_head_employee_id", None)
    sub_head = _employee(db, sub_head_id, "project sub-head") if sub_head_id is not None else None
    pr.sub_head_employee_id = sub_head_id
    if old_sub:
        db.query(ProjectHead).filter(ProjectHead.project_id == pr.id, ProjectHead.employee_id == old_sub).delete()
    if sub_head_id:
        db.add(ProjectHead(project_id=pr.id, employee_id=sub_head_id))
    db.flush()
    if sub_head is not None:
        _tell(db, p, "PROJECT_SUB_HEAD_NAMED", pr, sub_head)
    resettle_reviews(db, p, pr, request)


def _set_qa_members(db: Session, p: Principal, pr: Project, qa_ids: list[int] | None, request: Request | None) -> None:
    if qa_ids is None:
        return
    wanted = set(qa_ids)
    for qid in wanted:
        _employee(db, qid, "QA")
    have = set(db.scalars(select(ProjectQAMember.employee_id).where(ProjectQAMember.project_id == pr.id)))
    for qid in have - wanted:
        db.query(ProjectQAMember).filter(ProjectQAMember.project_id == pr.id, ProjectQAMember.employee_id == qid).delete()
    for qid in wanted - have:
        db.add(ProjectQAMember(project_id=pr.id, employee_id=qid))
        if pr.ends_on is not None and not getattr(pr, "deadline_pending", False):
            _tell(db, p, "PROJECT_QA_NAMED", pr, db.get(Employee, qid))
    primary_qa = sorted(wanted)[0] if wanted else None
    if pr.qa_employee_id != primary_qa:
        pr.qa_employee_id = primary_qa
    db.flush()
    resettle_reviews(db, p, pr, request)


def _set_qa(db: Session, p: Principal, pr: Project, qa_id: int | None, request: Request | None) -> None:
    _set_qa_members(db, p, pr, [qa_id] if qa_id is not None else [], request)


def resettle_reviews(db: Session, p: Principal, pr: Project, request: Request | None) -> None:
    """Finished work waiting at a stage that no longer has anyone (head/QA removed) moves on to the next stage."""
    for t in db.scalars(select(Task).where(Task.project_id == pr.id, Task.status == "under_review", Task.review_stage.isnot(None))):
        resettle_task(db, p, t, request)


def resettle_task(db: Session, p: Principal, t: Task, request: Request | None) -> None:
    if t.status != "under_review" or t.review_stage is None or t.review_stage in loop.stages(db, t):
        return
    t.review_stage = loop.next_stage(db, t, t.review_stage)
    t.version += 1
    announce_stage(db, p, t, request)


def reopen_if_completed(db: Session, p: Principal, pr: Project, why: str, request: Request | None) -> None:
    """New work in a completed project puts it back to active: it is not finished any more."""
    if pr.status == "completed":
        pr.status, pr.completed_at, pr.reviewed_by_user_id, pr.review_note = "active", None, None, None
        pr.head_reviewed_at, pr.head_reviewed_by_user_id, pr.head_review_note = None, None, None
        audit.log(db, p.user.id, "PROJECT_REOPENED", "project", pr.id, after={"why": why}, request=request)


# ---------------------------------------------------------------- create / update


def create_project(db: Session, p: Principal, d: dict, request: Request) -> Project:
    name = d["name"].strip()
    code = (d.get("code") or "").upper() or _code_for(db, name)
    if db.scalar(select(Project.id).where(Project.code == code)):
        raise Conflict("PROJECT_EXISTS", "A project with this code already exists")
    s = d.get("starts_on") or cal.utc_to_local(db, clock.utcnow()).date()
    e = d.get("ends_on")
    if e is not None:
        if e < cal.utc_to_local(db, clock.utcnow()).date():
            raise AppError("PAST_DEADLINE", "The project deadline cannot be in the past", 422)
        if s and e < s:
            raise AppError("INVALID_DATES", "End date cannot be before start date", 422)

    company_id = d.get("company_id") or (p.employee.company_id if p.employee and getattr(p.employee, "company_id", None) else 1)
    if not p.can_access_company(company_id):
        raise Forbidden("You cannot create projects for this company")

    head_ids = d.get("head_employee_ids")
    head_id = d.get("head_employee_id")
    sub_head_id = d.get("sub_head_employee_id")
    assignee_id = d.get("assignee_id")
    member_ids = d.get("member_ids") or []
    department_id = d.get("department_id")

    from app.modules.org import models as org_models

    def _assert_project_emp_company(emp_id: int | None, role_name: str):
        if not emp_id:
            return
        emp = check_person(db, emp_id, role_name)
        cids = org_models.employee_company_ids(db, emp)
        if cids is not None and company_id not in cids:
            raise Forbidden(f"{role_name.capitalize()} '{emp.full_name}' does not belong to the selected company")

    if assignee_id:
        _assert_project_emp_company(assignee_id, "assignee")
    for mid in member_ids:
        _assert_project_emp_company(mid, "team member")
    for hid in (head_ids or []):
        _assert_project_emp_company(hid, "project head")
    for qid in (d.get("qa_employee_ids") or ([] if not d.get("qa_employee_id") else [d.get("qa_employee_id")])):
        _assert_project_emp_company(qid, "QA member")

    if not head_ids and head_id is None and sub_head_id is None:
        from app.modules.org import service as org_service

        target_emp = None
        if assignee_id:
            target_emp = db.get(Employee, assignee_id)
        if not target_emp and member_ids:
            target_emp = db.get(Employee, member_ids[0])
        creator_emp_id = p.employee.id if p.employee else None
        mediators = org_service.mediator_ids_between(db, p.employee, target_emp) if target_emp is not None else None
        if target_emp is None or mediators:
            dept_id = target_emp.department_id if target_emp else department_id
            if dept_id:
                dept = db.get(Department, dept_id)
                if dept:
                    mediator_set = set(mediators) if mediators is not None else None
                    fallback_heads = []
                    if (
                        dept.head_employee_id
                        and dept.head_employee_id != creator_emp_id
                        and dept.head_employee_id != assignee_id
                        and (mediator_set is None or dept.head_employee_id in mediator_set)
                    ):
                        head_id = dept.head_employee_id
                        fallback_heads.append(dept.head_employee_id)
                    sub_id = getattr(dept, "sub_head_employee_id", None)
                    if (
                        sub_id
                        and sub_id != creator_emp_id
                        and sub_id != assignee_id
                        and (mediator_set is None or sub_id in mediator_set)
                    ):
                        sub_head_id = sub_id
                        fallback_heads.append(sub_id)
                    if fallback_heads:
                        head_ids = fallback_heads
    elif head_ids and not head_id:
        head_id = head_ids[0]
        if len(head_ids) > 1 and not sub_head_id:
            sub_head_id = head_ids[1]
    elif not head_ids and (head_id or sub_head_id):
        head_ids = [h for h in (head_id, sub_head_id) if h]

    qa_ids = d.get("qa_employee_ids")
    if qa_ids is None and d.get("qa_employee_id"):
        qa_ids = [d["qa_employee_id"]]

    from app.modules.tasks import voice_notes
    draft_notes = voice_notes.validate_draft_ids(db, p, d.get("voice_note_ids") or [])

    pr = Project(code=code, name=name, description=d.get("description"), expected_result=d.get("expected_result"),
                 department_id=department_id, company_id=company_id, starts_on=s, ends_on=e,
                 deadline_pending=(e is None),
                 owner_employee_id=p.employee.id if p.employee else None,
                 assignee_id=assignee_id, progress_pct=0,
                 priority=d.get("priority", "medium"),
                 special_note=d.get("special_note") or d.get("instructions"))
    db.add(pr)
    db.flush()
    if draft_notes:
        voice_notes.link_to_project(db, p, pr, draft_notes, request)
    _set_heads(db, p, pr, head_ids or [], request)
    if sub_head_id and not head_ids:
        _set_sub_head(db, p, pr, sub_head_id, request)
    _set_qa_members(db, p, pr, qa_ids or [], request)
    _set_members(db, p, pr, member_ids)
    for pt in d.get("points") or []:
        _new_point(db, p, pr, pt)
    if e is None:
        deadline_heads = loop.deadline_head_ids_for_project(
            db, pr, assigner_emp_id=(p.employee.id if p.employee else None)
        )
        if not deadline_heads:
            code_err = "DEADLINE_REQUIRED" if p.rank < 70 else "DEADLINE_HEAD_REQUIRED"
            raise AppError(
                code_err,
                "This employee does not have any head between you and them — you need to add a deadline.",
                422,
            )
        target_user_ids = [
            uid for uid in (db.scalar(select(Employee.user_id).where(Employee.id == hid)) for hid in deadline_heads) if uid
        ]
        outbox.emit(db, "PROJECT_DEADLINE_NEEDED", None, p.user.id, {"after": {
            "project_id": pr.id, "project": pr.name, "expected_result": (pr.expected_result or "")[:1000],
            "company_id": pr.company_id, "target_user_ids": target_user_ids,
        }})
    else:
        outbox.emit(db, "PROJECT_CREATED", None, p.user.id, {"after": {
            "project_id": pr.id, "project": pr.name, **_facts(pr), "head": _name(db, pr.head_employee_id),
            "sub_head": _name(db, pr.sub_head_employee_id), "qa": _name(db, pr.qa_employee_id),
            "team": ", ".join(_name(db, i) for i in sorted(team_ids(db, pr)))}})
    audit.log(db, p.user.id, "PROJECT_CREATED", "project", pr.id,
              after={"code": pr.code, "name": pr.name, "company_id": pr.company_id, "assignee_id": pr.assignee_id, "head_employee_id": pr.head_employee_id, "sub_head_employee_id": pr.sub_head_employee_id, "qa_employee_id": pr.qa_employee_id, "points": len(d.get("points") or []), "deadline_pending": bool(e is None)}, request=request)  # fmt: skip
    return pr


def set_project_deadline(db: Session, p: Principal, pr: Project, ends_on, request: Request) -> Project:
    """Head / Sub-Head / Leadership sets the initial deadline on a pending-deadline project and releases it to the team."""
    if pr.status in ("completed", "archived"):
        raise Conflict("PROJECT_CLOSED", "Cannot set a deadline on a completed or archived project")
    if pr.ends_on is not None and not getattr(pr, "deadline_pending", False):
        raise Conflict("DEADLINE_ALREADY_SET", "This project already has a deadline")
    if not can_set_project_deadline(db, p, pr):
        raise Forbidden("Only the responsible Project Head, Department Head, or Leadership can set this project's deadline")
    today = cal.utc_to_local(db, clock.utcnow()).date()
    if ends_on < today:
        raise AppError("PAST_DEADLINE", "The project deadline cannot be in the past", 422)
    if pr.starts_on and ends_on < pr.starts_on:
        raise AppError("INVALID_DATES", "End date cannot be before start date", 422)
    pr.ends_on = ends_on
    pr.deadline_pending = False
    db.flush()
    notified: set[int] = set()
    for mid in sorted(team_ids(db, pr)):
        notified.add(mid)
        emp = db.get(Employee, mid)
        if emp:
            _tell(db, p, "PROJECT_MEMBER_ADDED", pr, emp)
    if pr.assignee_id and pr.assignee_id not in notified:
        emp = db.get(Employee, pr.assignee_id)
        if emp:
            _tell(db, p, "PROJECT_MEMBER_ADDED", pr, emp)
    for qid in sorted(project_qa_ids(db, pr)):
        emp = db.get(Employee, qid)
        if emp:
            _tell(db, p, "PROJECT_QA_NAMED", pr, emp)
    setter = p.employee.full_name if p.employee else p.user.email
    outbox.emit(db, "PROJECT_DEADLINE_SET", None, p.user.id, {"after": {
        "project_id": pr.id, "project": pr.name, "ends_on": ends_on.isoformat(),
        "set_by": setter, "company_id": pr.company_id,
    }})
    outbox.emit(db, "PROJECT_CREATED", None, p.user.id, {"after": {
        "project_id": pr.id, "project": pr.name, **_facts(pr), "head": _name(db, pr.head_employee_id),
        "sub_head": _name(db, pr.sub_head_employee_id), "qa": _name(db, pr.qa_employee_id),
        "team": ", ".join(_name(db, i) for i in sorted(team_ids(db, pr)))}})
    audit.log(db, p.user.id, "PROJECT_DEADLINE_SET", "project", pr.id, after={"ends_on": ends_on.isoformat(), "set_by": setter}, request=request)
    return pr


def _name(db: Session, emp_id: int | None) -> str:
    e = db.get(Employee, emp_id) if emp_id else None
    return e.full_name if e else ""


def update_project(db: Session, p: Principal, pr: Project, d: dict, request: Request) -> None:
    from app.modules.tasks import voice_notes

    if "ends_on" in d and d["ends_on"] is None:
        raise AppError("DEADLINE_REQUIRED", "A project needs a deadline (end date)", 422)
    draft_notes = voice_notes.validate_draft_ids(db, p, d.get("voice_note_ids") or [], allow_project_id=pr.id) if "voice_note_ids" in d and d["voice_note_ids"] is not None else []
    target_comp = pr.company_id
    if "company_id" in d and d["company_id"] != pr.company_id:
        if not p.can_access_company(d["company_id"]):
            raise Forbidden("Access denied for this company")
        target_comp = d["company_id"]

    from app.modules.org import models as org_models

    def _assert_project_emp_company(emp_id: int | None, role_name: str):
        if not emp_id:
            return
        emp = check_person(db, emp_id, role_name)
        cids = org_models.employee_company_ids(db, emp)
        if cids is not None and target_comp not in cids:
            raise Forbidden(f"{role_name.capitalize()} '{emp.full_name}' does not belong to the project's company")

    if "assignee_id" in d and d["assignee_id"]:
        _assert_project_emp_company(d["assignee_id"], "assignee")
    if "member_ids" in d and d["member_ids"] is not None:
        for mid in d["member_ids"]:
            _assert_project_emp_company(mid, "team member")
    if "head_employee_ids" in d and d["head_employee_ids"] is not None:
        for hid in d["head_employee_ids"]:
            _assert_project_emp_company(hid, "project head")
    elif "head_employee_id" in d and d["head_employee_id"]:
        _assert_project_emp_company(d["head_employee_id"], "project head")
    if "sub_head_employee_id" in d and d["sub_head_employee_id"]:
        _assert_project_emp_company(d["sub_head_employee_id"], "project sub-head")
    if "qa_employee_ids" in d and d["qa_employee_ids"] is not None:
        for qid in d["qa_employee_ids"]:
            _assert_project_emp_company(qid, "QA member")
    elif "qa_employee_id" in d and d["qa_employee_id"]:
        _assert_project_emp_company(d["qa_employee_id"], "QA member")

    before, after = {}, {}
    for k in ("name", "description", "expected_result", "starts_on", "ends_on", "priority", "special_note"):
        if k in d and getattr(pr, k) != d[k]:
            before[k], after[k] = str(getattr(pr, k)), str(d[k])
            setattr(pr, k, d[k])
    if "company_id" in d and d["company_id"] != pr.company_id:
        before["company_id"], after["company_id"] = pr.company_id, d["company_id"]
        pr.company_id = d["company_id"]
    if "status" in d and d["status"] != pr.status:
        if pr.status == "completed" and d["status"] == "active":
            reopen_if_completed(db, p, pr, "reopened by hand", request)
        elif pr.status == "completed":
            raise Conflict("PROJECT_COMPLETED", "A completed project can only be reopened (set it to active)")
        else:
            before["status"], after["status"] = pr.status, d["status"]
            pr.status = d["status"]
    if pr.starts_on and pr.ends_on and pr.ends_on < pr.starts_on:
        raise AppError("INVALID_DATES", "End date cannot be before start date", 422)
    if "head_employee_ids" in d and d["head_employee_ids"] is not None:
        before["heads"] = sorted(loop.project_head_ids(db, pr))
        after["heads"] = sorted(d["head_employee_ids"])
        _set_heads(db, p, pr, d["head_employee_ids"], request)
    elif "head_employee_id" in d:
        before["head_employee_id"], after["head_employee_id"] = pr.head_employee_id, d["head_employee_id"]
        _set_head(db, p, pr, d["head_employee_id"], request)
    if "sub_head_employee_id" in d and "head_employee_ids" not in d:
        before["sub_head_employee_id"], after["sub_head_employee_id"] = getattr(pr, "sub_head_employee_id", None), d["sub_head_employee_id"]
        _set_sub_head(db, p, pr, d["sub_head_employee_id"], request)
    if "qa_employee_ids" in d and d["qa_employee_ids"] is not None:
        before["qa_members"] = sorted(project_qa_ids(db, pr))
        after["qa_members"] = sorted(d["qa_employee_ids"])
        _set_qa_members(db, p, pr, d["qa_employee_ids"], request)
    elif "qa_employee_id" in d:
        before["qa_employee_id"], after["qa_employee_id"] = pr.qa_employee_id, d["qa_employee_id"]
        _set_qa(db, p, pr, d["qa_employee_id"], request)
    if "member_ids" in d and d["member_ids"] is not None:
        before["members"], after["members"] = sorted(team_ids(db, pr)), sorted(d["member_ids"])
        _set_members(db, p, pr, d["member_ids"])
    if "assignee_id" in d and d["assignee_id"] != pr.assignee_id:
        before["assignee_id"], after["assignee_id"] = pr.assignee_id, d["assignee_id"]
        pr.assignee_id = d["assignee_id"]
    if "progress_pct" in d and d["progress_pct"] != pr.progress_pct:
        before["progress_pct"], after["progress_pct"] = pr.progress_pct, d["progress_pct"]
        pr.progress_pct = d["progress_pct"]
    if draft_notes:
        voice_notes.link_to_project(db, p, pr, draft_notes, request)
    if after:
        audit.log(db, p.user.id, "PROJECT_UPDATED", "project", pr.id, before=before, after=after, request=request)


def delete_project(db: Session, p: Principal, project_id: int, request: Request) -> None:
    from app.modules.tasks import attachments as att
    from app.modules.tasks.models import VoiceNote
    from app.modules.timetracking.models import TimeCorrection, TimeLog, TimerCheckin

    pr = get_project(db, project_id)
    for vn in db.scalars(select(VoiceNote).where(VoiceNote.project_id == pr.id)):
        path = att.path_for(vn.stored_key)
        db.delete(vn)
        try:
            if path.exists():
                path.unlink()
        except OSError:
            pass
    tl_ids = list(db.scalars(select(TimeLog.id).where(TimeLog.project_id == pr.id)))
    if tl_ids:
        db.query(TimerCheckin).filter(TimerCheckin.time_log_id.in_(tl_ids)).delete(synchronize_session=False)
        db.query(TimeCorrection).filter(TimeCorrection.time_log_id.in_(tl_ids)).delete(synchronize_session=False)
        db.query(TimeLog).filter(TimeLog.id.in_(tl_ids)).delete(synchronize_session=False)
    db.query(ProjectPoint).filter(ProjectPoint.project_id == pr.id).delete()
    db.query(ProjectHead).filter(ProjectHead.project_id == pr.id).delete()
    db.query(ProjectQAMember).filter(ProjectQAMember.project_id == pr.id).delete()
    db.query(ProjectMember).filter(ProjectMember.project_id == pr.id).delete()
    db.query(Task).filter(Task.project_id == pr.id).update({"project_id": None})
    audit.log(db, p.user.id, "PROJECT_DELETED", "project", pr.id, before={"code": pr.code, "name": pr.name}, request=request)
    db.delete(pr)
    db.flush()


# ---------------------------------------------------------------- points


def _new_point(db: Session, p: Principal, pr: Project, d: dict) -> ProjectPoint:
    title = (d.get("title") or "").strip()
    if len(title) < 2:
        raise AppError("TITLE_REQUIRED", "Give the point a short title", 422)
    pos = (db.scalar(select(func.max(ProjectPoint.position)).where(ProjectPoint.project_id == pr.id)) or 0) + 1
    pt = ProjectPoint(project_id=pr.id, title=title[:200], details=(d.get("details") or "").strip() or None,
                      expected_result=(d.get("expected_result") or "").strip() or None, position=pos, created_by_user_id=p.user.id)  # fmt: skip
    db.add(pt)
    db.flush()
    return pt


def point_dict(db: Session, x: ProjectPoint) -> dict:
    task = db.get(Task, x.task_id) if x.task_id else None
    return {"id": x.id, "title": x.title, "details": x.details, "expected_result": x.expected_result, "status": _point_status(x, task),
            "is_done": x.is_done, "task_id": x.task_id}  # fmt: skip


def toggle_point(db: Session, p: Principal, pr: Project, point_id: int, request: Request | None) -> ProjectPoint:
    x = _point(db, pr, point_id)
    x.is_done = not x.is_done
    db.flush()
    audit.log(db, p.user.id, "PROJECT_POINT_TOGGLED", "project", pr.id, after={"point_id": x.id, "is_done": x.is_done}, request=request)
    check_ready(db, pr)
    return x


def _point(db: Session, pr: Project, point_id: int) -> ProjectPoint:
    x = db.get(ProjectPoint, point_id)
    if x is None or x.project_id != pr.id:
        raise NotFound("Point")
    return x


def add_point(db: Session, p: Principal, pr: Project, d: dict, request: Request) -> ProjectPoint:
    if pr.status == "archived":
        raise Conflict("PROJECT_ARCHIVED", "Reactivate the project before adding to it")
    pt = _new_point(db, p, pr, d)
    reopen_if_completed(db, p, pr, "a new point was added", request)
    audit.log(db, p.user.id, "PROJECT_POINT_ADDED", "project", pr.id, after={"point_id": pt.id, "title": pt.title}, request=request)
    return pt


def _assignable_state(db: Session, x: ProjectPoint) -> bool:
    task = db.get(Task, x.task_id) if x.task_id else None
    return x.task_id is None or task is None or task.status == "cancelled"


def update_point(db: Session, p: Principal, pr: Project, point_id: int, d: dict, request: Request) -> ProjectPoint:
    x = _point(db, pr, point_id)
    if not _assignable_state(db, x):
        raise Conflict("POINT_ASSIGNED", "This point is already a task. Edit the task instead.")
    for k in ("title", "details", "expected_result"):
        if k in d:
            v = (d[k] or "").strip() or None
            if k == "title" and (v is None or len(v) < 2):
                raise AppError("TITLE_REQUIRED", "Give the point a short title", 422)
            setattr(x, k, v)
    db.flush()
    audit.log(db, p.user.id, "PROJECT_POINT_UPDATED", "project", pr.id, after={"point_id": x.id, **{k: d[k] for k in d}}, request=request)
    return x


def delete_point(db: Session, p: Principal, pr: Project, point_id: int, request: Request) -> None:
    x = _point(db, pr, point_id)
    if not _assignable_state(db, x):
        raise Conflict("POINT_ASSIGNED", "This point is already a task and cannot be removed")
    audit.log(db, p.user.id, "PROJECT_POINT_REMOVED", "project", pr.id, before={"point_id": x.id, "title": x.title}, request=request)
    db.delete(x)
    db.flush()
    check_ready(db, pr)


def assign_point(db: Session, p: Principal, pr: Project, point_id: int, d: dict, request: Request):
    from app.modules.tasks import service

    x = _point(db, pr, point_id)
    if not _assignable_state(db, x):
        raise Conflict("POINT_ASSIGNED", "This point has already been assigned")
    body = {
        "title": x.title, "description": "\n\n".join(s for s in (x.details, f"Expected result: {x.expected_result}" if x.expected_result else None) if s) or x.title,
        "instructions": d.get("instructions") or d.get("special_note"),
        "special_note": d.get("special_note") or d.get("instructions"),
        "assignee_id": d["assignee_id"], "priority": d.get("priority", "medium"),
        "due_date": d.get("due_date") or pr.ends_on,
        "head_employee_id": d.get("head_employee_id"), "sub_head_employee_id": d.get("sub_head_employee_id"),
        "head_employee_ids": d.get("head_employee_ids"),
        "qa_employee_id": d.get("qa_employee_id"), "qa_employee_ids": d.get("qa_employee_ids"),
        "start_date": d.get("start_date"), "estimated_hours": d.get("estimated_hours"), "project_id": pr.id,
        "category_id": d.get("category_id"), "type_id": d.get("type_id"),
        "company_id": getattr(pr, "company_id", 1),
        "voice_note_ids": d.get("voice_note_ids") or [],
    }  # fmt: skip
    task, warnings = service.create_task(db, p, body, request)
    x.task_id = task.id
    db.flush()
    return task, x, warnings


# ---------------------------------------------------------------- the team rule, hooks used by tasks


def assert_can_take_task(db: Session, project_id: int, assignee_id: int) -> Project:
    """Called by task creation. With a team, only members (and the head) may receive tasks in the project."""
    pr = get_project(db, project_id)
    if pr.status in ("archived", "on_hold"):
        raise AppError("PROJECT_NOT_ACTIVE", f"This project is {pr.status.replace('_', ' ')}; reactivate it first", 409)
    team = team_ids(db, pr)
    if team and assignee_id not in team and assignee_id != pr.head_employee_id:
        raise AppError("NOT_ON_PROJECT_TEAM", "This project has a team. Add the person to the project first, or pick a team member.", 422)
    from app.modules.org import models as org_models
    assignee = db.get(Employee, assignee_id)
    cids = org_models.employee_company_ids(db, assignee) if assignee else None
    if cids is not None and getattr(pr, "company_id", 1) not in cids:
        raise Forbidden("Assignee does not belong to the project's company")
    return pr


def on_task_created(db: Session, p: Principal, t: Task, pr: Project | None, request: Request | None) -> None:
    """The head and the QA are told about every task created for them; new work reopens a completed project."""
    if pr is not None:
        reopen_if_completed(db, p, pr, "a task was added", request)
    tell_head_and_qa(db, p, t, pr, request)


def tell_head_and_qa(db: Session, p: Principal, t: Task, pr: Project | None, request: Request | None, only: tuple[str, ...] = ("head", "qa")) -> None:
    after = {"project": pr.name if pr else "", "project_id": pr.id if pr else None}
    head, qa = loop.named_head_id(db, t), loop.named_qa_id(db, t)  # only people somebody chose; a department head hears via the normal task rules
    if pr and "head" in only and head and head != t.assignee_id:
        audit.log(db, p.user.id, "PROJECT_TASK_ASSIGNED", "task", t.id, after=after, request=request, task_id=t.id)
    if "qa" in only and qa and qa != t.assignee_id:
        audit.log(db, p.user.id, "TASK_QA_ASSIGNED", "task", t.id, after=after, request=request, task_id=t.id)


def announce_stage(db: Session, p: Principal, t: Task, request: Request | None) -> None:
    """Tell whoever's turn it is that finished work is waiting for them."""
    pr = db.get(Project, t.project_id) if t.project_id else None
    action = {"qa": "TASK_QA_REVIEW_NEEDED", "head": "TASK_HEAD_REVIEW_NEEDED"}.get(t.review_stage, "TASK_LEADERSHIP_REVIEW_NEEDED")
    audit.log(db, p.user.id, action, "task", t.id, after={"project": pr.name if pr else "", "project_id": pr.id if pr else None}, request=request, task_id=t.id)


def my_turn_to_review(db: Session, p: Principal, t: Task) -> bool:
    if t.status != "under_review" or not t.review_stage:
        return False
    if not p.employee:
        return is_leadership(p) and t.review_stage == "leadership"
    if p.employee.id == t.assignee_id and p.rank < 100:
        return False
    if t.review_stage == "qa":
        return p.employee.id in loop.qa_ids(db, t)
    if t.review_stage == "head":
        return p.employee.id in loop.effective_heads(db, t)
    return is_leadership(p)


def first_stage(db: Session, t: Task) -> str:
    """Where finished work goes first: QA if there is one, else the head, else leadership (nobody reviews their own work)."""
    return loop.first_stage(db, t)


def check_ready(db: Session, pr: Project) -> None:
    """When the last piece of work is signed off, tell the Owner and CEO the project is ready for their review (once)."""
    c = counts(db, pr)
    if c["ready_for_review"]:
        outbox.emit(db, "PROJECT_READY_FOR_REVIEW", None, None, {"after": {"project_id": pr.id, "project": pr.name}},
                    dedupe_key=f"PROJECT_READY:{pr.id}:{c['done_tasks']}")  # fmt: skip


def complete_project(db: Session, p: Principal, project_id: int, note: str | None, request: Request) -> Project:
    if p.rank < 40 or not (is_leadership(p) or p.has("project.manage")):
        raise Forbidden("Only project leaders or leadership can complete or submit projects")
    pr = get_project(db, project_id)
    if pr.status == "completed":
        raise Conflict("ALREADY_COMPLETED", "This project is already completed")
    if not counts(db, pr)["ready_for_review"]:
        raise Conflict("PROJECT_NOT_READY", "Every point must be assigned and every task completed (or cancelled) first")

    # If caller is Head or SubHead (not leadership)
    if not is_leadership(p):
        if not can_head_submit(db, p, pr):
            raise Forbidden("Only the project Head, SubHead, Owner, or CEO can review and submit or complete this project")
        pr.head_reviewed_at = clock.utcnow()
        pr.head_reviewed_by_user_id = p.user.id
        pr.head_review_note = (note or "").strip() or None
        audit.log(db, p.user.id, "PROJECT_SUBMITTED_FOR_LEADERSHIP", "project", pr.id, after={"note": pr.head_review_note}, request=request)
        outbox.emit(db, "PROJECT_READY_FOR_REVIEW", None, None, {"after": {"project_id": pr.id, "project": pr.name, "head_note": pr.head_review_note}})
        return pr

    # Caller is Owner or CEO (leadership)
    pr.status, pr.completed_at, pr.reviewed_by_user_id, pr.review_note = "completed", clock.utcnow(), p.user.id, (note or "").strip() or None
    audit.log(db, p.user.id, "PROJECT_COMPLETED", "project", pr.id, after={"note": pr.review_note}, request=request)
    outbox.emit(db, "PROJECT_COMPLETED", None, p.user.id, {"after": {"project_id": pr.id, "project": pr.name}})
    return pr
