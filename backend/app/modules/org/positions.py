"""Pre-invite organization hierarchy blueprint (`org_positions`) so Founder, CEO, and COO can structure
roles, reporting lines, and departments before inviting people."""

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError, Conflict, Forbidden, NotFound
from app.modules.audit import service as audit
from app.modules.org.models import Company, Department, Employee, OrgPosition, RoleInvite
from app.modules.rbac.models import Role
from app.modules.rbac.policy import Principal

ALLOWED_ROLES = {"ceo", "manager", "department_head", "sub_head", "employee"}


def _resolve_company_id(db: Session, p: Principal, company_id: int | None) -> int:
    cids = p.company_ids()
    if company_id is not None:
        if not p.can_access_company(company_id):
            raise Forbidden("You cannot manage hierarchy outside your authorized companies")
        if db.get(Company, company_id) is None:
            raise NotFound("Company")
        return company_id
    if p.employee and getattr(p.employee, "company_id", None):
        return p.employee.company_id
    if cids:
        return next(iter(sorted(cids)))
    first = db.scalar(select(Company.id).order_by(Company.id).limit(1))
    if first is None:
        raise AppError("COMPANY_REQUIRED", "Create a company first before setting up organization hierarchy", 422)
    return first


def _guard_position_role(db: Session, p: Principal, role_code: str) -> Role:
    if role_code not in ALLOWED_ROLES:
        raise AppError(
            "INVALID_ROLE",
            "Position role must be one of: CEO, Manager/COO, Department Head, SubHead, or Employee",
            422,
        )
    role = db.scalar(select(Role).where(Role.code == role_code))
    if role is None:
        raise AppError("INVALID_ROLE", "Selected role was not found", 422)
    # Founder (120) and Admin (110) can manage all slots; CEO (90) can create COO/Manager and below;
    # COO/Manager (70) can create Department Head, SubHead, Employee slots below their rank.
    if role.rank >= p.rank and "admin" not in p.roles and "owner" not in p.roles:
        raise Forbidden("You cannot configure a hierarchy position at or above your own rank")
    return role


def _ensure_no_cycle(db: Session, pos_id: int, new_parent_id: int | None) -> None:
    cur_id = new_parent_id
    seen: set[int] = {pos_id}
    while cur_id is not None:
        if cur_id in seen:
            raise AppError("HIERARCHY_CYCLE", "This parent change would create a circular reporting loop", 409)
        seen.add(cur_id)
        parent = db.get(OrgPosition, cur_id)
        cur_id = parent.parent_position_id if parent else None


def position_dict(
    db: Session,
    pos: OrgPosition,
    *,
    dept_names: dict[int, str] | None = None,
    emps: dict[int, Employee] | None = None,
    invites_by_pos: dict[int, RoleInvite] | None = None,
) -> dict:
    dept_name = (
        dept_names.get(pos.department_id)
        if dept_names is not None and pos.department_id
        else (db.get(Department, pos.department_id).name if pos.department_id and db.get(Department, pos.department_id) else None)
    )
    rep_emp = (
        emps.get(pos.reports_to_employee_id)
        if emps is not None and pos.reports_to_employee_id
        else (db.get(Employee, pos.reports_to_employee_id) if pos.reports_to_employee_id else None)
    )
    ass_emp = (
        emps.get(pos.assigned_employee_id)
        if emps is not None and pos.assigned_employee_id
        else (db.get(Employee, pos.assigned_employee_id) if pos.assigned_employee_id else None)
    )
    inv = invites_by_pos.get(pos.id) if invites_by_pos is not None else db.scalar(select(RoleInvite).where(RoleInvite.position_id == pos.id).limit(1))
    return {
        "id": pos.id,
        "company_id": pos.company_id,
        "title": pos.title,
        "role_code": pos.role_code,
        "department_id": pos.department_id,
        "department_name": dept_name,
        "parent_position_id": pos.parent_position_id,
        "reports_to_employee_id": pos.reports_to_employee_id,
        "reports_to_employee": (
            {"id": rep_emp.id, "full_name": rep_emp.full_name, "job_title": rep_emp.job_title} if rep_emp else None
        ),
        "assigned_employee_id": pos.assigned_employee_id,
        "assigned_employee": (
            {"id": ass_emp.id, "full_name": ass_emp.full_name, "job_title": ass_emp.job_title} if ass_emp else None
        ),
        "invite": (
            {"id": inv.id, "email": inv.email, "claimed": inv.claimed_at is not None} if inv else None
        ),
        "sort_order": pos.sort_order,
    }


def list_positions(db: Session, p: Principal, company_id: int | None = None) -> list[dict]:
    cids = p.company_ids()
    q = select(OrgPosition).order_by(OrgPosition.sort_order, OrgPosition.id)
    if company_id is not None:
        if not p.can_access_company(company_id):
            raise Forbidden("You cannot view hierarchy outside your authorized companies")
        q = q.where(OrgPosition.company_id == company_id)
    elif cids is not None:
        if not cids:
            return []
        q = q.where(OrgPosition.company_id.in_(cids))

    rows = list(db.scalars(q))
    if not rows:
        return []
    dept_ids = {r.department_id for r in rows if r.department_id}
    emp_ids = {
        eid
        for r in rows
        for eid in (r.reports_to_employee_id, r.assigned_employee_id)
        if eid is not None
    }
    pos_ids = [r.id for r in rows]
    dept_names = {d.id: d.name for d in db.scalars(select(Department).where(Department.id.in_(dept_ids)))} if dept_ids else {}
    emps = {e.id: e for e in db.scalars(select(Employee).where(Employee.id.in_(emp_ids)))} if emp_ids else {}
    invs = {
        inv.position_id: inv
        for inv in db.scalars(select(RoleInvite).where(RoleInvite.position_id.in_(pos_ids)).order_by(RoleInvite.id.desc()))
        if inv.position_id
    }
    return [position_dict(db, r, dept_names=dept_names, emps=emps, invites_by_pos=invs) for r in rows]


def create_position(db: Session, p: Principal, d: dict, request: Request) -> OrgPosition:
    cid = _resolve_company_id(db, p, d.get("company_id"))
    role = _guard_position_role(db, p, d["role_code"])

    dept_id = d.get("department_id")
    if dept_id is not None:
        dept = db.get(Department, dept_id)
        if dept is None or not dept.is_active:
            raise AppError("INVALID_DEPARTMENT", "Selected department not found or inactive", 422)
        if dept.company_id is not None and dept.company_id != cid:
            raise Forbidden("The selected department does not belong to this company")

    parent_pos_id = d.get("parent_position_id")
    if parent_pos_id is not None:
        parent = db.get(OrgPosition, parent_pos_id)
        if parent is None:
            raise NotFound("Parent position")
        if parent.company_id != cid:
            raise Forbidden("Parent position must belong to the same company")

    reports_to_emp_id = d.get("reports_to_employee_id")
    if reports_to_emp_id is not None:
        from app.modules.org.models import employee_company_ids

        boss = db.get(Employee, reports_to_emp_id)
        if boss is None or boss.status == "inactive":
            raise AppError("INVALID_MANAGER", "Manager must be an active employee", 422)
        boss_cids = employee_company_ids(db, boss)
        if boss_cids is not None and cid not in boss_cids:
            raise Forbidden("Manager does not belong to this company")

    assigned_emp_id = d.get("assigned_employee_id")
    if assigned_emp_id is not None:
        from app.modules.org.models import employee_company_ids

        emp = db.get(Employee, assigned_emp_id)
        if emp is None or emp.status == "inactive":
            raise AppError("INVALID_EMPLOYEE", "Assigned employee must be active", 422)
        emp_cids = employee_company_ids(db, emp)
        if emp_cids is not None and cid not in emp_cids:
            raise Forbidden("Assigned employee does not belong to this company")

    pos = OrgPosition(
        company_id=cid,
        title=d["title"].strip(),
        role_code=role.code,
        department_id=dept_id,
        parent_position_id=parent_pos_id,
        reports_to_employee_id=reports_to_emp_id,
        assigned_employee_id=assigned_emp_id,
        sort_order=d.get("sort_order", 0),
        created_by=p.user.id,
    )
    db.add(pos)
    db.flush()

    if assigned_emp_id is not None:
        sync_assigned_position(db, pos, assigned_emp_id, p.user.id, request)

    audit.log(
        db,
        p.user.id,
        "ORG_POSITION_CREATED",
        "org_position",
        pos.id,
        after={"title": pos.title, "role_code": pos.role_code, "company_id": cid, "parent_position_id": parent_pos_id},
        request=request,
    )
    return pos


def update_position(db: Session, p: Principal, pos_id: int, d: dict, request: Request) -> OrgPosition:
    pos = db.get(OrgPosition, pos_id)
    if pos is None:
        raise NotFound("Hierarchy position")
    if not p.can_access_company(pos.company_id):
        raise Forbidden("You cannot manage hierarchy outside your authorized companies")
    _guard_position_role(db, p, d.get("role_code", pos.role_code))

    if "department_id" in d and d["department_id"] is not None:
        dept = db.get(Department, d["department_id"])
        if dept is None or not dept.is_active:
            raise AppError("INVALID_DEPARTMENT", "Selected department not found or inactive", 422)
        if dept.company_id is not None and dept.company_id != pos.company_id:
            raise Forbidden("The selected department does not belong to this company")

    if "parent_position_id" in d:
        new_parent = d["parent_position_id"]
        if new_parent is not None:
            parent = db.get(OrgPosition, new_parent)
            if parent is None:
                raise NotFound("Parent position")
            if parent.company_id != pos.company_id:
                raise Forbidden("Parent position must belong to the same company")
            _ensure_no_cycle(db, pos.id, new_parent)

    if "reports_to_employee_id" in d and d["reports_to_employee_id"] is not None:
        from app.modules.org.models import employee_company_ids

        boss = db.get(Employee, d["reports_to_employee_id"])
        if boss is None or boss.status == "inactive":
            raise AppError("INVALID_MANAGER", "Manager must be an active employee", 422)
        boss_cids = employee_company_ids(db, boss)
        if boss_cids is not None and pos.company_id not in boss_cids:
            raise Forbidden("Manager does not belong to this company")

    for k in ("title", "role_code", "department_id", "parent_position_id", "reports_to_employee_id", "assigned_employee_id", "sort_order"):
        if k in d:
            val = d[k].strip() if k == "title" and isinstance(d[k], str) else d[k]
            setattr(pos, k, val)
    db.flush()

    if pos.assigned_employee_id is not None:
        sync_assigned_position(db, pos, pos.assigned_employee_id, p.user.id, request)

    audit.log(db, p.user.id, "ORG_POSITION_UPDATED", "org_position", pos.id, after=d, request=request)
    return pos


def delete_position(db: Session, p: Principal, pos_id: int, request: Request) -> None:
    pos = db.get(OrgPosition, pos_id)
    if pos is None:
        raise NotFound("Hierarchy position")
    if not p.can_access_company(pos.company_id):
        raise Forbidden("You cannot manage hierarchy outside your authorized companies")
    _guard_position_role(db, p, pos.role_code)

    # Re-parent direct child positions smoothly to this slot's parent so tree stays intact
    children = db.scalars(select(OrgPosition).where(OrgPosition.parent_position_id == pos.id)).all()
    for ch in children:
        ch.parent_position_id = pos.parent_position_id
    # Detach any pending invites cleanly
    for inv in db.scalars(select(RoleInvite).where(RoleInvite.position_id == pos.id)):
        inv.position_id = None
    db.flush()
    audit.log(db, p.user.id, "ORG_POSITION_DELETED", "org_position", pos.id, before={"title": pos.title}, request=request)
    db.delete(pos)


def resolve_boss_employee_id(db: Session, pos: OrgPosition, *, exclude_emp_id: int | None = None) -> int | None:
    """Walk up a position's parent chain until an active assigned employee or explicit reports_to_employee_id is found."""
    if pos.reports_to_employee_id and pos.reports_to_employee_id != exclude_emp_id:
        return pos.reports_to_employee_id
    visited: set[int] = {pos.id}
    cur_id = pos.parent_position_id
    while cur_id is not None and cur_id not in visited:
        visited.add(cur_id)
        parent = db.get(OrgPosition, cur_id)
        if parent is None:
            break
        if parent.assigned_employee_id and parent.assigned_employee_id != exclude_emp_id:
            return parent.assigned_employee_id
        if parent.reports_to_employee_id and parent.reports_to_employee_id != exclude_emp_id:
            return parent.reports_to_employee_id
        cur_id = parent.parent_position_id
    return None


def sync_assigned_position(
    db: Session,
    pos: OrgPosition,
    emp_id: int,
    actor_user_id: int,
    request: Request | None,
) -> None:
    """Wire this position's employee to their resolved manager AND re-wire any child slots that already joined."""
    from app.modules.org.service import set_manager

    class _Actor:
        rank = 10_000

        def __init__(self, uid: int):
            self.user = type("U", (), {"id": uid})

    actor = _Actor(actor_user_id)
    boss_id = resolve_boss_employee_id(db, pos, exclude_emp_id=emp_id)
    if boss_id is not None:
        set_manager(db, actor, emp_id, boss_id, request, audit_it=False)  # type: ignore[arg-type]

    # If sub-positions under this position already had employees sign up earlier, attach them underneath `emp_id`!
    children = db.scalars(select(OrgPosition).where(OrgPosition.parent_position_id == pos.id)).all()
    for ch in children:
        if ch.assigned_employee_id and ch.assigned_employee_id != emp_id:
            set_manager(db, actor, ch.assigned_employee_id, emp_id, request, audit_it=False)  # type: ignore[arg-type]
