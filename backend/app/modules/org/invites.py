"""Admin-registered role emails (ADR 002). Whoever signs up with a registered email receives that role."""

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import AppError, Conflict, Forbidden, NotFound
from app.modules.audit import service as audit
from app.modules.auth.models import User
from app.modules.auth.service import revoke_all_sessions
from app.modules.notifications import direct
from app.modules.org.models import Company, Department, Employee, OrgPosition, RoleInvite
from app.modules.rbac.models import Role, UserRole
from app.modules.rbac.policy import Principal

MGMT_CODE = "MGMT"
# Roles whose holders belong to Management and skip the department/designation onboarding.
MANAGEMENT_ROLES = {"owner": "Founder", "ceo": "CEO", "manager": "Manager"}
# Who a newly invited management person reports to: the first active holder of one of these roles.
BOSS_ROLES = {"ceo": ["owner"], "manager": ["ceo", "owner"]}


def norm(email: str) -> str:
    return email.strip().lower()


def _validate_supervised_depts(db: Session, raw_ids: list[int] | None, cid: int) -> list[int]:
    """Validate and deduplicate department IDs that a COO/Manager will supervise for a company."""
    if not raw_ids:
        return []
    from app.modules.org.models import department_company_ids

    clean: list[int] = []
    seen: set[int] = set()
    for raw in raw_ids:
        did = int(raw)
        if did in seen:
            continue
        dept = db.get(Department, did)
        if dept is None or not dept.is_active or dept.is_system:
            raise AppError("INVALID_DEPARTMENT", f"Department {did} not found or inactive", 422)
        cids = department_company_ids(db, dept)
        if cids is not None and cid not in cids:
            raise Forbidden("One or more selected departments do not belong to this company")
        seen.add(did)
        clean.append(did)
    return clean


def sync_manager_departments(db: Session, emp_id: int, dept_ids: list[int]) -> None:
    """Replace the supervised department list (`manager_departments`) for a COO/Manager employee."""
    from app.modules.org.models import ManagerDepartment

    db.query(ManagerDepartment).filter(ManagerDepartment.employee_id == emp_id).delete()
    for did in dict.fromkeys(dept_ids):
        db.add(ManagerDepartment(employee_id=emp_id, department_id=did))
    db.flush()


def _caller_restricted_depts(p: Principal) -> set[int] | None:
    """Returns restricted department IDs for a COO/Manager with supervised departments; None for Founder/CEO/Admin."""
    if any(r in p.roles for r in ("owner", "admin", "ceo")):
        return None
    return p.managed_department_ids()


def invite_dict(db: Session, i: RoleInvite) -> dict:
    role = db.get(Role, i.role_id)
    cid = getattr(i, "company_id", 1)
    co = db.get(Company, cid) if cid else None
    dept_id = getattr(i, "department_id", None)
    dept = db.get(Department, dept_id) if dept_id else None
    pos_id = getattr(i, "position_id", None)
    pos = db.get(OrgPosition, pos_id) if pos_id else None
    rep_id = getattr(i, "reports_to_employee_id", None)
    rep = db.get(Employee, rep_id) if rep_id else None
    sup_ids = list(getattr(i, "supervised_department_ids", None) or [])
    sup_depts = []
    if sup_ids:
        by_id = {d.id: d for d in db.scalars(select(Department).where(Department.id.in_(sup_ids)))}
        sup_depts = [{"id": d.id, "name": d.name, "code": d.code} for did in sup_ids if (d := by_id.get(did))]
    return {
        "id": i.id, "email": i.email, "role_code": role.code, "role_name": role.name,
        "post_name": getattr(i, "post_name", None) or (pos.title if pos else None) or role.name,
        "company_id": cid,
        "company_name": co.name if co else None,
        "department_id": dept_id,
        "department_name": dept.name if dept else None,
        "supervised_department_ids": sup_ids,
        "supervised_departments": sup_depts,
        "position_id": pos_id,
        "position_title": pos.title if pos else None,
        "reports_to_employee_id": rep_id,
        "reports_to_name": rep.full_name if rep else None,
        "claimed": i.claimed_at is not None,
        "claimed_at": i.claimed_at.isoformat() + "Z" if i.claimed_at else None,
        "created_at": i.created_at.isoformat() + "Z",
    }  # fmt: skip


def list_invites(db: Session, p: Principal | None = None) -> list[dict]:
    q = select(RoleInvite).order_by(RoleInvite.id.desc())
    if p:
        cids = p.company_ids()
        if cids is not None:
            q = q.where(RoleInvite.company_id.in_(cids))
        if not ("admin" in p.roles or "owner" in p.roles):
            roles = set(db.scalars(select(Role.id).where(Role.rank < p.rank)))
            q = q.where(RoleInvite.role_id.in_(roles))
        restricted = _caller_restricted_depts(p)
        if restricted is not None:
            q = q.where(RoleInvite.department_id.in_(restricted))
    return [invite_dict(db, i) for i in db.scalars(q)]


def create_invite(
    db: Session,
    p: Principal,
    email: str,
    role_code: str,
    request: Request,
    company_id: int | None = None,
    department_id: int | None = None,
    post_name: str | None = None,
    position_id: int | None = None,
    reports_to_employee_id: int | None = None,
    supervised_department_ids: list[int] | None = None,
) -> RoleInvite:
    email = norm(email)
    cid = company_id or (p.employee.company_id if p.employee and getattr(p.employee, "company_id", None) else 1)

    pos = None
    if position_id is not None:
        pos = db.get(OrgPosition, position_id)
        if pos is None:
            raise NotFound("Hierarchy position")
        if pos.company_id != cid:
            if company_id is None and p.can_access_company(pos.company_id):
                cid = pos.company_id
            else:
                raise Forbidden("Selected hierarchy position does not belong to this company")
        if pos.assigned_employee_id is not None:
            raise Conflict("POSITION_OCCUPIED", "This hierarchy position is already filled by an active employee")
        existing_pos_inv = db.scalar(select(RoleInvite.id).where(RoleInvite.position_id == pos.id, RoleInvite.claimed_at.is_(None)))
        if existing_pos_inv is not None:
            raise Conflict("POSITION_INVITED", "An invitation has already been sent for this hierarchy position")
        if not role_code or role_code == "auto":
            role_code = pos.role_code
        if department_id is None and pos.department_id is not None:
            department_id = pos.department_id
        if not post_name and pos.title:
            post_name = pos.title
        if reports_to_employee_id is None and pos.reports_to_employee_id is not None:
            reports_to_employee_id = pos.reports_to_employee_id

    role = db.scalar(select(Role).where(Role.code == role_code))
    if role is None or role.code == "admin":  # Admin accounts are created only via CLI / Admin setup
        raise AppError("INVALID_ROLE", "Choose Founder, CEO, Manager, Department Head, SubHead or Employee", 422)
    if role.rank > p.rank or (role.rank >= p.rank and "admin" not in p.roles and "owner" not in p.roles):
        raise Forbidden("You cannot grant a role at or above your own rank")
    if db.scalar(select(RoleInvite.id).where(RoleInvite.email == email)):
        raise Conflict("INVITE_EXISTS", "This email already has a role registered")

    if not p.can_access_company(cid):
        raise Forbidden("You cannot create invitations for this company")

    dept = None
    if department_id:
        dept = db.get(Department, department_id)
        if dept is None or not dept.is_active:
            raise AppError("INVALID_DEPARTMENT", "Selected department not found or inactive", 422)
        if dept.company_id is not None and dept.company_id != cid:
            raise Forbidden("The selected department does not belong to this company")

    restricted_depts = _caller_restricted_depts(p)
    if restricted_depts is not None:
        if not dept or dept.id not in restricted_depts:
            raise Forbidden("You can only send invitations for departments under your supervision")

    clean_supervised: list[int] | None = None
    if role.code == "manager" and supervised_department_ids is not None:
        clean_supervised = _validate_supervised_depts(db, supervised_department_ids, cid)

    if reports_to_employee_id is not None:
        from app.modules.org.models import employee_company_ids

        boss = db.get(Employee, reports_to_employee_id)
        if boss is None or boss.status == "inactive":
            raise AppError("INVALID_MANAGER", "Selected manager must be an active employee", 422)
        boss_cids = employee_company_ids(db, boss)
        if boss_cids is not None and cid not in boss_cids:
            raise Forbidden("Selected manager does not belong to this company")

    clean_post_name = post_name.strip()[:100] if post_name and post_name.strip() else None

    inv = RoleInvite(
        email=email,
        role_id=role.id,
        created_by=p.user.id,
        company_id=cid,
        department_id=dept.id if dept else None,
        position_id=pos.id if pos else None,
        reports_to_employee_id=reports_to_employee_id,
        post_name=clean_post_name,
        supervised_department_ids=clean_supervised,
    )
    db.add(inv)
    db.flush()
    user = db.scalar(select(User).where(User.email == email))
    if user is not None:  # they signed up before the Admin registered them: grant now, applies at next login
        if not db.scalar(select(UserRole.user_id).where(UserRole.user_id == user.id, UserRole.role_id == role.id)):
            db.add(UserRole(user_id=user.id, role_id=role.id, granted_by=p.user.id))
        inv.claimed_user_id, inv.claimed_at = user.id, clock.utcnow()
        if role.code == "ceo" and cid:
            from app.modules.org.models import CompanyCEO
            if not db.scalar(select(CompanyCEO.company_id).where(CompanyCEO.company_id == cid, CompanyCEO.user_id == user.id)):
                db.add(CompanyCEO(company_id=cid, user_id=user.id, granted_by_user_id=p.user.id))
        existing_emp = db.scalar(select(Employee).where(Employee.user_id == user.id))
        if existing_emp is not None and role.code == "manager" and clean_supervised:
            sync_manager_departments(db, existing_emp.id, clean_supervised)
        if existing_emp is not None and pos is not None:
            from app.modules.org.positions import sync_assigned_position

            pos.assigned_employee_id = existing_emp.id
            sync_assigned_position(db, pos, existing_emp.id, p.user.id, request)
        elif existing_emp is not None and reports_to_employee_id is not None:
            from app.modules.org.service import set_manager

            set_manager(db, p, existing_emp.id, reports_to_employee_id, request, audit_it=False)
        db.flush()
        revoke_all_sessions(db, user)

    comp = db.get(Company, cid) if cid else None
    _send_invitation(
        db,
        role,
        email,
        has_account=user is not None,
        user_id=user.id if user else None,
        company_name=comp.name if comp else None,
        dept_name=dept.name if dept else None,
        request=request,
    )
    audit.log(
        db,
        p.user.id,
        "ROLE_INVITE_CREATED",
        "role_invite",
        inv.id,
        after={
            "email": email,
            "role": role.code,
            "company_id": cid,
            "department_id": dept.id if dept else None,
            "applied_to_existing_user": user is not None,
        },
        request=request,
    )  # fmt: skip
    return inv


def _send_invitation(
    db: Session,
    role: Role,
    email: str,
    has_account: bool,
    user_id: int | None,
    company_name: str | None = None,
    dept_name: str | None = None,
    request: Request | None = None,
) -> None:
    direct.invitation(
        db,
        role.name,
        email,
        has_account,
        user_id,
        company_name=company_name,
        dept_name=dept_name,
        request=request,
    )


def resend_invite(db: Session, p: Principal, invite_id: int, request: Request) -> RoleInvite:
    """Send the invitation again (it may have landed in spam). Only while the person has not signed up."""
    inv = db.get(RoleInvite, invite_id)
    if inv is None:
        raise NotFound("Role email")
    role = db.get(Role, inv.role_id)
    if role and role.rank >= p.rank and "admin" not in p.roles and "owner" not in p.roles:
        raise Forbidden("You cannot manage an invitation for a role at or above your own rank")
    if getattr(inv, "company_id", None) and not p.can_access_company(inv.company_id):
        raise Forbidden("You cannot manage invitations for this company")
    restricted = _caller_restricted_depts(p)
    if restricted is not None and getattr(inv, "department_id", None) not in restricted:
        raise Forbidden("You can only manage invitations for departments under your supervision")
    if inv.claimed_at is not None:
        raise Conflict("INVITE_CLAIMED", "This person has already signed up")
    comp = db.get(Company, inv.company_id) if getattr(inv, "company_id", None) else None
    dept = db.get(Department, inv.department_id) if getattr(inv, "department_id", None) else None
    _send_invitation(
        db,
        db.get(Role, inv.role_id),
        inv.email,
        has_account=False,
        user_id=None,
        company_name=comp.name if comp else None,
        dept_name=dept.name if dept else None,
        request=request,
    )
    audit.log(db, p.user.id, "ROLE_INVITE_RESENT", "role_invite", inv.id, after={"email": inv.email}, request=request)
    return inv


def revoke_invite(db: Session, p: Principal, invite_id: int, request: Request) -> None:
    inv = db.get(RoleInvite, invite_id)
    if inv is None:
        raise NotFound("Role email")
    role = db.get(Role, inv.role_id)
    if role and role.rank >= p.rank and "admin" not in p.roles and "owner" not in p.roles:
        raise Forbidden("You cannot manage an invitation for a role at or above your own rank")
    if getattr(inv, "company_id", None) and not p.can_access_company(inv.company_id):
        raise Forbidden("You cannot manage invitations for this company")
    restricted = _caller_restricted_depts(p)
    if restricted is not None and getattr(inv, "department_id", None) not in restricted:
        raise Forbidden("You can only manage invitations for departments under your supervision")
    if inv.claimed_at is not None:
        raise Conflict("INVITE_CLAIMED", "This email has already signed up. Change the person's role under Employees.")
    audit.log(db, p.user.id, "ROLE_INVITE_REVOKED", "role_invite", inv.id, before={"email": inv.email}, request=request)
    db.delete(inv)


def find_unclaimed(db: Session, email: str) -> RoleInvite | None:
    return db.scalar(select(RoleInvite).where(RoleInvite.email == norm(email), RoleInvite.claimed_at.is_(None)))


class _System:
    """Stand-in principal for the sign-up request, which has no logged-in user (same trick as the demo seeder)."""

    rank = 10_000

    def __init__(self, user_id: int):
        self.user = type("U", (), {"id": user_id})


def apply_at_signup(db: Session, inv: RoleInvite, user: User, emp: Employee, request: Request | None) -> None:
    """Called inside sign-up, right after the account exists: swap the default Employee role for the invited one."""
    from app.modules.org.models import DepartmentHead, EmployeeCompany
    from app.modules.org.service import default_manager_id, set_manager

    role = db.get(Role, inv.role_id)
    db.query(UserRole).filter(UserRole.user_id == user.id).delete()
    db.add(UserRole(user_id=user.id, role_id=role.id, granted_by=inv.created_by))
    inv.claimed_user_id, inv.claimed_at = user.id, clock.utcnow()
    cid = getattr(inv, "company_id", None)
    if cid:
        emp.company_id = cid
        if not db.scalar(select(EmployeeCompany.employee_id).where(EmployeeCompany.employee_id == emp.id, EmployeeCompany.company_id == cid)):
            db.add(EmployeeCompany(employee_id=emp.id, company_id=cid))
        if role.code == "ceo":
            from app.modules.org.models import CompanyCEO
            if not db.scalar(select(CompanyCEO.company_id).where(CompanyCEO.company_id == cid, CompanyCEO.user_id == user.id)):
                db.add(CompanyCEO(company_id=cid, user_id=user.id, granted_by_user_id=inv.created_by))

    if getattr(inv, "post_name", None):
        emp.job_title = inv.post_name[:100]
    elif not emp.job_title:
        emp.job_title = role.name

    dept_id = getattr(inv, "department_id", None)
    pos_id = getattr(inv, "position_id", None)
    explicit_boss_id = getattr(inv, "reports_to_employee_id", None)
    pos = db.get(OrgPosition, pos_id) if pos_id else None

    if dept_id:
        dept = db.get(Department, dept_id)
        if dept and dept.is_active:
            emp.department_id = dept.id
            emp.status = "active"
            if not emp.job_title:
                emp.job_title = (pos.title if pos else None) or role.name
            db.flush()
            if role.code == "department_head":
                if not db.scalar(select(DepartmentHead.id).where(DepartmentHead.department_id == dept.id, DepartmentHead.employee_id == emp.id, DepartmentHead.role == "head")):
                    db.add(DepartmentHead(department_id=dept.id, employee_id=emp.id, role="head"))
                if not dept.head_employee_id:
                    dept.head_employee_id = emp.id
            elif role.code == "sub_head":
                if not db.scalar(select(DepartmentHead.id).where(DepartmentHead.department_id == dept.id, DepartmentHead.employee_id == emp.id, DepartmentHead.role == "sub_head")):
                    db.add(DepartmentHead(department_id=dept.id, employee_id=emp.id, role="sub_head"))
                if not dept.sub_head_employee_id:
                    dept.sub_head_employee_id = emp.id
            if pos is None and explicit_boss_id is None:
                boss = default_manager_id(db, dept, exclude_employee_id=emp.id)
                if boss is not None:
                    set_manager(db, _System(inv.created_by), emp.id, boss, request, audit_it=False)
    elif role.code in MANAGEMENT_ROLES:
        mgmt = db.scalar(select(Department).where(Department.code == MGMT_CODE))
        if mgmt is not None:
            emp.department_id = mgmt.id
        # Preserve custom post_name such as "COO" instead of overwriting it with generic "Manager"
        if not getattr(inv, "post_name", None):
            emp.job_title = (pos.title if pos else None) or MANAGEMENT_ROLES[role.code]
        emp.status = "active"
        db.flush()
        if pos is None and explicit_boss_id is None:
            boss = None
            for code in BOSS_ROLES.get(role.code, []):
                boss = db.scalar(
                    select(Employee.id).join(UserRole, UserRole.user_id == Employee.user_id).join(Role, Role.id == UserRole.role_id)
                    .where(Role.code == code, Employee.status == "active", Employee.id != emp.id).order_by(Employee.id).limit(1)
                )  # fmt: skip
                if boss is not None:
                    break
            if boss is not None:
                set_manager(db, _System(inv.created_by), emp.id, boss, request, audit_it=False)  # type: ignore[arg-type]

    # Bind planned OrgPosition & wire reporting chain (plus any already-joined subordinates under this slot)
    if pos is not None:
        from app.modules.org.positions import resolve_boss_employee_id, sync_assigned_position

        pos.assigned_employee_id = emp.id
        db.flush()
        if explicit_boss_id is not None and explicit_boss_id != emp.id:
            set_manager(db, _System(inv.created_by), emp.id, explicit_boss_id, request, audit_it=False)  # type: ignore[arg-type]
        sync_assigned_position(db, pos, emp.id, inv.created_by, request)
        # Fallback if position had no parent yet and still has no manager
        if resolve_boss_employee_id(db, pos, exclude_emp_id=emp.id) is None and explicit_boss_id is None:
            if dept_id:
                dept = db.get(Department, dept_id)
                if dept and dept.is_active:
                    fb = default_manager_id(db, dept, exclude_employee_id=emp.id)
                    if fb is not None:
                        set_manager(db, _System(inv.created_by), emp.id, fb, request, audit_it=False)  # type: ignore[arg-type]
            elif role.code in MANAGEMENT_ROLES:
                for code in BOSS_ROLES.get(role.code, []):
                    fb = db.scalar(
                        select(Employee.id).join(UserRole, UserRole.user_id == Employee.user_id).join(Role, Role.id == UserRole.role_id)
                        .where(Role.code == code, Employee.status == "active", Employee.id != emp.id).order_by(Employee.id).limit(1)
                    )  # fmt: skip
                    if fb is not None:
                        set_manager(db, _System(inv.created_by), emp.id, fb, request, audit_it=False)  # type: ignore[arg-type]
                        break
    elif explicit_boss_id is not None and explicit_boss_id != emp.id:
        set_manager(db, _System(inv.created_by), emp.id, explicit_boss_id, request, audit_it=False)  # type: ignore[arg-type]
    sup_ids = list(getattr(inv, "supervised_department_ids", None) or [])
    if role.code == "manager" and sup_ids:
        sync_manager_departments(db, emp.id, [int(x) for x in sup_ids])
    db.flush()
    audit.log(db, user.id, "ROLE_INVITE_CLAIMED", "role_invite", inv.id, after={"email": inv.email, "role": role.code, "company_id": cid, "department_id": dept_id, "supervised_department_ids": sup_ids}, request=request)
