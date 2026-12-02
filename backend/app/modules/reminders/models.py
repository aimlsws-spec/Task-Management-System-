from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core import clock
from app.core.db import PK, Base, UTCDateTime


class DepartmentReminder(Base):
    __tablename__ = "department_reminders"
    __table_args__ = (
        Index("ix_dept_rem_dept", "department_id"),
        Index("ix_dept_rem_company", "company_id"),
        Index("ix_dept_rem_due", "next_due_date", "is_active"),
    )

    id: Mapped[int] = mapped_column(PK, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), default=1)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"))
    category: Mapped[str] = mapped_column(String(50))
    custom_category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    target_date: Mapped[date] = mapped_column(Date)
    target_time: Mapped[str] = mapped_column(String(10), default="09:00")
    recurrence: Mapped[str] = mapped_column(String(20), default="none")  # none, daily, weekly, monthly, quarterly, yearly
    advance_notice_days: Mapped[str] = mapped_column(String(100), default="[0]")  # JSON string e.g. [7, 2, 0]
    target_employee_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"), nullable=True)
    last_fired_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    next_due_date: Mapped[date] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=clock.utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=clock.utcnow, onupdate=clock.utcnow)
