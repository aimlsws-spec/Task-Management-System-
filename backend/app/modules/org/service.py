from datetime import date

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import AppError, Conflict, Forbidden, NotFound
from app.core.security import hash_password, validate_password_policy
from app.modules.audit import service as audit
from app.modules.auth.models import User
from app.modules.auth.service import revoke_all_sessions
from app.modules.notifications import direct
from app.modules.org import codes
from app.modules.org.models import (
    Company,
    Department,
    DepartmentCompany,
    DepartmentHead,
    Employee,
    EmployeeCompany,
    ReportingRelationship,
    department_company_ids,
    employee_company_ids,
)
from app.modules.rbac.models import Role, UserRole
from app.modules.rbac.policy import Principal, subtree_ids, user_max_rank

PENDING = "pending_setup"  # signed up but has not yet chosen department + designation
DEFAULT_MANAGER_ROLE = "manager"  # seed role code that receives people whose department has no head


def default_manager_id(db: Session, dept: Department, exclude_employee_id: int | None = None) -> int | None:
    """Who a person in `dept` reports to: the department head, else COO/CEO/Manager of that company."""
    head = dept.head_employee_id
    if head and head != exclude_employee_id:
        h = db.get(Employee, head)
        if h is not None and h.status != "inactive":
            return head

    cid = getattr(dept, "company_id", None)
    from app.modules.org.models import EmployeeCompany
    # In order of reporting line: Manager/COO -> CEO -> Owner/Founder
    for role_code in ("manager", "ceo", "owner"):
        q = (
            select(Employee.id)
            .join(UserRole, UserRole.user_id == Employee.user_id)
            .join(Role, Role.id == UserRole.role_id)
            .where(
                Role.code == role_code,
                Employee.status != "inactive",
                Employee.id != (exclude_employee_id or 0),
            )
        )
        if cid:
            emp_ids_in_co = select(EmployeeCompany.employee_id).where(EmployeeCompany.company_id == cid)
            q = q.where((Employee.company_id == cid) | (Employee.id.in_(emp_ids_in_co)))
        manager_id = db.scalar(q.order_by(Employee.id).limit(1))
        if manager_id:
            return manager_id

    return None


# ---------- departments ----------


def create_department(db: Session, p: Principal, name: str, code: str, parent_id: int | None, request: Request, company_id: int = 1) -> Department:
    if not p.can_access_company(company_id):
        raise Forbidden("You cannot manage departments for this company")
    if db.scalar(select(Department.id).where((Department.name == name) | (Department.code == code))):
        raise Conflict("DEPARTMENT_EXISTS", "A department with this name or code already exists")
    if parent_id is not None and db.get(Department, parent_id) is None:
        raise AppError("INVALID_PARENT", "Parent department not found", 422)
    d = Department(name=name, code=code.upper(), parent_id=parent_id, company_id=company_id)
    db.add(d)
    db.flush()
    audit.log(db, p.user.id, "DEPARTMENT_CREATED", "department", d.id, after={"name": name, "code": d.code, "company_id": company_id}, request=request)
    return d


def set_department_qa(db: Session, p: Principal, dept: Department, qa_employee_id: int | None, request: Request) -> None:
    if not p.can_access_company(getattr(dept, "company_id", 1)):
        raise Forbidden("You cannot manage departments for this company")
    if qa_employee_id is not None:
        emp = db.get(Employee, qa_employee_id)
        if emp is None or emp.status == "inactive":
            raise AppError("INVALID_EMPLOYEE", "Choose an active employee", 422)
    before = dept.qa_employee_id
    dept.qa_employee_id = qa_employee_id
    db.flush()
    audit.log(db, p.user.id, "DEPARTMENT_QA_SET", "department", dept.id,
              before={"qa_employee_id": before}, after={"qa_employee_id": qa_employee_id}, request=request)  # fmt: skip


def set_department_head(db: Session, p: Principal, dept: Department, head_employee_id: int | None, request: Request, regroup: bool = False) -> int:
    if not p.can_access_company(getattr(dept, "company_id", 1)):
        raise Forbidden("You cannot manage departments for this company")
    """Sets the head. With regroup=True, members of the department are moved under the new head. Returns #moved."""
    if head_employee_id is not None:
        emp = db.get(Employee, head_employee_id)
        if emp is None or emp.status == "inactive":
            raise AppError("INVALID_HEAD", "Head must be an active employee", 422)
    before = dept.head_employee_id
    dept.head_employee_id = head_employee_id
    db.flush()
    _sync_head_roles(db, p, dept, before, head_employee_id)
    audit.log(db, p.user.id, "DEPARTMENT_HEAD_CHANGED", "department", dept.id,
              before={"head_employee_id": before}, after={"head_employee_id": head_employee_id}, request=request)  # fmt: skip
    if regroup and head_employee_id:
        from app.modules.org.admin_service import regroup_department_under_head

        return regroup_department_under_head(db, p, dept, request)
    return 0


HEAD_ROLE = "department_head"
SUB_HEAD_ROLE = "sub_head"


def set_department_sub_head(db: Session, p: Principal, dept: Department, sub_head_employee_id: int | None, request: Request) -> None:
    if not p.can_access_company(getattr(dept, "company_id", 1)):
        raise Forbidden("You cannot manage departments for this company")
    if sub_head_employee_id is not None:
        emp = db.get(Employee, sub_head_employee_id)
        if emp is None or emp.status == "inactive":
            raise AppError("INVALID_SUB_HEAD", "Sub-head must be an active employee", 422)
    before = dept.sub_head_employee_id
    dept.sub_head_employee_id = sub_head_employee_id
    db.flush()
    _sync_sub_head_roles(db, p, dept, before, sub_head_employee_id)
    audit.log(db, p.user.id, "DEPARTMENT_SUB_HEAD_CHANGED", "department", dept.id,
              before={"sub_head_employee_id": before}, after={"sub_head_employee_id": sub_head_employee_id}, request=request)


def _sync_sub_head_roles(db: Session, p: Principal, dept: Department, old_id: int | None, new_id: int | None) -> None:
    role = db.scalar(select(Role).where(Role.code == SUB_HEAD_ROLE))
    if role is None or old_id == new_id:
        return
    if new_id is not None:
        user_id = db.get(Employee, new_id).user_id
        has = db.scalar(select(UserRole.user_id).where(UserRole.user_id == user_id, UserRole.role_id == role.id))
        if user_max_rank(db, user_id) < role.rank and not has:
            db.add(UserRole(user_id=user_id, role_id=role.id, granted_by=p.user.id))
            db.flush()
            revoke_all_sessions(db, db.get(User, user_id))
    if old_id is not None and not db.scalar(select(Department.id).where(Department.sub_head_employee_id == old_id, Department.id != dept.id)):
        user_id = db.get(Employee, old_id).user_id
        removed = db.query(UserRole).filter(UserRole.user_id == user_id, UserRole.role_id == role.id).delete()
        if removed:
            if not db.scalar(select(UserRole.user_id).where(UserRole.user_id == user_id)):
                employee = db.scalar(select(Role).where(Role.code == "employee"))
                if employee:
                    db.add(UserRole(user_id=user_id, role_id=employee.id, granted_by=p.user.id))
            db.flush()
            revoke_all_sessions(db, db.get(User, user_id))


def _sync_head_roles(db: Session, p: Principal, dept: Department, old_id: int | None, new_id: int | None) -> None:
    """Naming a head gives them the Department Head role (so the hierarchy works); the person they replace loses it
    unless they still head another department. Higher roles (Manager, CEO, ...) are never touched or downgraded."""
    role = db.scalar(select(Role).where(Role.code == HEAD_ROLE))
    if role is None or old_id == new_id:
        return
    if new_id is not None:
        user_id = db.get(Employee, new_id).user_id
        has = db.scalar(select(UserRole.user_id).where(UserRole.user_id == user_id, UserRole.role_id == role.id))
        if user_max_rank(db, user_id) < role.rank and not has:
            db.add(UserRole(user_id=user_id, role_id=role.id, granted_by=p.user.id))
            db.flush()
            revoke_all_sessions(db, db.get(User, user_id))  # sign in again to get the head's permissions
    if new_id is not None:
        new_emp = db.get(Employee, new_id)
        direct.head_named(db, db.get(User, new_emp.user_id).email, new_emp.user_id, dept.name)
    if old_id is not None and not db.scalar(select(Department.id).where(Department.head_employee_id == old_id, Department.id != dept.id)):
        user_id = db.get(Employee, old_id).user_id
        removed = db.query(UserRole).filter(UserRole.user_id == user_id, UserRole.role_id == role.id).delete()
        if removed:
            if not db.scalar(select(UserRole.user_id).where(UserRole.user_id == user_id)):
                employee = db.scalar(select(Role).where(Role.code == "employee"))
                db.add(UserRole(user_id=user_id, role_id=employee.id, granted_by=p.user.id))
            db.flush()
            revoke_all_sessions(db, db.get(User, user_id))


# ---------- employees ----------


def current_manager_id(db: Session, employee_id: int) -> int | None:
    return db.scalar(
        select(ReportingRelationship.reports_to_id).where(
            ReportingRelationship.employee_id == employee_id,
            ReportingRelationship.relation_type == "primary",
            ReportingRelationship.effective_to.is_(None),
        )
    )


def _is_top_leadership_emp(db: Session, emp: Employee | None) -> bool:
    """True when the employee holds Founder (owner) or CEO role — top-level leadership with no head above them."""
    if emp is None or not emp.user_id:
        return False
    return bool(set(role_codes(db, emp.user_id)) & {"owner", "ceo"})


def mediator_ids_between(db: Session, assigner_emp: Employee | None, target: Employee) -> list[int]:
    """Return active reporting-chain employee IDs sitting between `target` and `assigner_emp`
    (or top-level leadership when `assigner_emp` is None or holds Founder/CEO).
    Stops cleanly at `assigner_emp`, top-level leadership (`owner`/`ceo`), inactive/missing nodes, or cycles."""
    assigner_is_leadership = assigner_emp is None or _is_top_leadership_emp(db, assigner_emp)
    mediators: list[int] = []
    seen = {target.id}
    cur_id = target.id
    reached_assigner = False
    for _ in range(20):
        mgr_id = current_manager_id(db, cur_id)
        if mgr_id is None or mgr_id in seen:
            break
        if assigner_emp is not None and mgr_id == assigner_emp.id:
            reached_assigner = True
            break
        mgr = db.get(Employee, mgr_id)
        if mgr is None or mgr.status == "inactive":
            break
        if _is_top_leadership_emp(db, mgr):
            break
        mediators.append(mgr_id)
        seen.add(mgr_id)
        cur_id = mgr_id
    if not assigner_is_leadership and not reached_assigner:
        # Assigner does not sit above `target` in the chain (e.g. peer Head/SubHead/CEO assignment).
        return []
    return mediators


def employee_has_head(db: Session, e: Employee, assigner_emp: Employee | None = None) -> bool:
    """True when at least one intermediate mediator sits between `assigner_emp` (or leadership) and `e`."""
    return bool(mediator_ids_between(db, assigner_emp, e))


def role_codes(db: Session, user_id: int) -> list[str]:
    return sorted(db.scalars(select(Role.code).join(UserRole, UserRole.role_id == Role.id).where(UserRole.user_id == user_id)))


def employee_dict(db: Session, e: Employee, assigner_emp: Employee | None = None) -> dict:
    u = db.get(User, e.user_id)
    cids = employee_company_ids(db, e)
    comp = db.get(Company, e.company_id) if getattr(e, "company_id", None) else None
    dept = db.get(Department, e.department_id) if getattr(e, "department_id", None) else None
    from app.modules.org.models import ManagerDepartment

    sup_ids = list(db.scalars(select(ManagerDepartment.department_id).where(ManagerDepartment.employee_id == e.id)))
    return {
        "id": e.id, "user_id": e.user_id, "employee_code": e.employee_code, "full_name": e.full_name,
        "email": u.email if u else None, "phone": e.phone, "job_title": e.job_title, "department_id": e.department_id,
        "department_name": dept.name if dept else None,
        "supervised_department_ids": sup_ids,
        "company_id": getattr(e, "company_id", 1),
        "company_name": comp.name if comp else None,
        "company_ids": sorted(cids) if cids is not None else [],
        "is_shared": e.company_id is None,
        "status": e.status, "is_active": u.is_active if u else False, "daily_capacity_hours": float(e.daily_capacity_hours),
        "can_receive_tasks": e.can_receive_tasks, "roles": role_codes(db, e.user_id) if u else [],
        "reports_to_id": current_manager_id(db, e.id),
        "has_head": employee_has_head(db, e, assigner_emp=assigner_emp),
        "missed_deadline_count": getattr(e, "missed_deadline_count", 0) or 0,
        "created_at": e.created_at.isoformat() + "Z" if getattr(e, "created_at", None) else None,
    }


def _role_names(db: Session, codes: list[str]) -> list[str]:
    return list(db.scalars(select(Role.name).where(Role.code.in_(codes)).order_by(Role.rank.desc())))


def _assign_roles(db: Session, p: Principal, user: User, codes: list[str]) -> None:
    roles = db.scalars(select(Role).where(Role.code.in_(codes))).all() if codes else []
    if len(roles) != len(set(codes)):
        raise AppError("UNKNOWN_ROLE", "One or more roles do not exist", 422)
    for r in roles:
        if r.rank > p.rank or (r.rank >= p.rank and "admin" not in p.roles and "owner" not in p.roles):
            raise Forbidden("You cannot grant a role at or above your own rank")
    db.query(UserRole).filter(UserRole.user_id == user.id).delete()
    for r in roles:
        db.add(UserRole(user_id=user.id, role_id=r.id, granted_by=p.user.id))
    db.flush()  # autoflush is off; make the new roles visible to reads in this request


def create_employee(db: Session, p: Principal, data: dict, request: Request) -> Employee:
    email = data["email"].strip().lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise Conflict("EMAIL_EXISTS", "A user with this email already exists")
    code = codes.check_custom(db, data["employee_code"]) if (data.get("employee_code") or "").strip() else codes.generate(db)
    dept = db.get(Department, data["department_id"])
    if dept is None or not dept.is_active:
        raise AppError("INVALID_DEPARTMENT", "Department not found or inactive", 422)
    validate_password_policy(data["temp_password"])
    emp_company_id = data.get("company_id") or getattr(dept, "company_id", 1) or 1
    p_cids = p.company_ids()
    if p_cids is not None and emp_company_id not in p_cids:
        raise Forbidden("You cannot create employees for companies outside your authorized scope")
    if not any(r in p.roles for r in ("owner", "admin", "ceo")):
        restricted = p.managed_department_ids()
        if restricted is not None and dept.id not in restricted:
            raise Forbidden("You can only create employees inside departments under your supervision")
    sup_ids = None
    if data.get("supervised_department_ids") is not None and "manager" in (data.get("role_codes") or []):
        from app.modules.org import invites as _invites

        sup_ids = _invites._validate_supervised_depts(db, data["supervised_department_ids"], emp_company_id)
    user = User(email=email, password_hash=hash_password(data["temp_password"]), must_change_password=True)
    db.add(user)
    db.flush()
    emp = Employee(
        user_id=user.id, employee_code=code, full_name=data["full_name"], phone=data.get("phone"),
        job_title=data.get("job_title"), department_id=dept.id, joined_on=data.get("joined_on") or date.today(),
        company_id=emp_company_id,
    )  # fmt: skip
    db.add(emp)
    db.flush()
    _assign_roles(db, p, user, data.get("role_codes") or ["employee"])
    if sup_ids is not None:
        from app.modules.org import invites as _invites

        _invites.sync_manager_departments(db, emp.id, sup_ids)
    if data.get("reports_to_id") is not None:
        set_manager(db, p, emp.id, data["reports_to_id"], request, audit_it=False)
    names = list(db.scalars(select(Role.name).join(UserRole, UserRole.role_id == Role.id).where(UserRole.user_id == user.id)))
    direct.added_by_admin(db, email, user.id, emp.full_name, names, dept.name)
    audit.log(db, p.user.id, "EMPLOYEE_CREATED", "employee", emp.id,
              after={"email": email, "employee_code": emp.employee_code, "department_id": dept.id}, request=request)  # fmt: skip
    return emp


def guard_rank(db: Session, p: Principal, emp: Employee) -> None:
    """Nobody may modify, deactivate or re-point someone who outranks them (e.g. CEO -> Owner)."""
    if getattr(p, "employee", None) is not None and emp.id == p.employee.id:
        return
    target_rank = user_max_rank(db, emp.user_id)
    p_roles = getattr(p, "roles", [])
    p_rank = getattr(p, "rank", 120)
    if "admin" not in p_roles and "owner" not in p_roles:
        if p_rank == 70:  # Manager / COO level: can only manage employees strictly below them
            if target_rank >= p_rank:
                raise Forbidden("You can only manage employees below your rank")
        elif target_rank > p_rank:
            raise Forbidden("You cannot manage a user who outranks you")
    elif target_rank > p_rank:
        raise Forbidden("You cannot manage a user who outranks you")


def _guard_founder_admin_protected(db: Session, p: Principal, emp: Employee) -> None:
    """Protect Admin and Founder accounts from being modified or deactivated via employee management."""
    if getattr(p, "employee", None) is not None and emp.id == p.employee.id:
        return
    if set(role_codes(db, emp.user_id)) & {"owner", "admin"}:
        raise Forbidden("Admin and Founder accounts are protected from modification or deactivation")


def update_employee(db: Session, p: Principal, emp: Employee, data: dict, request: Request) -> None:
    guard_rank(db, p, emp)
    _guard_founder_admin_protected(db, p, emp)
    p_cids = p.company_ids()
    if p_cids is not None:
        emp_cids = employee_company_ids(db, emp)
        if emp_cids is None or not any(cid in p_cids for cid in emp_cids):
            raise Forbidden("You cannot manage employees outside your authorized companies")
    before = {k: getattr(emp, k) for k in data if k not in ("role_codes", "supervised_department_ids")}
    if not any(r in p.roles for r in ("owner", "admin", "ceo")):
        restricted = p.managed_department_ids()
        if restricted is not None:
            if emp.department_id not in restricted:
                raise Forbidden("You can only manage employees inside departments under your supervision")
            if "department_id" in data and data["department_id"] not in restricted:
                raise Forbidden("You cannot move employees outside departments under your supervision")
    if "department_id" in data:
        dept = db.get(Department, data["department_id"])
        if dept is None or not dept.is_active:
            raise AppError("INVALID_DEPARTMENT", "Department not found or inactive", 422)
    dept_changed = "department_id" in data and data["department_id"] != emp.department_id
    if dept_changed and db.scalar(select(Department.id).where(Department.head_employee_id == emp.id)):
        raise Conflict("IS_DEPARTMENT_HEAD", "This person heads a department. Change the department head first.")
    for k, v in data.items():
        if k not in ("role_codes", "supervised_department_ids"):
            setattr(emp, k, v)
    if "supervised_department_ids" in data and data["supervised_department_ids"] is not None:
        if not any(r in p.roles for r in ("owner", "admin", "ceo")):
            raise Forbidden("Only Founder, CEO, or Admin can change supervised departments")
        from app.modules.org import invites as _invites

        clean_sup = _invites._validate_supervised_depts(db, data["supervised_department_ids"], getattr(emp, "company_id", 1) or 1)
        _invites.sync_manager_departments(db, emp.id, clean_sup)
    if dept_changed:
        new_dept = db.get(Department, emp.department_id)
        if emp.status == PENDING and not new_dept.is_system:
            emp.status = "active"
        # keep people grouped under the right head: department head, else the Manager
        set_manager(db, p, emp.id, default_manager_id(db, new_dept, emp.id), request, audit_it=False)
    if data.get("role_codes") is not None:
        old_roles = set(role_codes(db, emp.user_id))
        _assign_roles(db, p, db.get(User, emp.user_id), data["role_codes"])
        if set(data["role_codes"]) != old_roles:
            direct.role_changed(db, db.get(User, emp.user_id).email, emp.user_id, _role_names(db, data["role_codes"]))
        revoke_all_sessions(db, db.get(User, emp.user_id))  # permissions changed -> re-login
    audit.log(db, p.user.id, "EMPLOYEE_UPDATED", "employee", emp.id,
              before={k: str(v) for k, v in before.items()}, after={k: str(v) for k, v in data.items()}, request=request)  # fmt: skip


def deactivate_employee(db: Session, p: Principal, emp: Employee, request: Request) -> dict:
    guard_rank(db, p, emp)
    p_cids = p.company_ids()
    if p_cids is not None:
        emp_cids = employee_company_ids(db, emp)
        if emp_cids is None or not any(cid in p_cids for cid in emp_cids):
            raise Forbidden("You cannot manage employees outside your authorized companies")
    if p.employee is not None and p.employee.id == emp.id:
        raise AppError("CANNOT_DEACTIVATE_SELF", "You cannot deactivate yourself", 409)
    _guard_founder_admin_protected(db, p, emp)
    user = db.get(User, emp.user_id)
    user.is_active = False
    emp.status, emp.left_on = "inactive", date.today()
    revoke_all_sessions(db, user)
    heads = list(db.scalars(select(Department.id).where(Department.head_employee_id == emp.id)))
    reports = list(
        db.scalars(
            select(ReportingRelationship.employee_id).where(
                ReportingRelationship.reports_to_id == emp.id, ReportingRelationship.effective_to.is_(None)
            )
        )
    )
    audit.log(db, p.user.id, "EMPLOYEE_DEACTIVATED", "employee", emp.id, request=request)
    # `orphaned_tasks` is filled in Phase 3 when tasks exist; heads/reports need re-pointing by an admin now.
    return {"orphaned_tasks": [], "heads_departments": heads, "direct_reports": reports}


def reactivate_employee(db: Session, p: Principal, emp: Employee, request: Request) -> None:
    guard_rank(db, p, emp)
    _guard_founder_admin_protected(db, p, emp)
    p_cids = p.company_ids()
    if p_cids is not None:
        emp_cids = employee_company_ids(db, emp)
        if emp_cids is None or not any(cid in p_cids for cid in emp_cids):
            raise Forbidden("You cannot manage employees outside your authorized companies")
    user = db.get(User, emp.user_id)
    user.is_active = True
    emp.status, emp.left_on = "active", None
    audit.log(db, p.user.id, "EMPLOYEE_REACTIVATED", "employee", emp.id, request=request)


# ---------- hierarchy ----------


def set_manager(db: Session, p: Principal, employee_id: int, reports_to_id: int | None, request: Request, audit_it: bool = True) -> None:
    emp = db.get(Employee, employee_id)
    if emp is None:
        raise NotFound("Employee")
    guard_rank(db, p, emp)
    p_cids = p.company_ids() if hasattr(p, "company_ids") else None
    if p_cids is not None:
        emp_cids = employee_company_ids(db, emp)
        if emp_cids is None or not any(cid in p_cids for cid in emp_cids):
            raise Forbidden("You cannot manage employee hierarchy outside your authorized companies")
    if reports_to_id is not None:
        boss = db.get(Employee, reports_to_id)
        if boss is None or boss.status == "inactive":
            raise AppError("INVALID_MANAGER", "Manager must be an active employee", 422)
        if p_cids is not None:
            boss_cids = employee_company_ids(db, boss)
            if boss_cids is None or not any(cid in p_cids for cid in boss_cids):
                raise Forbidden("Manager must belong to your authorized companies")
        if reports_to_id == employee_id or reports_to_id in subtree_ids(db, employee_id):
            raise AppError("HIERARCHY_CYCLE", "This change would create a reporting cycle", 409)
    old = current_manager_id(db, employee_id)
    if old == reports_to_id:
        return
    now = clock.utcnow()
    if old is not None:
        row = db.scalar(
            select(ReportingRelationship).where(
                ReportingRelationship.employee_id == employee_id,
                ReportingRelationship.relation_type == "primary",
                ReportingRelationship.effective_to.is_(None),
            )
        )
        if row:
            row.effective_to = now
            db.flush()  # free the unique "one active" slot before inserting the new row
    if reports_to_id is not None:
        db.add(ReportingRelationship(employee_id=employee_id, reports_to_id=reports_to_id, effective_from=now, created_by=p.user.id))
    db.flush()
    if audit_it:
        audit.log(db, p.user.id, "REPORTING_LINE_CHANGED", "employee", employee_id,
                  before={"reports_to_id": old}, after={"reports_to_id": reports_to_id}, request=request)  # fmt: skip


def set_department_leaders(
    db: Session, p: Principal, dept: Department, head_ids: list[int], sub_head_ids: list[int], request: Request
) -> None:
    dept_cids = department_company_ids(db, dept)
    if dept_cids is not None and not any(p.can_access_company(cid) for cid in dept_cids):
        raise Forbidden("You cannot manage departments outside your authorized companies")

    all_emp_ids = set(head_ids) | set(sub_head_ids)
    for eid in all_emp_ids:
        emp = db.get(Employee, eid)
        if emp is None or emp.status == "inactive":
            raise AppError("INVALID_EMPLOYEE", f"Employee {eid} must be an active employee", 422)

    existing = db.scalars(select(DepartmentHead).where(DepartmentHead.department_id == dept.id)).all()
    existing_map = {(dh.employee_id, dh.role): dh for dh in existing}

    target = set()
    for h in head_ids:
        target.add((h, "head"))
    for s in sub_head_ids:
        target.add((s, "sub_head"))

    for key, dh in existing_map.items():
        if key not in target:
            db.delete(dh)

    for key in target:
        if key not in existing_map:
            db.add(DepartmentHead(department_id=dept.id, employee_id=key[0], role=key[1]))

    dept.head_employee_id = head_ids[0] if head_ids else None
    dept.sub_head_employee_id = sub_head_ids[0] if sub_head_ids else None
    db.flush()

    head_role = db.scalar(select(Role).where(Role.code == HEAD_ROLE))
    sub_role = db.scalar(select(Role).where(Role.code == SUB_HEAD_ROLE))
    for h in head_ids:
        emp = db.get(Employee, h)
        if emp and head_role and not db.scalar(select(UserRole.user_id).where(UserRole.user_id == emp.user_id, UserRole.role_id == head_role.id)):
            db.add(UserRole(user_id=emp.user_id, role_id=head_role.id, granted_by=p.user.id))
    for s in sub_head_ids:
        emp = db.get(Employee, s)
        if emp and sub_role and not db.scalar(select(UserRole.user_id).where(UserRole.user_id == emp.user_id, UserRole.role_id == sub_role.id)):
            db.add(UserRole(user_id=emp.user_id, role_id=sub_role.id, granted_by=p.user.id))
    db.flush()

    audit.log(db, p.user.id, "DEPARTMENT_LEADERS_UPDATED", "department", dept.id,
              after={"heads": head_ids, "sub_heads": sub_head_ids}, request=request)


def set_department_companies(db: Session, p: Principal, dept: Department, company_ids: list[int], request: Request) -> None:
    if not p.has("department.manage"):
        raise Forbidden("Permission denied")
    db.query(DepartmentCompany).filter(DepartmentCompany.department_id == dept.id).delete()
    if not company_ids:
        dept.company_id = None
    else:
        dept.company_id = company_ids[0]
        for cid in set(company_ids):
            db.add(DepartmentCompany(department_id=dept.id, company_id=cid))
    db.flush()
    audit.log(db, p.user.id, "DEPARTMENT_COMPANIES_UPDATED", "department", dept.id,
              after={"company_ids": company_ids}, request=request)


def set_employee_companies(db: Session, p: Principal, emp: Employee, company_ids: list[int], request: Request) -> None:
    guard_rank(db, p, emp)
    db.query(EmployeeCompany).filter(EmployeeCompany.employee_id == emp.id).delete()
    if not company_ids:
        emp.company_id = None
    else:
        emp.company_id = company_ids[0]
        for cid in set(company_ids):
            db.add(EmployeeCompany(employee_id=emp.id, company_id=cid))
    db.flush()
    audit.log(db, p.user.id, "EMPLOYEE_COMPANIES_UPDATED", "employee", emp.id,
              after={"company_ids": company_ids}, request=request)


def hierarchy_tree(
    db: Session,
    visible_ids: set[int] | None,
    company_id: int | None = None,
    allowed_company_ids: set[int] | None = None,
) -> list[dict]:
    q = select(Employee).where(Employee.status != "inactive")
    if visible_ids is not None:
        q = q.where(Employee.id.in_(visible_ids))

    from app.modules.org.models import EmployeeCompany
    if company_id is not None:
        emp_ids_in_co = select(EmployeeCompany.employee_id).where(EmployeeCompany.company_id == company_id)
        q = q.where((Employee.company_id == company_id) | (Employee.id.in_(emp_ids_in_co)))
    elif allowed_company_ids is not None:
        emp_ids_in_allowed = select(EmployeeCompany.employee_id).where(EmployeeCompany.company_id.in_(allowed_company_ids))
        q = q.where((Employee.company_id.in_(allowed_company_ids)) | (Employee.id.in_(emp_ids_in_allowed)))

    emps = {e.id: e for e in db.scalars(q)}
    links = {
        r.employee_id: r.reports_to_id
        for r in db.scalars(
            select(ReportingRelationship).where(
                ReportingRelationship.effective_to.is_(None), ReportingRelationship.relation_type == "primary"
            )
        )
    }
    dept_names = {d.id: d.name for d in db.scalars(select(Department))}
    user_emails = {u.id: u.email for u in db.scalars(select(User))}
    nodes = {
        i: {
            "id": i,
            "full_name": e.full_name,
            "employee_code": e.employee_code,
            "job_title": e.job_title,
            "department_id": e.department_id,
            "department_name": dept_names.get(e.department_id, ""),
            "email": user_emails.get(e.user_id, ""),
            "company_id": getattr(e, "company_id", 1),
            "reports_to_id": links.get(i),
            "roles": role_codes(db, e.user_id),
            "children": [],
        }
        for i, e in emps.items()
    }
    roots = []
    for i, node in nodes.items():
        parent = links.get(i)
        if parent in nodes:
            nodes[parent]["children"].append(node)
        else:
            roots.append(node)
    return roots


def count_employees(db: Session) -> int:
    return db.scalar(select(func.count(Employee.id))) or 0
