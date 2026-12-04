"""Tests for Pre-Invite Organization Hierarchy Blueprint (CEO and COO/Manager can design org structure
and reporting lines BEFORE inviting people, and signups wire automatically in any order)."""

from sqlalchemy import select

from app.modules.auth.models import User
from app.modules.auth.service import hash_password
from app.modules.org.models import Company, CompanyCEO, Department, Employee, OrgPosition, ReportingRelationship, RoleInvite
from app.modules.rbac.models import Role, UserRole
from tests.conftest import login

API = "/api/v1"
PW = "Demo@12345!"


def test_ceo_and_coo_build_preinvite_hierarchy_and_autowire_signups(client, seeded):
    # 1. Create clean company with CEO and COO (no subordinates invited yet)
    with seeded() as s:
        co = Company(name="Apex Logistics", code="apex", is_active=True)
        s.add(co)
        s.flush()
        dept_ops = Department(name="Operations", code="OPS-APEX", company_id=co.id, self_service=True)
        dept_sales = Department(name="Sales Apex", code="SALES-APEX", company_id=co.id, self_service=True)
        s.add_all([dept_ops, dept_sales])
        s.flush()

        ceo_u = User(email="ceo@apex.example", password_hash=hash_password(PW), is_active=True)
        s.add(ceo_u)
        s.flush()
        ceo_role = s.scalar(select(Role).where(Role.code == "ceo"))
        s.add(UserRole(user_id=ceo_u.id, role_id=ceo_role.id))
        s.add(CompanyCEO(company_id=co.id, user_id=ceo_u.id))
        ceo_emp = Employee(
            user_id=ceo_u.id,
            employee_code="EMP-APX-CEO",
            full_name="Apex CEO",
            job_title="CEO",
            department_id=dept_ops.id,
            company_id=co.id,
            status="active",
        )
        s.add(ceo_emp)
        s.commit()
        cid = co.id
        sales_dept_id = dept_sales.id
        ceo_emp_id = ceo_emp.id

    h_ceo = login(client, "ceo@apex.example", PW)

    # 2. BEFORE inviting anyone, CEO designs hierarchy: COO -> Sales Head -> Sales Rep
    r_coo_pos = client.post(
        f"{API}/hierarchy/positions",
        headers=h_ceo,
        json={"company_id": cid, "title": "COO", "role_code": "manager", "reports_to_employee_id": ceo_emp_id},
    )
    assert r_coo_pos.status_code == 201, r_coo_pos.text
    coo_pos_id = r_coo_pos.json()["id"]

    r_head_pos = client.post(
        f"{API}/hierarchy/positions",
        headers=h_ceo,
        json={
            "company_id": cid,
            "title": "Sales Head",
            "role_code": "department_head",
            "department_id": sales_dept_id,
            "parent_position_id": coo_pos_id,
        },
    )
    assert r_head_pos.status_code == 201, r_head_pos.text
    head_pos_id = r_head_pos.json()["id"]

    r_rep_pos = client.post(
        f"{API}/hierarchy/positions",
        headers=h_ceo,
        json={
            "company_id": cid,
            "title": "Sales Rep",
            "role_code": "employee",
            "department_id": sales_dept_id,
            "parent_position_id": head_pos_id,
        },
    )
    assert r_rep_pos.status_code == 201, r_rep_pos.text
    rep_pos_id = r_rep_pos.json()["id"]

    # 3. CEO invites COO into COO slot; COO signs up
    inv_coo = client.post(
        f"{API}/role-invites",
        headers=h_ceo,
        json={"email": "coo@apex.example", "role_code": "manager", "company_id": cid, "position_id": coo_pos_id},
    )
    assert inv_coo.status_code == 201, inv_coo.text

    signup_coo = client.post(
        f"{API}/auth/signup",
        json={"full_name": "Apex COO", "email": "coo@apex.example", "password": "StrongPass@123"},
    )
    assert signup_coo.status_code == 201, signup_coo.text
    h_coo = login(client, "coo@apex.example", "StrongPass@123")

    # Verify COO preserved job_title="COO" and reports to CEO
    coo_me = client.get(f"{API}/auth/me", headers=h_coo).json()
    assert coo_me["employee"]["job_title"] == "COO"
    assert coo_me["employee"]["reports_to"]["id"] == ceo_emp_id

    # 4. COO does NOT have hierarchy or department management access (both return 403)
    r_coo_denied = client.post(
        f"{API}/hierarchy/positions",
        headers=h_coo,
        json={
            "company_id": cid,
            "title": "Sales Team Lead",
            "role_code": "sub_head",
            "department_id": sales_dept_id,
            "parent_position_id": head_pos_id,
        },
    )
    assert r_coo_denied.status_code == 403
    assert (
        client.post(
            f"{API}/departments",
            headers=h_coo,
            json={"name": "COO Dept", "code": "COOD", "company_id": cid},
        ).status_code
        == 403
    )

    # CEO creates the new SubHead position under Sales Head in the blueprint
    r_sub_pos = client.post(
        f"{API}/hierarchy/positions",
        headers=h_ceo,
        json={
            "company_id": cid,
            "title": "Sales Team Lead",
            "role_code": "sub_head",
            "department_id": sales_dept_id,
            "parent_position_id": head_pos_id,
        },
    )
    assert r_sub_pos.status_code == 201, r_sub_pos.text

    # 5. Send invites in REVERSE order: Sales Rep signs up BEFORE Sales Head!
    inv_rep = client.post(
        f"{API}/role-invites",
        headers=h_coo,
        json={"email": "rep@apex.example", "role_code": "employee", "company_id": cid, "position_id": rep_pos_id},
    )
    assert inv_rep.status_code == 201, inv_rep.text
    inv_head = client.post(
        f"{API}/role-invites",
        headers=h_coo,
        json={"email": "head@apex.example", "role_code": "department_head", "company_id": cid, "position_id": head_pos_id},
    )
    assert inv_head.status_code == 201, inv_head.text

    assert client.post(
        f"{API}/auth/signup",
        json={"full_name": "Sales Rep One", "email": "rep@apex.example", "password": "StrongPass@123"},
    ).status_code == 201
    assert client.post(
        f"{API}/auth/signup",
        json={"full_name": "Sales Head One", "email": "head@apex.example", "password": "StrongPass@123"},
    ).status_code == 201

    # Verify automatic hierarchical wiring: Sales Head -> COO, AND Sales Rep -> Sales Head!
    with seeded() as s:
        coo_id = s.scalar(select(Employee.id).join(User).where(User.email == "coo@apex.example"))
        head_id = s.scalar(select(Employee.id).join(User).where(User.email == "head@apex.example"))
        rep_id = s.scalar(select(Employee.id).join(User).where(User.email == "rep@apex.example"))

        head_boss = s.scalar(
            select(ReportingRelationship.reports_to_id).where(
                ReportingRelationship.employee_id == head_id, ReportingRelationship.effective_to.is_(None)
            )
        )
        rep_boss = s.scalar(
            select(ReportingRelationship.reports_to_id).where(
                ReportingRelationship.employee_id == rep_id, ReportingRelationship.effective_to.is_(None)
            )
        )
        assert head_boss == coo_id
        assert rep_boss == head_id
