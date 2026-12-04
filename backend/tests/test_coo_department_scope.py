"""End-to-end tests for department-scoped COO (manager role) invitations, visibility, and notifications."""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select

from app.modules.auth.models import User
from app.modules.auth.service import hash_password
from app.modules.notifications.models import Notification
from app.modules.notifications.reminders import scan
from app.modules.notifications.service import relay_outbox
from app.modules.org.models import Company, CompanyCEO, Department, Employee, ManagerDepartment
from app.modules.rbac.models import Role, UserRole
from app.modules.tasks.loop import loop_employee_ids
from app.modules.tasks.models import Task
from tests.conftest import login

API = "/api/v1"
PW = "Demo@12345!"


def test_coo_department_scope_invites_visibility_and_notifications(client, seeded):
    with seeded() as s:
        co = Company(name="Scope Corp", code="scope", is_active=True)
        s.add(co)
        s.flush()

        dept_a = Department(name="Engineering", code="ENG-SCP", company_id=co.id, self_service=True)
        dept_b = Department(name="Design", code="DES-SCP", company_id=co.id, self_service=True)
        dept_c = Department(name="Finance", code="FIN-SCP", company_id=co.id, self_service=True)
        s.add_all([dept_a, dept_b, dept_c])
        s.flush()

        ceo_u = User(email="ceo@scope.example", password_hash=hash_password(PW), is_active=True)
        emp_a_u = User(email="empa@scope.example", password_hash=hash_password(PW), is_active=True)
        emp_b_u = User(email="empb@scope.example", password_hash=hash_password(PW), is_active=True)
        emp_c_u = User(email="empc@scope.example", password_hash=hash_password(PW), is_active=True)
        s.add_all([ceo_u, emp_a_u, emp_b_u, emp_c_u])
        s.flush()

        ceo_role = s.scalar(select(Role).where(Role.code == "ceo"))
        emp_role = s.scalar(select(Role).where(Role.code == "employee"))
        s.add(UserRole(user_id=ceo_u.id, role_id=ceo_role.id))
        for u in (emp_a_u, emp_b_u, emp_c_u):
            s.add(UserRole(user_id=u.id, role_id=emp_role.id))
        s.add(CompanyCEO(company_id=co.id, user_id=ceo_u.id))

        ceo_emp = Employee(
            user_id=ceo_u.id, employee_code="SCP-CEO", full_name="Scope CEO",
            job_title="CEO", department_id=dept_a.id, company_id=co.id, status="active",
        )
        emp_a = Employee(
            user_id=emp_a_u.id, employee_code="SCP-EA", full_name="Alice Eng",
            job_title="Engineer", department_id=dept_a.id, company_id=co.id, status="active",
        )
        emp_b = Employee(
            user_id=emp_b_u.id, employee_code="SCP-EB", full_name="Bob Design",
            job_title="Designer", department_id=dept_b.id, company_id=co.id, status="active",
        )
        emp_c = Employee(
            user_id=emp_c_u.id, employee_code="SCP-EC", full_name="Carol Finance",
            job_title="Accountant", department_id=dept_c.id, company_id=co.id, status="active",
        )
        s.add_all([ceo_emp, emp_a, emp_b, emp_c])
        s.commit()

        cid = co.id
        da, db_id, dc = dept_a.id, dept_b.id, dept_c.id
        emp_a_id, emp_c_id = emp_a.id, emp_c.id

    h_ceo = login(client, "ceo@scope.example", PW)

    # 1. CEO invites COO overseeing ONLY Engineering & Design (not Finance)
    r_inv = client.post(
        f"{API}/role-invites",
        headers=h_ceo,
        json={
            "email": "coo.ab@scope.example",
            "role_code": "manager",
            "company_id": cid,
            "supervised_department_ids": [da, db_id],
            "post_name": "COO Eng & Design",
        },
    )
    assert r_inv.status_code == 201, r_inv.text
    inv_data = r_inv.json()
    assert sorted(inv_data["supervised_department_ids"]) == sorted([da, db_id])
    assert {d["id"] for d in inv_data["supervised_departments"]} == {da, db_id}

    # COO signs up -> supervised departments are attached automatically
    r_su = client.post(
        f"{API}/auth/signup",
        json={"full_name": "COO Scope AB", "email": "coo.ab@scope.example", "password": "StrongPass@123"},
    )
    assert r_su.status_code == 201, r_su.text
    h_coo = login(client, "coo.ab@scope.example", "StrongPass@123")

    me_coo = client.get(f"{API}/auth/me", headers=h_coo).json()
    coo_user_id = me_coo["user"]["id"]
    coo_emp_id = me_coo["employee"]["id"]
    assert sorted(me_coo["employee"]["supervised_department_ids"]) == sorted([da, db_id])

    with seeded() as s:
        md_rows = s.scalars(
            select(ManagerDepartment.department_id).where(ManagerDepartment.employee_id == coo_emp_id)
        ).all()
        assert sorted(md_rows) == sorted([da, db_id])

    # 2. COO can invite into Engineering (da), NOT Finance (dc)
    r_ok_inv = client.post(
        f"{API}/role-invites",
        headers=h_coo,
        json={"email": "neweng@scope.example", "role_code": "employee", "company_id": cid, "department_id": da},
    )
    assert r_ok_inv.status_code == 201, r_ok_inv.text

    r_denied_inv = client.post(
        f"{API}/role-invites",
        headers=h_coo,
        json={"email": "newfin@scope.example", "role_code": "employee", "company_id": cid, "department_id": dc},
    )
    assert r_denied_inv.status_code == 403

    # CEO sends an invite in Finance (dc); COO must NOT see it in GET /role-invites
    r_ceo_fin_inv = client.post(
        f"{API}/role-invites",
        headers=h_ceo,
        json={"email": "finhead@scope.example", "role_code": "department_head", "company_id": cid, "department_id": dc},
    )
    assert r_ceo_fin_inv.status_code == 201
    fin_inv_id = r_ceo_fin_inv.json()["id"]

    coo_invites = client.get(f"{API}/role-invites", headers=h_coo).json()
    coo_invite_emails = {i["email"] for i in coo_invites}
    assert "neweng@scope.example" in coo_invite_emails
    assert "finhead@scope.example" not in coo_invite_emails
    assert client.post(f"{API}/role-invites/{fin_inv_id}/resend", headers=h_coo).status_code == 403
    assert client.delete(f"{API}/role-invites/{fin_inv_id}", headers=h_coo).status_code == 403

    # 3. Employee directory isolation: COO sees Alice & Bob, NOT Carol
    emps_coo = client.get(f"{API}/employees", headers=h_coo, params={"page_size": 50}).json()["items"]
    emp_names = {e["full_name"] for e in emps_coo}
    assert "Alice Eng" in emp_names
    assert "Bob Design" in emp_names
    assert "Carol Finance" not in emp_names

    # 4. Projects, Tasks, Recent Activity, Loop & Notification isolation
    due_task_date = (date.today() + timedelta(days=1)).isoformat()
    end_future = (date.today() + timedelta(days=5)).isoformat()

    r_proj_a = client.post(
        f"{API}/projects",
        headers=h_ceo,
        json={"name": "Eng Revamp", "company_id": cid, "department_id": da, "assignee_id": emp_a_id, "ends_on": end_future},
    )
    assert r_proj_a.status_code in (200, 201), r_proj_a.text
    proj_a_id = r_proj_a.json()["id"]

    r_proj_c = client.post(
        f"{API}/projects",
        headers=h_ceo,
        json={"name": "Finance Audit", "company_id": cid, "department_id": dc, "assignee_id": emp_c_id, "ends_on": end_future},
    )
    assert r_proj_c.status_code in (200, 201), r_proj_c.text
    proj_c_id = r_proj_c.json()["id"]

    # Create Task A in Engineering & Task C in Finance (each linked to its project)
    r_ta = client.post(
        f"{API}/tasks",
        headers=h_ceo,
        json={
            "title": "Build API Gateway",
            "description": "Implement the Engineering API gateway endpoints.",
            "assignee_id": emp_a_id,
            "project_id": proj_a_id,
            "company_id": cid,
            "priority": "high",
            "due_date": due_task_date,
        },
    )
    assert r_ta.status_code == 201, r_ta.text
    task_a = r_ta.json()["tasks"][0]
    assert task_a["department_id"] == da

    r_tc = client.post(
        f"{API}/tasks",
        headers=h_ceo,
        json={
            "title": "Prepare Tax Ledger",
            "description": "Audit the Finance tax ledger entries.",
            "assignee_id": emp_c_id,
            "project_id": proj_c_id,
            "company_id": cid,
            "priority": "high",
            "due_date": due_task_date,
        },
    )
    assert r_tc.status_code == 201, r_tc.text
    task_c = r_tc.json()["tasks"][0]
    assert task_c["department_id"] == dc

    # Task visibility: COO sees Task A only; Task C returns 404
    tasks_coo = client.get(f"{API}/tasks", headers=h_coo).json()["items"]
    task_ids = {t["id"] for t in tasks_coo}
    assert task_a["id"] in task_ids
    assert task_c["id"] not in task_ids
    assert client.get(f"{API}/tasks/{task_a['id']}", headers=h_coo).status_code == 200
    assert client.get(f"{API}/tasks/{task_c['id']}", headers=h_coo).status_code == 404

    # Task loop: COO is in Task A loop, NOT Task C loop
    with seeded() as s:
        ta_row = s.get(Task, task_a["id"])
        tc_row = s.get(Task, task_c["id"])
        assert ta_row is not None and tc_row is not None
        assert coo_emp_id in loop_employee_ids(s, ta_row)
        assert coo_emp_id not in loop_employee_ids(s, tc_row)

    # Project visibility: COO sees Eng Revamp, NOT Finance Audit
    projs_coo = client.get(f"{API}/projects", headers=h_coo).json()
    proj_ids = {p["id"] for p in projs_coo}
    assert proj_a_id in proj_ids
    assert proj_c_id not in proj_ids
    assert client.get(f"{API}/projects/{proj_c_id}", headers=h_coo).status_code == 404

    # Recent activity isolation: COO sees Build API Gateway, NOT Prepare Tax Ledger
    recent = client.get(f"{API}/reports/recent-activity", headers=h_coo).json()
    recent_titles = {(a.get("task_title") or a.get("project_name") or "") for a in recent}
    assert "Build API Gateway" in recent_titles
    assert "Prepare Tax Ledger" not in recent_titles
    assert "Finance Audit" not in recent_titles

    # Trigger deadline overdue scan & relay outbox, then verify notification isolation!
    with seeded() as s:
        scan(s, now=datetime.now(UTC).replace(tzinfo=None) + timedelta(days=3))
        relay_outbox(s)
        s.commit()

        coo_notifs = s.scalars(
            select(Notification).where(Notification.user_id == coo_user_id)
        ).all()
        notif_tasks = {n.task_id for n in coo_notifs if n.task_id is not None}
        notif_events = {(n.task_id, n.event_type) for n in coo_notifs}
        assert task_a["id"] in notif_tasks
        assert task_c["id"] not in notif_tasks
        assert (task_a["id"], "TASK_OVERDUE") in notif_events
        assert (task_c["id"], "TASK_OVERDUE") not in notif_events

    # Also test adding a comment on Task C & Task A: only Task A notifies COO
    assert client.post(
        f"{API}/tasks/{task_a['id']}/comments",
        headers=h_ceo,
        json={"body": "Checking API Gateway progress"},
    ).status_code == 201
    assert client.post(
        f"{API}/tasks/{task_c['id']}/comments",
        headers=h_ceo,
        json={"body": "Checking Tax Ledger progress"},
    ).status_code == 201

    with seeded() as s:
        relay_outbox(s)
        s.commit()
        coo_comment_tasks = set(
            s.scalars(
                select(Notification.task_id).where(
                    Notification.user_id == coo_user_id,
                    Notification.event_type == "COMMENT_ADDED",
                )
            ).all()
        )
        assert task_a["id"] in coo_comment_tasks
        assert task_c["id"] not in coo_comment_tasks
