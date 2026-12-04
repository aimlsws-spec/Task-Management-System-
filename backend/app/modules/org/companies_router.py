import mimetypes
import os
import re
import secrets
from pathlib import Path

from fastapi import APIRouter, Depends, File, Request, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import get_settings
from app.core.db import DB, get_db
from app.core.deps import get_principal, require
from app.core.errors import AppError, Conflict, Forbidden, NotFound
from app.core.schemas import Strict
from app.modules.audit import service as audit
from app.modules.auth.models import User
from app.modules.notifications import direct
from app.modules.org import invites
from app.modules.org.models import (
    Company,
    CompanyCEO,
    Department,
    DepartmentCompany,
    Employee,
    EmployeeCompany,
    RoleInvite,
    company_logos_table,
)
from app.modules.rbac.models import Role, UserRole
from app.modules.rbac.policy import Principal

router = APIRouter(prefix="/companies", tags=["companies"])


def _logos_dir(create: bool = False) -> Path:
    root = Path(get_settings().upload_dir)
    if not root.is_absolute():
        root = Path(__file__).resolve().parents[3] / root
    logos = root / "logos"
    if create:
        logos.mkdir(parents=True, exist_ok=True)
    return logos


def _generate_code(name: str, db: Session) -> str:
    base = re.sub(r"[^A-Za-z0-9]+", "", name).upper()[:15] or "COMPANY"
    code = base
    n = 1
    while db.scalar(select(Company.id).where(Company.code == code.lower())):
        n += 1
        code = f"{base[:10]}{n}"
    return code.lower()


class CompanyIn(Strict):
    name: str = Field(min_length=2, max_length=150)
    code: str | None = Field(None, max_length=50)
    logo_url: str | None = None
    authorized_email: str | None = None
    ceo_email: str | None = None  # alias for backward compatibility
    post_name: str | None = Field(None, max_length=100)
    ceo_user_id: int | None = None


class CompanyPatch(Strict):
    name: str | None = Field(None, min_length=2, max_length=150)
    code: str | None = Field(None, min_length=2, max_length=50)
    logo_url: str | None = None
    is_active: bool | None = None


class AssignCEOIn(Strict):
    user_id: int | None = None
    email: str | None = None
    post_name: str | None = None


def _company_dict(db, c: Company) -> dict:
    leaders = []
    rows = db.execute(
        select(CompanyCEO.user_id, CompanyCEO.granted_at, User.email, Employee.full_name, Employee.job_title)
        .join(User, User.id == CompanyCEO.user_id)
        .outerjoin(Employee, Employee.user_id == User.id)
        .where(CompanyCEO.company_id == c.id)
    ).all()
    for r in rows:
        leaders.append({
            "user_id": r.user_id,
            "email": r.email,
            "full_name": r.full_name or r.email,
            "post_name": r.job_title or "Executive",
            "granted_at": r.granted_at.isoformat() + "Z" if r.granted_at else None,
            "is_pending": False,
        })

    ceo_roles = set(db.scalars(select(Role.id).where(Role.code.in_(["ceo", "coo", "owner"]))).all())
    pending_invites = db.scalars(
        select(RoleInvite)
        .where(
            RoleInvite.company_id == c.id,
            RoleInvite.claimed_at.is_(None),
            RoleInvite.role_id.in_(ceo_roles),
        )
    ).all()
    for inv in pending_invites:
        role = db.get(Role, inv.role_id)
        role_label = getattr(inv, "post_name", None) or (role.name if role else "Executive")
        leaders.append({
            "user_id": None,
            "invite_id": inv.id,
            "email": inv.email,
            "full_name": inv.email.split("@")[0],
            "post_name": role_label,
            "granted_at": inv.created_at.isoformat() + "Z" if inv.created_at else None,
            "is_pending": True,
        })

    return {
        "id": c.id,
        "name": c.name,
        "code": c.code,
        "logo_url": c.logo_url,
        "is_active": c.is_active,
        "created_at": c.created_at.isoformat() + "Z" if c.created_at else None,
        "ceos": leaders,
        "leaders": leaders,
    }


_LOGO_MIMES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
}


def _logo_headers(content_type: str) -> dict[str, str]:
    headers = {"Cache-Control": "public, max-age=86400"}
    if content_type == "image/svg+xml":
        # Sandbox SVGs so scripts cannot run if opened directly in a browser tab.
        headers["Content-Security-Policy"] = "sandbox"
    return headers


def _cleanup_logo_if_unused(db: Session, logo_url: str | None, ignore_company_id: int | None = None) -> None:
    if not logo_url or not logo_url.startswith("/api/v1/companies/logos/"):
        return
    clean_fn = os.path.basename(logo_url)
    if not clean_fn:
        return
    stmt = select(Company.id).where(Company.logo_url == logo_url)
    if ignore_company_id is not None:
        stmt = stmt.where(Company.id != ignore_company_id)
    if db.scalar(stmt.limit(1)) is not None:
        return
    db.execute(company_logos_table.delete().where(company_logos_table.c.filename == clean_fn))
    try:
        (_logos_dir() / clean_fn).unlink(missing_ok=True)
    except OSError:
        pass


@router.post("/upload-logo")
async def upload_company_logo(file: UploadFile = File(...), p: Principal = Depends(require("employee.manage"))):
    """Uploads a company logo file to persistent MySQL storage (with disk cache) and returns its URL."""
    if p.rank < 110:
        raise Forbidden("Only the Founder or Admin can upload company logos")
    ext = os.path.splitext(file.filename or "")[1].lower()
    content_type = _LOGO_MIMES.get(ext)
    if not content_type:
        raise AppError("INVALID_IMAGE_TYPE", "Please upload a PNG, JPG, WEBP, or SVG image", 415)
    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise AppError("FILE_TOO_LARGE", "Logo file size cannot exceed 5 MB", 422)
    filename = f"{secrets.token_hex(12)}{ext}"
    p.db.execute(
        company_logos_table.insert().values(
            filename=filename,
            content_type=content_type,
            data=content,
            created_at=clock.utcnow(),
        )
    )
    p.db.flush()
    try:
        with open(_logos_dir(create=True) / filename, "wb") as f:
            f.write(content)
    except OSError:
        pass
    return {"logo_url": f"/api/v1/companies/logos/{filename}"}


@router.get("/logos/{filename}", include_in_schema=False)
def get_company_logo(filename: str, db: Session = DB):
    clean_fn = os.path.basename(filename)
    path = _logos_dir() / clean_fn
    if path.is_file():
        mime, _ = mimetypes.guess_type(path.name)
        content_type = mime or _LOGO_MIMES.get(path.suffix.lower(), "application/octet-stream")
        return FileResponse(path, media_type=content_type, headers=_logo_headers(content_type))

    row = db.execute(
        select(company_logos_table.c.content_type, company_logos_table.c.data)
        .where(company_logos_table.c.filename == clean_fn)
        .limit(1)
    ).first()
    if row is None:
        raise NotFound("Logo")
    content_type, data = row
    try:
        with open(_logos_dir(create=True) / clean_fn, "wb") as f:
            f.write(data)
    except OSError:
        pass
    return Response(content=data, media_type=content_type, headers=_logo_headers(content_type))


@router.get("/public")
def list_public_companies(db: Session = Depends(get_db)):
    """Public list of active companies and their active departments so that people signing up can choose their company and department."""
    rows = db.scalars(
        select(Company).where(Company.is_active.is_(True)).order_by(Company.name)
    ).all()
    res = []
    for c in rows:
        depts = db.scalars(
            select(Department)
            .where(
                (Department.company_id == c.id) | (Department.company_id.is_(None)),
                Department.is_active.is_(True),
                Department.is_system.is_(False),
            )
            .order_by(Department.name)
        ).all()
        res.append({
            "id": c.id,
            "name": c.name,
            "code": c.code,
            "logo_url": c.logo_url,
            "departments": [{"id": d.id, "name": d.name, "code": d.code} for d in depts],
        })
    return res


@router.get("")
def list_companies(p: Principal = Depends(get_principal)):
    q = select(Company).order_by(Company.name)
    cids = p.company_ids()
    if cids is not None:
        q = q.where(Company.id.in_(cids))

    rows = p.db.scalars(q).all()
    return [_company_dict(p.db, c) for c in rows]


@router.post("", status_code=201)
def create_company(body: CompanyIn, request: Request, p: Principal = Depends(require("employee.manage"))):
    if p.rank < 110:  # Admin or Founder
        raise Forbidden("Only the Founder or Admin can create companies")

    if body.code and body.code.strip():
        code = body.code.strip().lower()
        if p.db.scalar(select(Company.id).where(Company.code == code)):
            raise Conflict("COMPANY_EXISTS", f"A company with code '{code}' already exists")
    else:
        code = _generate_code(body.name, p.db)

    c = Company(name=body.name.strip(), code=code, logo_url=body.logo_url, founder_id=p.user.id)
    p.db.add(c)
    p.db.flush()

    # Link the Founder to the newly created company if they don't have one set
    if p.employee and not getattr(p.employee, "company_id", None):
        p.employee.company_id = c.id
        p.db.flush()

    # Authorize person upon company creation if provided
    target_email = (body.authorized_email or body.ceo_email or "").strip().lower()
    if target_email:
        existing_user = p.db.scalar(select(User).where(User.email == target_email))
        if existing_user:
            p.db.add(CompanyCEO(company_id=c.id, user_id=existing_user.id, granted_by_user_id=p.user.id))
            ceo_role = p.db.scalar(select(Role).where(Role.code == "ceo"))
            if ceo_role and not p.db.scalar(select(UserRole.user_id).where(UserRole.user_id == existing_user.id, UserRole.role_id == ceo_role.id)):
                p.db.add(UserRole(user_id=existing_user.id, role_id=ceo_role.id, granted_by=p.user.id))
            emp = p.db.scalar(select(Employee).where(Employee.user_id == existing_user.id))
            if emp:
                if not p.db.scalar(select(EmployeeCompany.company_id).where(EmployeeCompany.employee_id == emp.id, EmployeeCompany.company_id == c.id)):
                    p.db.add(EmployeeCompany(employee_id=emp.id, company_id=c.id))
                if body.post_name and body.post_name.strip():
                    emp.job_title = body.post_name.strip()[:100]
            p.db.flush()
            post_label = body.post_name or "Leadership"
            direct.invitation(p.db, post_label, existing_user.email, has_account=True, user_id=existing_user.id, request=request)
        else:
            invites.create_invite(p.db, p, target_email, "ceo", request, company_id=c.id, post_name=body.post_name)

    audit.log(p.db, p.user.id, "COMPANY_CREATED", "company", c.id, after={"name": c.name, "code": c.code}, request=request)
    return _company_dict(p.db, c)


@router.get("/{company_id}")
def get_company(company_id: int, p: Principal = Depends(get_principal)):
    if not p.can_access_company(company_id):
        raise NotFound("Company")
    c = p.db.get(Company, company_id)
    if not c:
        raise NotFound("Company")
    return _company_dict(p.db, c)


@router.patch("/{company_id}")
def patch_company(company_id: int, body: CompanyPatch, request: Request, p: Principal = Depends(require("employee.manage"))):
    if p.rank < 110:
        raise Forbidden("Only the Founder or Admin can update companies")
    if not p.can_access_company(company_id):
        raise NotFound("Company")
    c = p.db.get(Company, company_id)
    if not c:
        raise NotFound("Company")
    data = body.model_dump(exclude_unset=True)
    if "code" in data and data["code"]:
        data["code"] = data["code"].strip().lower()
        existing = p.db.scalar(select(Company.id).where(Company.code == data["code"], Company.id != company_id))
        if existing:
            raise Conflict("COMPANY_EXISTS", f"A company with code '{data['code']}' already exists")
    before = {k: getattr(c, k) for k in data}
    old_logo = c.logo_url
    for k, v in data.items():
        setattr(c, k, v)
    if "logo_url" in data and old_logo != c.logo_url:
        _cleanup_logo_if_unused(p.db, old_logo, ignore_company_id=c.id)
    audit.log(p.db, p.user.id, "COMPANY_UPDATED", "company", c.id, before=before, after=data, request=request)
    return _company_dict(p.db, c)


@router.delete("/{company_id}", status_code=204)
def delete_company(company_id: int, request: Request, p: Principal = Depends(require("employee.manage"))):
    if p.rank < 110:
        raise Forbidden("Only the Founder or Admin can delete companies")
    if not p.can_access_company(company_id):
        raise NotFound("Company")
    c = p.db.get(Company, company_id)
    if not c:
        raise NotFound("Company")

    from app.modules.tasks.models import Project, Task
    has_tasks = p.db.scalar(select(Task.id).where(Task.company_id == company_id).limit(1))
    has_projs = p.db.scalar(select(Project.id).where(Project.company_id == company_id).limit(1))
    if has_tasks or has_projs:
        raise Conflict("COMPANY_IN_USE", "Cannot delete company with existing tasks or projects. Delete or reassign work first.")

    from app.modules.ai.models import CompanyKnowledge
    from app.modules.org.models import OrgPosition
    from app.modules.reminders.models import DepartmentReminder
    from app.modules.tasks.models import VoiceNote

    p.db.query(CompanyCEO).filter(CompanyCEO.company_id == company_id).delete()
    p.db.query(EmployeeCompany).filter(EmployeeCompany.company_id == company_id).delete()
    p.db.query(DepartmentCompany).filter(DepartmentCompany.company_id == company_id).delete()
    p.db.query(DepartmentReminder).filter(DepartmentReminder.company_id == company_id).delete()
    p.db.query(CompanyKnowledge).filter(CompanyKnowledge.company_id == company_id).delete()
    p.db.query(OrgPosition).filter(OrgPosition.company_id == company_id).delete()
    p.db.query(VoiceNote).filter(VoiceNote.company_id == company_id).update({"company_id": None})
    p.db.query(RoleInvite).filter(RoleInvite.company_id == company_id).delete()

    # De-link or delete company departments:
    dept_ids = list(p.db.scalars(select(Department.id).where(Department.company_id == company_id)))
    if dept_ids:
        for emp in p.db.scalars(select(Employee).where(Employee.department_id.in_(dept_ids))):
            emp.company_id = None
        p.db.query(Department).filter(Department.id.in_(dept_ids)).delete()

    for emp in p.db.scalars(select(Employee).where(Employee.company_id == company_id)):
        emp.company_id = None

    deleted_logo = c.logo_url
    p.db.delete(c)
    p.db.flush()
    _cleanup_logo_if_unused(p.db, deleted_logo)
    audit.log(p.db, p.user.id, "COMPANY_DELETED", "company", company_id, before={"name": c.name, "code": c.code}, request=request)


@router.get("/{company_id}/ceos")
def list_company_ceos(company_id: int, p: Principal = Depends(get_principal)):
    if not p.can_access_company(company_id):
        raise NotFound("Company")
    c = p.db.get(Company, company_id)
    if not c:
        raise NotFound("Company")
    return _company_dict(p.db, c)["ceos"]


@router.post("/{company_id}/ceos", status_code=201)
def assign_company_ceo(company_id: int, body: AssignCEOIn, request: Request, p: Principal = Depends(require("employee.manage"))):
    if p.rank < 110:
        raise Forbidden("Only the Founder or Admin can authorize leadership for companies")
    if not p.can_access_company(company_id):
        raise NotFound("Company")
    c = p.db.get(Company, company_id)
    if not c:
        raise NotFound("Company")
    user_id = body.user_id
    post_label = (body.post_name or "").strip() or "CEO"
    if user_id is None and body.email:
        email_clean = body.email.strip().lower()
        u = p.db.scalar(select(User).where(User.email == email_clean))
        if not u:
            # User doesn't exist yet: create role invitation for CEO with account activation link
            invites.create_invite(p.db, p, email_clean, "ceo", request, company_id=company_id, post_name=body.post_name)
            return _company_dict(p.db, c)
        user_id = u.id
    if user_id is None:
        raise AppError("USER_REQUIRED", "User ID or email is required", 422)

    existing = p.db.scalar(select(CompanyCEO.company_id).where(CompanyCEO.company_id == company_id, CompanyCEO.user_id == user_id))
    if not existing:
        link = CompanyCEO(company_id=company_id, user_id=user_id, granted_by_user_id=p.user.id, granted_at=clock.utcnow())
        p.db.add(link)

    # Link EmployeeCompany if exists
    emp = p.db.scalar(select(Employee).where(Employee.user_id == user_id))
    if emp:
        if not p.db.scalar(select(EmployeeCompany.company_id).where(EmployeeCompany.employee_id == emp.id, EmployeeCompany.company_id == company_id)):
            p.db.add(EmployeeCompany(employee_id=emp.id, company_id=company_id))
        if body.post_name and body.post_name.strip():
            emp.job_title = body.post_name.strip()[:100]

    p.db.flush()
    audit.log(p.db, p.user.id, "COMPANY_LEADER_ASSIGNED", "company", c.id, after={"company_id": company_id, "user_id": user_id, "post": post_label}, request=request)
    return _company_dict(p.db, c)


@router.delete("/{company_id}/ceos/{user_id}", status_code=204)
def revoke_company_ceo(company_id: int, user_id: int, request: Request, p: Principal = Depends(require("employee.manage"))):
    if p.rank < 110:
        raise Forbidden("Only the Founder or Admin can revoke leadership authorizations")
    if not p.can_access_company(company_id):
        raise NotFound("Company")
    c = p.db.get(Company, company_id)
    if not c:
        raise NotFound("Company")
    p.db.query(CompanyCEO).filter(CompanyCEO.company_id == company_id, CompanyCEO.user_id == user_id).delete()
    audit.log(p.db, p.user.id, "COMPANY_LEADER_REVOKED", "company", c.id, before={"company_id": company_id, "user_id": user_id}, request=request)
