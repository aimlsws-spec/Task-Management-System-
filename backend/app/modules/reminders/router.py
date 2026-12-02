from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Request
from pydantic import Field

from app.core.deps import get_principal
from app.core.errors import Forbidden
from app.core.schemas import Strict
from app.modules.rbac.policy import Principal
from app.modules.reminders import service

router = APIRouter(prefix="/department-reminders", tags=["department-reminders"])


def require_reminder_access(p: Principal = Depends(get_principal)) -> Principal:
    """Employees (rank <= 10) and departments without reminders (e.g. Development) cannot access department reminders."""
    if p.rank <= 10 or not service.allowed_reminder_types(p.db, p):
        raise Forbidden("Department reminders are available only to Accounts, HR, Sales, Digital Marketing leadership, CEO, and Founder")
    return p


class ReminderCreateIn(Strict):
    department_id: int
    category: str = Field(min_length=1, max_length=50)
    custom_category: str | None = Field(default=None, max_length=100)
    title: str = Field(min_length=2, max_length=200)
    description: str | None = None
    amount: Decimal | None = None
    target_date: date
    target_time: str = Field(default="09:00", max_length=10)
    recurrence: str = Field(default="none", max_length=20)
    advance_notice_days: list[int] = Field(default_factory=lambda: [0])
    target_employee_id: int | None = None
    company_id: int | None = None


class ReminderUpdateIn(Strict):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    category: str | None = Field(default=None, max_length=50)
    custom_category: str | None = Field(default=None, max_length=100)
    description: str | None = None
    amount: Decimal | None = None
    target_date: date | None = None
    target_time: str | None = None
    recurrence: str | None = None
    advance_notice_days: list[int] | None = None
    target_employee_id: int | None = None
    is_active: bool | None = None


class HREmployeeDateIn(Strict):
    date_of_birth: date | None = None
    joined_on: date | None = None


@router.get("")
def list_reminders(
    department_id: int | None = None,
    department_type: str | None = None,
    company_id: int | None = None,
    is_active: bool | None = None,
    p: Principal = Depends(require_reminder_access),
):
    return service.list_reminders(
        db=p.db,
        p=p,
        department_id=department_id,
        department_type=department_type,
        company_id=company_id,
        is_active=is_active,
    )


@router.post("", status_code=201)
def create_reminder(body: ReminderCreateIn, p: Principal = Depends(require_reminder_access)):
    rem = service.create_reminder(
        db=p.db,
        p=p,
        department_id=body.department_id,
        category=body.category,
        title=body.title,
        target_date=body.target_date,
        custom_category=body.custom_category,
        description=body.description,
        amount=body.amount,
        target_time=body.target_time,
        recurrence=body.recurrence,
        advance_notice_days=body.advance_notice_days,
        target_employee_id=body.target_employee_id,
        company_id=body.company_id,
    )
    p.db.commit()
    return service.serialize_reminder(p.db, rem)


@router.patch("/{reminder_id}")
def update_reminder(reminder_id: int, body: ReminderUpdateIn, p: Principal = Depends(require_reminder_access)):
    rem = service.update_reminder(
        db=p.db,
        p=p,
        reminder_id=reminder_id,
        title=body.title,
        category=body.category,
        custom_category=body.custom_category,
        description=body.description,
        amount=body.amount,
        target_date=body.target_date,
        target_time=body.target_time,
        recurrence=body.recurrence,
        advance_notice_days=body.advance_notice_days,
        target_employee_id=body.target_employee_id,
        is_active=body.is_active,
    )
    p.db.commit()
    return service.serialize_reminder(p.db, rem)


@router.delete("/{reminder_id}", status_code=204)
def delete_reminder(reminder_id: int, p: Principal = Depends(require_reminder_access)):
    service.delete_reminder(db=p.db, p=p, reminder_id=reminder_id)
    p.db.commit()


@router.post("/{reminder_id}/toggle")
def toggle_reminder(reminder_id: int, p: Principal = Depends(require_reminder_access)):
    rem = service.toggle_reminder(db=p.db, p=p, reminder_id=reminder_id)
    p.db.commit()
    return service.serialize_reminder(p.db, rem)


# ---------------- HR Employee Milestones ----------------
@router.get("/hr/employees")
def list_hr_employees(p: Principal = Depends(require_reminder_access)):
    return service.list_hr_employees(db=p.db, p=p)


@router.put("/hr/employees/{employee_id}")
def update_hr_employee(employee_id: int, body: HREmployeeDateIn, p: Principal = Depends(require_reminder_access)):
    res = service.update_hr_employee_dates(
        db=p.db,
        p=p,
        employee_id=employee_id,
        date_of_birth=body.date_of_birth,
        joined_on=body.joined_on,
    )
    p.db.commit()
    return res
