import json
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import AppError, Forbidden, NotFound
from app.modules.notifications import direct
from app.modules.org.models import Company, Department, Employee
from app.modules.rbac.policy import Principal
from app.modules.reminders.models import DepartmentReminder

ACCOUNT_CATEGORIES = {"insurance", "tax_compliance", "financial_audit", "other"}
HR_CATEGORIES = {"birthday", "work_anniversary"}
SALES_CATEGORIES = {"client_contract_sla", "lead_followup", "quota_target", "client_pitch", "other"}
DM_CATEGORIES = {"ad_budget_recharge", "campaign_deadline", "social_media_schedule", "seo_audit", "other"}

CATEGORY_LABELS = {
    "insurance": "Insurance Policy Renewal",
    "tax_compliance": "Tax & Compliance Filing",
    "financial_audit": "Financial Audit Deadline",
    "birthday": "Employee Birthday",
    "work_anniversary": "Work Anniversary",
    "client_contract_sla": "Client Contract & SLA Renewal",
    "lead_followup": "Stale / Inactive Lead Follow-up",
    "quota_target": "Monthly / Quarterly Quota Target",
    "client_pitch": "High-Value Client Pitch & Demo",
    "ad_budget_recharge": "Ad Account Budget Recharge",
    "campaign_deadline": "Campaign Launch & Expiry Deadline",
    "social_media_schedule": "Social Media Publishing Schedule",
    "seo_audit": "Domain SEO Health & Audit Milestone",
    "other": "Other",
}


def dept_type(code: str | None, name: str | None) -> str:
    c = (code or "").upper()
    n = (name or "").lower()
    if c.startswith("ACC") or "account" in n:
        return "account"
    if c == "HR" or "human resource" in n:
        return "hr"
    if c.startswith("SALES") or "sale" in n:
        return "sales"
    if c.startswith("DM") or "marketing" in n:
        return "digital_marketing"
    return "other"


REMINDER_DEPT_TYPES = ("account", "hr", "sales", "digital_marketing")


def allowed_reminder_types(db: Session, p: Principal) -> list[str]:
    """Which department reminder tabs/scopes the caller can access.
    Only Founder (owner), CEO, and Admin see all reminder departments;
    department heads, subheads, and managers see strictly the reminder department(s) they belong to or lead;
    plain employees and non-reminder departments (e.g. Development) see none.
    """
    if p.rank <= 10:
        return []
    if any(r in p.roles for r in ("owner", "ceo", "admin")):
        return list(REMINDER_DEPT_TYPES)
    if not p.employee:
        return []

    from sqlalchemy import or_
    from app.modules.org.models import DepartmentHead, ManagerDepartment

    dept_ids: set[int] = set()
    if p.employee.department_id:
        dept_ids.add(p.employee.department_id)
    dept_ids |= set(
        db.scalars(
            select(Department.id).where(
                or_(
                    Department.head_employee_id == p.employee.id,
                    Department.sub_head_employee_id == p.employee.id,
                )
            )
        )
    )
    dept_ids |= set(db.scalars(select(DepartmentHead.department_id).where(DepartmentHead.employee_id == p.employee.id)))
    dept_ids |= set(db.scalars(select(ManagerDepartment.department_id).where(ManagerDepartment.employee_id == p.employee.id)))
    if not dept_ids:
        return []

    depts = db.scalars(select(Department).where(Department.id.in_(dept_ids), Department.is_active.is_(True))).all()
    types = {dept_type(d.code, d.name) for d in depts}
    return [t for t in REMINDER_DEPT_TYPES if t in types]


def can_manage_department_reminders(p: Principal, dept: Department) -> bool:
    if p.rank <= 10:
        return False
    if any(r in p.roles for r in ("owner", "ceo", "admin")):
        return True
    if not p.employee:
        return False
    dtype = dept_type(dept.code, dept.name)
    if dtype not in REMINDER_DEPT_TYPES:
        return False
    cid = getattr(dept, "company_id", None)
    if cid is not None and not p.can_access_company(cid):
        return False
    return dtype in set(allowed_reminder_types(p.db, p))


def validate_category(dept: Department, category: str, custom_category: str | None) -> None:
    dtype = dept_type(dept.code, dept.name)
    if dtype == "hr":
        if category not in HR_CATEGORIES:
            raise AppError("INVALID_CATEGORY", "HR reminders can only be 'birthday' or 'work_anniversary'", 422)
    elif dtype == "account":
        if category not in ACCOUNT_CATEGORIES:
            raise AppError("INVALID_CATEGORY", f"Invalid category for Account department. Choose from: {', '.join(sorted(ACCOUNT_CATEGORIES))}", 422)
    elif dtype == "sales":
        if category not in SALES_CATEGORIES:
            raise AppError("INVALID_CATEGORY", f"Invalid category for Sales department. Choose from: {', '.join(sorted(SALES_CATEGORIES))}", 422)
    elif dtype == "digital_marketing":
        if category not in DM_CATEGORIES:
            raise AppError("INVALID_CATEGORY", f"Invalid category for Digital Marketing department. Choose from: {', '.join(sorted(DM_CATEGORIES))}", 422)

    if category == "other":
        if not custom_category or not custom_category.strip():
            raise AppError("CUSTOM_CATEGORY_REQUIRED", "Please specify the custom category name when selecting 'Other'", 422)


def compute_next_due_date(target_date: date, recurrence: str, today: date | None = None) -> date:
    today = today or date.today()
    if recurrence == "none" or not recurrence:
        return target_date
    if target_date >= today:
        return target_date

    cur = target_date
    if recurrence == "daily":
        return today
    elif recurrence == "weekly":
        diff_days = (today - cur).days
        weeks_to_add = (diff_days // 7) + (1 if diff_days % 7 != 0 else 0)
        return cur + timedelta(weeks=weeks_to_add)
    elif recurrence == "monthly":
        while cur < today:
            year = cur.year + (cur.month // 12)
            month = (cur.month % 12) + 1
            day = min(cur.day, 28)
            cur = date(year, month, day)
        return cur
    elif recurrence == "quarterly":
        while cur < today:
            m = cur.month + 3
            year = cur.year + (m - 1) // 12
            month = ((m - 1) % 12) + 1
            day = min(cur.day, 28)
            cur = date(year, month, day)
        return cur
    elif recurrence == "yearly":
        while cur < today:
            cur = date(cur.year + 1, cur.month, min(cur.day, 28))
        return cur
    return cur


def serialize_reminder(db: Session, r: DepartmentReminder) -> dict[str, Any]:
    dept = db.get(Department, r.department_id)
    comp = db.get(Company, r.company_id)
    emp = db.get(Employee, r.target_employee_id) if r.target_employee_id else None

    today = date.today()
    days_left = (r.next_due_date - today).days

    adv_days = []
    if r.advance_notice_days:
        try:
            adv_days = json.loads(r.advance_notice_days)
        except Exception:
            adv_days = [0]

    category_label = CATEGORY_LABELS.get(r.category, r.category.title())
    if r.category == "other" and r.custom_category:
        category_label = f"Other ({r.custom_category.strip()})"

    return {
        "id": r.id,
        "company_id": r.company_id,
        "company_name": comp.name if comp else None,
        "department_id": r.department_id,
        "department_name": dept.name if dept else None,
        "department_code": dept.code if dept else None,
        "department_type": dept_type(dept.code if dept else None, dept.name if dept else None),
        "category": r.category,
        "custom_category": r.custom_category,
        "category_label": category_label,
        "title": r.title,
        "description": r.description,
        "amount": float(r.amount) if r.amount is not None else None,
        "target_date": r.target_date.isoformat(),
        "target_time": r.target_time or "09:00",
        "recurrence": r.recurrence,
        "advance_notice_days": adv_days,
        "target_employee_id": r.target_employee_id,
        "target_employee_name": emp.full_name if emp else None,
        "last_fired_date": r.last_fired_date.isoformat() if r.last_fired_date else None,
        "next_due_date": r.next_due_date.isoformat(),
        "days_left": days_left,
        "is_active": r.is_active,
        "created_by_user_id": r.created_by_user_id,
        "created_at": r.created_at.isoformat() + "Z" if r.created_at else None,
        "updated_at": r.updated_at.isoformat() + "Z" if r.updated_at else None,
    }


def list_reminders(
    db: Session,
    p: Principal,
    department_id: int | None = None,
    department_type: str | None = None,
    company_id: int | None = None,
    is_active: bool | None = None,
) -> list[dict[str, Any]]:
    q = select(DepartmentReminder).order_by(DepartmentReminder.next_due_date.asc(), DepartmentReminder.id.asc())

    cids = p.company_ids()
    if cids is not None:
        q = q.where(DepartmentReminder.company_id.in_(cids))

    if company_id:
        q = q.where(DepartmentReminder.company_id == company_id)

    if department_id:
        q = q.where(DepartmentReminder.department_id == department_id)

    if is_active is not None:
        q = q.where(DepartmentReminder.is_active == is_active)

    allowed_types = set(allowed_reminder_types(db, p))
    if not allowed_types:
        return []

    reminders = db.scalars(q).all()
    results = []
    for r in reminders:
        data = serialize_reminder(db, r)
        if data["department_type"] not in allowed_types:
            continue
        if department_type and data["department_type"] != department_type:
            continue
        results.append(data)
    return results


def create_reminder(
    db: Session,
    p: Principal,
    department_id: int,
    category: str,
    title: str,
    target_date: date,
    custom_category: str | None = None,
    description: str | None = None,
    amount: Decimal | None = None,
    target_time: str = "09:00",
    recurrence: str = "none",
    advance_notice_days: list[int] | None = None,
    target_employee_id: int | None = None,
    company_id: int | None = None,
) -> DepartmentReminder:
    dept = db.get(Department, department_id)
    if not dept:
        raise NotFound("Department")

    if not can_manage_department_reminders(p, dept):
        raise Forbidden("You do not have permission to manage reminders for this department")

    cid = company_id or getattr(dept, "company_id", 1) or 1
    if not p.can_access_company(cid):
        raise Forbidden("You cannot manage reminders for this company")

    validate_category(dept, category, custom_category)

    adv_days = advance_notice_days if advance_notice_days is not None else [0]
    next_due = compute_next_due_date(target_date, recurrence)

    rem = DepartmentReminder(
        company_id=cid,
        department_id=dept.id,
        category=category,
        custom_category=custom_category.strip() if custom_category else None,
        title=title.strip(),
        description=description.strip() if description else None,
        amount=amount,
        target_date=target_date,
        target_time=target_time or "09:00",
        recurrence=recurrence,
        advance_notice_days=json.dumps(sorted(list(set(adv_days)))),
        target_employee_id=target_employee_id,
        next_due_date=next_due,
        is_active=True,
        created_by_user_id=p.user.id,
    )
    db.add(rem)
    db.flush()
    return rem


def update_reminder(
    db: Session,
    p: Principal,
    reminder_id: int,
    title: str | None = None,
    category: str | None = None,
    custom_category: str | None = None,
    description: str | None = None,
    amount: Decimal | None = None,
    target_date: date | None = None,
    target_time: str | None = None,
    recurrence: str | None = None,
    advance_notice_days: list[int] | None = None,
    target_employee_id: int | None = None,
    is_active: bool | None = None,
) -> DepartmentReminder:
    rem = db.get(DepartmentReminder, reminder_id)
    if not rem:
        raise NotFound("Reminder")

    dept = db.get(Department, rem.department_id)
    if not dept or not can_manage_department_reminders(p, dept):
        raise Forbidden("You do not have permission to modify this reminder")

    if category is not None:
        cat = category
        custom_cat = custom_category if custom_category is not None else rem.custom_category
        validate_category(dept, cat, custom_cat)
        rem.category = cat
        rem.custom_category = custom_cat.strip() if custom_cat else None
    elif custom_category is not None:
        if rem.category == "other" and not custom_category.strip():
            raise AppError("CUSTOM_CATEGORY_REQUIRED", "Please specify the custom category name", 422)
        rem.custom_category = custom_category.strip() if custom_category else None

    if title is not None:
        rem.title = title.strip()
    if description is not None:
        rem.description = description.strip() if description else None
    if amount is not None:
        rem.amount = amount
    if target_time is not None:
        rem.target_time = target_time
    if is_active is not None:
        rem.is_active = is_active
    if target_employee_id is not None:
        rem.target_employee_id = target_employee_id if target_employee_id > 0 else None

    if advance_notice_days is not None:
        rem.advance_notice_days = json.dumps(sorted(list(set(advance_notice_days))))

    recalc_due = False
    if target_date is not None:
        rem.target_date = target_date
        recalc_due = True
    if recurrence is not None:
        rem.recurrence = recurrence
        recalc_due = True

    if recalc_due:
        rem.next_due_date = compute_next_due_date(rem.target_date, rem.recurrence)

    db.flush()
    return rem


def delete_reminder(db: Session, p: Principal, reminder_id: int) -> None:
    rem = db.get(DepartmentReminder, reminder_id)
    if not rem:
        raise NotFound("Reminder")
    dept = db.get(Department, rem.department_id)
    if not dept or not can_manage_department_reminders(p, dept):
        raise Forbidden("You do not have permission to delete this reminder")
    db.delete(rem)
    db.flush()


def toggle_reminder(db: Session, p: Principal, reminder_id: int) -> DepartmentReminder:
    rem = db.get(DepartmentReminder, reminder_id)
    if not rem:
        raise NotFound("Reminder")
    dept = db.get(Department, rem.department_id)
    if not dept or not can_manage_department_reminders(p, dept):
        raise Forbidden("You do not have permission to toggle this reminder")
    rem.is_active = not rem.is_active
    db.flush()
    return rem


# ---------------- HR Employee Birthday & Anniversary Sync ----------------
def list_hr_employees(db: Session, p: Principal) -> list[dict[str, Any]]:
    hr_dept = db.scalar(select(Department).where((Department.code == "HR") | (Department.name.ilike("%Human Resource%"))))
    if not hr_dept or not can_manage_department_reminders(p, hr_dept):
        raise Forbidden("Only HR, Founder, or CEO can access HR employee milestone records")

    cids = p.company_ids()
    q = select(Employee).where(Employee.status == "active").order_by(Employee.full_name.asc())
    if cids is not None:
        q = q.where(Employee.company_id.in_(cids))

    employees = db.scalars(q).all()
    today = date.today()

    rows = []
    for emp in employees:
        dept = db.get(Department, emp.department_id)
        comp = db.get(Company, emp.company_id) if emp.company_id else None

        next_bday = None
        bday_turning = None
        if emp.date_of_birth:
            next_bday = date(today.year, emp.date_of_birth.month, min(emp.date_of_birth.day, 28))
            if next_bday < today:
                next_bday = date(today.year + 1, emp.date_of_birth.month, min(emp.date_of_birth.day, 28))
            bday_turning = next_bday.year - emp.date_of_birth.year

        next_anniversary = None
        years_completed = None
        if emp.joined_on:
            next_anniversary = date(today.year, emp.joined_on.month, min(emp.joined_on.day, 28))
            if next_anniversary < today:
                next_anniversary = date(today.year + 1, emp.joined_on.month, min(emp.joined_on.day, 28))
            years_completed = next_anniversary.year - emp.joined_on.year

        rows.append({
            "id": emp.id,
            "full_name": emp.full_name,
            "employee_code": emp.employee_code,
            "job_title": emp.job_title,
            "department_id": emp.department_id,
            "department_name": dept.name if dept else None,
            "company_id": emp.company_id,
            "company_name": comp.name if comp else None,
            "date_of_birth": emp.date_of_birth.isoformat() if emp.date_of_birth else None,
            "joined_on": emp.joined_on.isoformat() if emp.joined_on else None,
            "next_birthday": next_bday.isoformat() if next_bday else None,
            "days_to_birthday": (next_bday - today).days if next_bday else None,
            "turning_age": bday_turning,
            "next_anniversary": next_anniversary.isoformat() if next_anniversary else None,
            "days_to_anniversary": (next_anniversary - today).days if next_anniversary else None,
            "years_completed": years_completed,
        })
    return rows


def update_hr_employee_dates(
    db: Session,
    p: Principal,
    employee_id: int,
    date_of_birth: date | None,
    joined_on: date | None = None,
) -> dict[str, Any]:
    hr_dept = db.scalar(select(Department).where((Department.code == "HR") | (Department.name.ilike("%Human Resource%"))))
    if not hr_dept or not can_manage_department_reminders(p, hr_dept):
        raise Forbidden("Only HR, Founder, or CEO can update employee birthdates and anniversary dates")

    emp = db.get(Employee, employee_id)
    if not emp:
        raise NotFound("Employee")

    if date_of_birth is not None:
        emp.date_of_birth = date_of_birth
    if joined_on is not None:
        emp.joined_on = joined_on

    today = date.today()

    # Sync Birthday Reminder
    if emp.date_of_birth:
        next_bday = date(today.year, emp.date_of_birth.month, min(emp.date_of_birth.day, 28))
        if next_bday < today:
            next_bday = date(today.year + 1, emp.date_of_birth.month, min(emp.date_of_birth.day, 28))

        bday_rem = db.scalar(
            select(DepartmentReminder).where(
                DepartmentReminder.department_id == hr_dept.id,
                DepartmentReminder.category == "birthday",
                DepartmentReminder.target_employee_id == emp.id,
            )
        )
        bday_title = f"{emp.full_name}'s Birthday"
        if not bday_rem:
            bday_rem = DepartmentReminder(
                company_id=emp.company_id or 1,
                department_id=hr_dept.id,
                category="birthday",
                title=bday_title,
                description=f"Annual birthday celebration for {emp.full_name} ({emp.job_title or 'Team Member'}).",
                target_date=next_bday,
                target_time="09:00",
                recurrence="yearly",
                advance_notice_days="[1, 0]",
                target_employee_id=emp.id,
                next_due_date=next_bday,
                is_active=True,
                created_by_user_id=p.user.id,
            )
            db.add(bday_rem)
        else:
            bday_rem.title = bday_title
            bday_rem.target_date = next_bday
            bday_rem.next_due_date = next_bday

    # Sync Work Anniversary Reminder
    if emp.joined_on:
        next_anniv = date(today.year, emp.joined_on.month, min(emp.joined_on.day, 28))
        if next_anniv < today:
            next_anniv = date(today.year + 1, emp.joined_on.month, min(emp.joined_on.day, 28))
        years = next_anniv.year - emp.joined_on.year

        anniv_rem = db.scalar(
            select(DepartmentReminder).where(
                DepartmentReminder.department_id == hr_dept.id,
                DepartmentReminder.category == "work_anniversary",
                DepartmentReminder.target_employee_id == emp.id,
            )
        )
        anniv_title = f"{emp.full_name}'s Work Anniversary ({years} Year{'s' if years != 1 else ''})"
        if not anniv_rem:
            anniv_rem = DepartmentReminder(
                company_id=emp.company_id or 1,
                department_id=hr_dept.id,
                category="work_anniversary",
                title=anniv_title,
                description=f"Celebrates joining SeaWind on {emp.joined_on.strftime('%b %d, %Y')}.",
                target_date=next_anniv,
                target_time="09:00",
                recurrence="yearly",
                advance_notice_days="[1, 0]",
                target_employee_id=emp.id,
                next_due_date=next_anniv,
                is_active=True,
                created_by_user_id=p.user.id,
            )
            db.add(anniv_rem)
        else:
            anniv_rem.title = anniv_title
            anniv_rem.target_date = next_anniv
            anniv_rem.next_due_date = next_anniv

    db.flush()
    return {
        "id": emp.id,
        "full_name": emp.full_name,
        "date_of_birth": emp.date_of_birth.isoformat() if emp.date_of_birth else None,
        "joined_on": emp.joined_on.isoformat() if emp.joined_on else None,
        "synced": True,
    }


# ---------------- Background Scanner & Dispatch ----------------
def get_department_reminder_recipients(db: Session, rem: DepartmentReminder) -> list[tuple[int, str]]:
    """Returns list of (user_id, email) for people who should be notified for this reminder."""
    from app.modules.auth.models import User
    from app.modules.org.models import CompanyCEO, Employee
    from app.modules.rbac.models import Role, UserRole

    recipients: dict[int, str] = {}

    # 1. Owners
    owner_role = db.scalar(select(Role).where(Role.code == "owner"))
    if owner_role:
        for u in db.scalars(
            select(User).join(UserRole, UserRole.user_id == User.id)
            .where(UserRole.role_id == owner_role.id, User.is_active.is_(True))
        ):
            recipients[u.id] = u.email

    # 2. CEOs for this company
    ceo_role = db.scalar(select(Role).where(Role.code == "ceo"))
    if ceo_role:
        for u in db.scalars(
            select(User).join(UserRole, UserRole.user_id == User.id)
            .join(CompanyCEO, CompanyCEO.user_id == User.id)
            .where(UserRole.role_id == ceo_role.id, CompanyCEO.company_id == rem.company_id, User.is_active.is_(True))
        ):
            recipients[u.id] = u.email

    # 3. Department members
    for emp in db.scalars(
        select(Employee).where(Employee.department_id == rem.department_id, Employee.status == "active")
    ):
        u = db.get(User, emp.user_id)
        if u and u.is_active:
            recipients[u.id] = u.email

    # 4. Target employee if any (for HR birthday/anniversary)
    if rem.target_employee_id:
        target_emp = db.get(Employee, rem.target_employee_id)
        if target_emp:
            tu = db.get(User, target_emp.user_id)
            if tu and tu.is_active:
                recipients[tu.id] = tu.email

    return list(recipients.items())


def format_reminder_notification(rem: DepartmentReminder, days_left: int) -> tuple[str, str]:
    cat = rem.category
    time_str = "today" if days_left == 0 else ("tomorrow" if days_left == 1 else f"in {days_left} days")

    if cat == "birthday":
        subj = f"🎂 Birthday Reminder: {rem.title} is {time_str}!"
        body = f"{rem.title} is {time_str} ({rem.next_due_date.strftime('%b %d, %Y')}). Let's celebrate our teammate!"
    elif cat == "work_anniversary":
        subj = f"🎉 Work Anniversary Reminder: {rem.title} is {time_str}!"
        body = f"{rem.title} is {time_str} ({rem.next_due_date.strftime('%b %d, %Y')}). Congratulations on reaching this milestone at SeaWind!"
    elif cat == "insurance":
        subj = f"💰 [Insurance Reminder] {rem.title} is due {time_str}"
        body = f"The insurance policy renewal '{rem.title}' is due {time_str} on {rem.next_due_date.strftime('%b %d, %Y')}. {rem.description or ''}"
    elif cat == "tax_compliance":
        subj = f"📋 [Tax & Compliance] {rem.title} is due {time_str}"
        body = f"Tax & statutory compliance filing for '{rem.title}' is due {time_str} on {rem.next_due_date.strftime('%b %d, %Y')}."
    elif cat == "client_contract_sla":
        subj = f"💼 [Sales SLA / Contract] {rem.title} expires {time_str}"
        body = f"Client contract and SLA for '{rem.title}' expires {time_str} ({rem.next_due_date.strftime('%b %d, %Y')}). Please initiate review and renewal."
    elif cat == "client_pitch":
        subj = f"💼 [Sales Pitch / Demo] {rem.title} scheduled {time_str}"
        body = f"High-value client presentation / pitch '{rem.title}' is scheduled {time_str} ({rem.next_due_date.strftime('%b %d, %Y')})."
    elif cat == "ad_budget_recharge":
        subj = f"📈 [Marketing Ad Budget] {rem.title} recharge alert ({time_str})"
        body = f"Ad account budget alert for '{rem.title}' reaches deadline {time_str} ({rem.next_due_date.strftime('%b %d, %Y')}). Please top-up campaign budget."
    elif cat == "other":
        custom = rem.custom_category or "Important Reminder"
        subj = f"🔔 [{custom}] {rem.title} is due {time_str}"
        body = f"Reminder for '{rem.title}' ({custom}) is due {time_str} on {rem.next_due_date.strftime('%b %d, %Y')}. {rem.description or ''}"
    else:
        label = CATEGORY_LABELS.get(cat, cat.title())
        subj = f"🔔 [{label}] {rem.title} is due {time_str}"
        body = f"Reminder for '{rem.title}' ({label}) is scheduled {time_str} on {rem.next_due_date.strftime('%b %d, %Y')}."

    return subj, body


def scan_department_reminders(db: Session, now: datetime | None = None) -> int:
    from app.modules.notifications.models import Notification

    now = now or clock.utcnow()
    today = now.date()

    q = select(DepartmentReminder).where(DepartmentReminder.is_active.is_(True))
    reminders = db.scalars(q).all()

    fired_count = 0
    for rem in reminders:
        days_left = (rem.next_due_date - today).days

        adv_days = [0]
        if rem.advance_notice_days:
            try:
                adv_days = json.loads(rem.advance_notice_days)
            except Exception:
                adv_days = [0]

        if days_left in adv_days:
            if rem.last_fired_date != today:
                recipients = get_department_reminder_recipients(db, rem)
                subj, body = format_reminder_notification(rem, days_left)

                for user_id, email in recipients:
                    dedupe = f"DEPT_REMINDER:{rem.id}:{today.isoformat()}:{days_left}d:{user_id}"
                    if not db.scalar(select(Notification.id).where(Notification.user_id == user_id, Notification.dedupe_key == dedupe)):
                        notif = Notification(
                            user_id=user_id,
                            event_type="DEPARTMENT_REMINDER",
                            title=subj[:200],
                            body=body,
                            dedupe_key=dedupe[:160],
                            urgent=days_left <= 1,
                        )
                        db.add(notif)
                        direct._queue(
                            db,
                            to_email=email,
                            to_user_id=user_id,
                            subject=subj,
                            body=body,
                            path="/reminders",
                            cta="View Reminders",
                        )
                        fired_count += 1

                rem.last_fired_date = today

        if days_left <= 0:
            if rem.recurrence and rem.recurrence != "none":
                rem.next_due_date = compute_next_due_date(rem.next_due_date, rem.recurrence, today + timedelta(days=1))
            else:
                rem.is_active = False

    db.flush()
    return fired_count

