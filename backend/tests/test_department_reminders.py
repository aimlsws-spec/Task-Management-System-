import pytest
from datetime import date, timedelta
from decimal import Decimal
from sqlalchemy import select

from app.modules.org.models import Department, Employee
from app.modules.reminders import service as rem_svc
from app.modules.reminders.models import DepartmentReminder

API = "/api/v1"


def get_or_create_dept(seeded, code, name):
    with seeded() as s:
        d = s.scalar(select(Department).where((Department.code == code) | (Department.name == name)))
        if not d:
            d = Department(code=code, name=name, company_id=1, is_active=True)
            s.add(d)
            s.commit()
            return d.id
        return d.id


def test_account_reminder_creation_and_listing(client, as_user, seeded):
    acc_id = get_or_create_dept(seeded, "ACC", "Account")
    today = date.today()

    # 1. Create Insurance Reminder
    r = client.post(
        f"{API}/department-reminders",
        headers=as_user("owner"),
        json={
            "department_id": acc_id,
            "category": "insurance",
            "title": "Star Health Corporate Policy",
            "description": "Policy #SH123456",
            "amount": 150000.50,
            "target_date": (today + timedelta(days=30)).isoformat(),
            "recurrence": "yearly",
            "advance_notice_days": [30, 15, 7, 1, 0],
        },
    )
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["title"] == "Star Health Corporate Policy"
    assert data["category"] == "insurance"
    assert data["amount"] == 150000.50
    assert data["days_left"] == 30
    assert data["department_type"] == "account"

    # 2. List Reminders
    res = client.get(f"{API}/department-reminders?department_id={acc_id}", headers=as_user("owner"))
    assert res.status_code == 200
    items = res.json()
    assert len(items) >= 1
    assert any(i["title"] == "Star Health Corporate Policy" for i in items)


def test_custom_category_other_validation(client, as_user, seeded):
    acc_id = get_or_create_dept(seeded, "ACC", "Account")
    today = date.today()

    # Category "other" without custom_category should fail with 422
    r_fail = client.post(
        f"{API}/department-reminders",
        headers=as_user("owner"),
        json={
            "department_id": acc_id,
            "category": "other",
            "title": "Office Rent Advance",
            "target_date": (today + timedelta(days=10)).isoformat(),
        },
    )
    assert r_fail.status_code == 422
    assert "CUSTOM_CATEGORY_REQUIRED" in r_fail.text

    # Category "other" with custom_category should succeed
    r_ok = client.post(
        f"{API}/department-reminders",
        headers=as_user("owner"),
        json={
            "department_id": acc_id,
            "category": "other",
            "custom_category": "Office Rent Payment",
            "title": "Office Rent Advance",
            "target_date": (today + timedelta(days=10)).isoformat(),
        },
    )
    assert r_ok.status_code == 201, r_ok.text
    data = r_ok.json()
    assert data["category"] == "other"
    assert data["custom_category"] == "Office Rent Payment"
    assert "Office Rent Payment" in data["category_label"]


def test_hr_reminder_strict_category_restriction(client, as_user, seeded):
    hr_id = get_or_create_dept(seeded, "HR", "Human Resources")
    today = date.today()

    # Attempting to create insurance / other in HR must be rejected with 422
    r_bad = client.post(
        f"{API}/department-reminders",
        headers=as_user("owner"),
        json={
            "department_id": hr_id,
            "category": "insurance",
            "title": "HR Team Insurance",
            "target_date": (today + timedelta(days=5)).isoformat(),
        },
    )
    assert r_bad.status_code == 422
    assert "birthday" in r_bad.text and "work_anniversary" in r_bad.text

    # Birthday succeeds
    r_bday = client.post(
        f"{API}/department-reminders",
        headers=as_user("owner"),
        json={
            "department_id": hr_id,
            "category": "birthday",
            "title": "Priya's Birthday",
            "target_date": (today + timedelta(days=5)).isoformat(),
            "recurrence": "yearly",
            "advance_notice_days": [1, 0],
        },
    )
    assert r_bday.status_code == 201, r_bday.text
    assert r_bday.json()["category"] == "birthday"


def test_sales_and_digital_marketing_reminders(client, as_user, seeded):
    sales_id = get_or_create_dept(seeded, "SALES", "Sales")
    dm_id = get_or_create_dept(seeded, "DM", "Digital Marketing")
    today = date.today()

    # Sales Contract SLA
    r_sales = client.post(
        f"{API}/department-reminders",
        headers=as_user("owner"),
        json={
            "department_id": sales_id,
            "category": "client_contract_sla",
            "title": "Acme Corp SLA Renewal",
            "target_date": (today + timedelta(days=7)).isoformat(),
            "advance_notice_days": [7],
        },
    )
    assert r_sales.status_code == 201, r_sales.text
    assert r_sales.json()["department_type"] == "sales"

    # Digital Marketing Ad Budget
    r_dm = client.post(
        f"{API}/department-reminders",
        headers=as_user("owner"),
        json={
            "department_id": dm_id,
            "category": "ad_budget_recharge",
            "title": "Google Ads Campaign Budget Top-up",
            "amount": 50000.0,
            "target_date": (today + timedelta(days=3)).isoformat(),
            "advance_notice_days": [3],
        },
    )
    assert r_dm.status_code == 201, r_dm.text
    assert r_dm.json()["department_type"] == "digital_marketing"


def test_reminder_patch_and_toggle(client, as_user, seeded):
    acc_id = get_or_create_dept(seeded, "ACC", "Account")
    today = date.today()

    r = client.post(
        f"{API}/department-reminders",
        headers=as_user("owner"),
        json={
            "department_id": acc_id,
            "category": "tax_compliance",
            "title": "Quarterly GST Filing",
            "target_date": (today + timedelta(days=15)).isoformat(),
            "recurrence": "quarterly",
        },
    )
    rem_id = r.json()["id"]

    # Toggle active status
    r_toggle = client.post(f"{API}/department-reminders/{rem_id}/toggle", headers=as_user("owner"))
    assert r_toggle.status_code == 200
    assert r_toggle.json()["is_active"] is False

    # Patch title and target date
    r_patch = client.patch(
        f"{API}/department-reminders/{rem_id}",
        headers=as_user("owner"),
        json={
            "title": "Updated Quarterly GST Filing Q3",
            "is_active": True,
        },
    )
    assert r_patch.status_code == 200
    assert r_patch.json()["title"] == "Updated Quarterly GST Filing Q3"
    assert r_patch.json()["is_active"] is True

    # Delete
    r_del = client.delete(f"{API}/department-reminders/{rem_id}", headers=as_user("owner"))
    assert r_del.status_code == 204


def test_hr_employee_milestones_sync(client, as_user, seeded):
    hr_id = get_or_create_dept(seeded, "HR", "Human Resources")

    # Get an employee
    with seeded() as s:
        emp = s.scalar(select(Employee).where(Employee.status == "active"))
        emp_id = emp.id

    # Update HR dates for this employee
    bday = date(1996, 5, 15)
    joined = date(2022, 8, 1)
    r_put = client.put(
        f"{API}/department-reminders/hr/employees/{emp_id}",
        headers=as_user("owner"),
        json={"date_of_birth": bday.isoformat(), "joined_on": joined.isoformat()},
    )
    assert r_put.status_code == 200, r_put.text
    assert r_put.json()["synced"] is True

    # Check that list_hr_employees includes the updated dates
    r_list = client.get(f"{API}/department-reminders/hr/employees", headers=as_user("owner"))
    assert r_list.status_code == 200
    emps = r_list.json()
    hit = [e for e in emps if e["id"] == emp_id][0]
    assert hit["date_of_birth"] == bday.isoformat()
    assert hit["joined_on"] == joined.isoformat()
    assert hit["next_birthday"] is not None
    assert hit["next_anniversary"] is not None


def test_department_reminders_background_scan(client, as_user, seeded):
    acc_id = get_or_create_dept(seeded, "ACC", "Account")
    today = date.today()

    # Create reminder due in 7 days with advance notice [7]
    client.post(
        f"{API}/department-reminders",
        headers=as_user("owner"),
        json={
            "department_id": acc_id,
            "category": "insurance",
            "title": "Keyman Insurance Policy",
            "target_date": (today + timedelta(days=7)).isoformat(),
            "advance_notice_days": [7],
            "recurrence": "yearly",
        },
    )

    with seeded() as s:
        fired = rem_svc.scan_department_reminders(s)
        s.commit()
        assert fired >= 1


def test_employee_cannot_access_department_reminders(client, as_user):
    h_emp = as_user("abc")  # plain employee (rank 10)
    assert client.get(f"{API}/department-reminders", headers=h_emp).status_code == 403
    assert client.get(f"{API}/department-reminders/hr/employees", headers=h_emp).status_code == 403


def test_reminders_strictly_scoped_to_department_and_leadership(client, as_user, seeded):
    """- Development head has NO reminder types and cannot access /department-reminders (403).
    - Sales head sees ONLY Sales reminders and cannot access HR, Account, or Digital Marketing reminders.
    - CEO and Founder see ALL reminder departments.
    """
    from app.modules.auth.models import User
    from app.modules.auth.service import hash_password
    from app.modules.rbac.models import Role, UserRole
    from tests.conftest import PASSWORD, login

    sales_id = get_or_create_dept(seeded, "SALES", "Sales")
    hr_id = get_or_create_dept(seeded, "HR", "Human Resources")
    acc_id = get_or_create_dept(seeded, "ACC", "Account")

    with seeded() as s:
        u_sales = User(email="saleshead@demo.example.com", password_hash=hash_password(PASSWORD), is_active=True)
        s.add(u_sales)
        s.flush()
        head_role = s.scalar(select(Role).where(Role.code == "department_head"))
        s.add(UserRole(user_id=u_sales.id, role_id=head_role.id))
        emp_sales = Employee(
            user_id=u_sales.id,
            employee_code="EMP-SAL-HD",
            full_name="Sales Head",
            department_id=sales_id,
            company_id=1,
            status="active",
        )
        s.add(emp_sales)
        s.commit()

    # 1. Development Head -> no reminder access at all
    h_dev = as_user("devhead")
    me_dev = client.get(f"{API}/auth/me", headers=h_dev).json()
    assert me_dev["reminder_types"] == []
    assert client.get(f"{API}/department-reminders", headers=h_dev).status_code == 403
    assert client.get(f"{API}/department-reminders/hr/employees", headers=h_dev).status_code == 403

    # 2. Seed reminders across HR, Account, and Sales as Owner
    h_owner = as_user("owner")
    h_ceo = as_user("ceo")
    today = date.today()
    client.post(
        f"{API}/department-reminders",
        headers=h_owner,
        json={
            "department_id": hr_id,
            "category": "birthday",
            "title": "HR Secret Birthday",
            "target_date": (today + timedelta(days=5)).isoformat(),
        },
    )
    client.post(
        f"{API}/department-reminders",
        headers=h_owner,
        json={
            "department_id": acc_id,
            "category": "insurance",
            "title": "Accounts Tax Filing",
            "target_date": (today + timedelta(days=10)).isoformat(),
        },
    )

    # 3. Sales Head -> only "sales" in /auth/me, creates Sales reminder, sees ONLY Sales reminders
    h_sales = login(client, "saleshead@demo.example.com", PASSWORD)
    me_sales = client.get(f"{API}/auth/me", headers=h_sales).json()
    assert me_sales["reminder_types"] == ["sales"]

    r_create_sales = client.post(
        f"{API}/department-reminders",
        headers=h_sales,
        json={
            "department_id": sales_id,
            "category": "client_contract_sla",
            "title": "Enterprise Client SLA",
            "target_date": (today + timedelta(days=14)).isoformat(),
        },
    )
    assert r_create_sales.status_code == 201, r_create_sales.text

    # Sales Head cannot create HR reminder or list HR employees
    assert (
        client.post(
            f"{API}/department-reminders",
            headers=h_sales,
            json={
                "department_id": hr_id,
                "category": "birthday",
                "title": "Unauthorized HR",
                "target_date": (today + timedelta(days=3)).isoformat(),
            },
        ).status_code
        == 403
    )
    assert client.get(f"{API}/department-reminders/hr/employees", headers=h_sales).status_code == 403

    sales_list = client.get(f"{API}/department-reminders", headers=h_sales).json()
    sales_titles = [r["title"] for r in sales_list]
    assert "Enterprise Client SLA" in sales_titles
    assert "HR Secret Birthday" not in sales_titles
    assert "Accounts Tax Filing" not in sales_titles

    # 4. CEO and Founder see ALL reminder departments
    for hdrs in (h_ceo, h_owner):
        me_exec = client.get(f"{API}/auth/me", headers=hdrs).json()
        assert me_exec["reminder_types"] == ["account", "hr", "sales", "digital_marketing"]
        all_titles = [r["title"] for r in client.get(f"{API}/department-reminders", headers=hdrs).json()]
        assert "Enterprise Client SLA" in all_titles
        assert "HR Secret Birthday" in all_titles
        assert "Accounts Tax Filing" in all_titles
