"""End-to-end verification for:
1. In-loop heads (SubHead, Department Head, Manager/COO, Project Head) approving overdue delay reasons & reassigning deadlines.
2. Broadcast notifications + emails ("New deadline date ... is provided to ... from ...") to employee, loop, CEO, and Founder (company-isolated).
3. Per-employee missed-deadline counter & detailed miss history accessible to both employees (/me/deadline-misses) and loop/CEO/Founder.
"""

from datetime import date, datetime, time, timedelta

from sqlalchemy import select

from app.core import clock
from app.modules.auth.models import User
from app.modules.auth.service import hash_password
from app.modules.notifications import service as notif_service
from app.modules.notifications.models import EmailLog, Notification
from app.modules.org.models import Company, Department, DepartmentHead, Employee, ReportingRelationship
from app.modules.rbac.models import Role, UserRole
from tests.conftest import PASSWORD, login

from .helpers import ABC, API, FE, eid, make


def _relay(seeded):
    with seeded() as s:
        notif_service.relay_outbox(s)
        s.commit()


def _create_subhead(seeded, dept_id: int, company_id: int, manager_emp_id: int, email: str = "devsubhead@demo.example.com") -> int:
    with seeded() as s:
        u = User(email=email, password_hash=hash_password(PASSWORD), is_active=True)
        s.add(u)
        s.flush()
        emp = Employee(
            user_id=u.id,
            employee_code="EMP-9001",
            full_name="Dev SubHead",
            job_title="Engineering Sub Head",
            department_id=dept_id,
            company_id=company_id,
            status="active",
        )
        s.add(emp)
        s.flush()
        role = s.scalar(select(Role).where(Role.code == "sub_head"))
        s.add(UserRole(user_id=u.id, role_id=role.id))
        s.add(DepartmentHead(department_id=dept_id, employee_id=emp.id, role="sub_head"))
        s.add(ReportingRelationship(employee_id=emp.id, reports_to_id=manager_emp_id, relation_type="primary"))
        s.commit()
        return emp.id


def _delay_payload(reason: str, expected: date) -> dict:
    return {
        "reason": reason,
        "work_completed": "Built core API handlers",
        "remaining_work": "Write integration tests",
        "progress_pct": 65,
        "expected_date": str(expected),
    }


def test_in_loop_heads_and_subhead_can_approve_and_reassign_deadline(client, as_user, seeded):
    abc_id = eid(seeded, ABC)
    with seeded() as s:
        abc = s.get(Employee, abc_id)
        dept_id = abc.department_id
        company_id = abc.company_id
        devhead_id = eid(seeded, "EMP-0004")

    _create_subhead(seeded, dept_id=dept_id, company_id=company_id, manager_emp_id=devhead_id)

    due1 = date.today() + timedelta(days=3)
    task = make(client, as_user, seeded, who="owner", assignee=ABC, due_date=str(due1))
    tid = task["id"]

    # Move past due1 so task becomes overdue
    clock.freeze(datetime.combine(due1 + timedelta(days=1), time(10, 0)))

    r = client.post(
        f"{API}/tasks/{tid}/delay-reasons",
        headers=as_user("abc"),
        json=_delay_payload("Upstream webhook schema changed late", due1 + timedelta(days=5)),
    )
    assert r.status_code == 201, r.text
    reason_id = r.json()["delay"]["items"][0]["id"]

    # Out-of-loop department head (hrhead) cannot approve or reassign
    forbid = client.post(
        f"{API}/delay-reasons/{reason_id}/review",
        headers=as_user("hrhead"),
        json={"decision": "revised_deadline_approved", "due_date": str(due1 + timedelta(days=6)), "comment": "Not my team"},
    )
    assert forbid.status_code in (403, 404)

    # In-loop SubHead CAN approve and assign new deadline
    new_due = due1 + timedelta(days=6)
    ok_sub = client.post(
        f"{API}/delay-reasons/{reason_id}/review",
        headers=login(client, "devsubhead@demo.example.com"),
        json={"decision": "revised_deadline_approved", "due_date": str(new_due), "comment": "Approved by sub head"},
    )
    assert ok_sub.status_code == 200, ok_sub.text

    detail = client.get(f"{API}/tasks/{tid}", headers=as_user("owner")).json()
    assert detail["due_at"][:10] == str(new_due)
    assert detail["deadline"]["extension_count"] == 1
    assert detail["deadline"]["history"][-1]["was_overdue"] is True
    assert detail["deadline"]["history"][-1]["delay_reason"] == "Upstream webhook schema changed late"
    assert detail["delay"]["items"][0]["new_due_at"][:10] == str(new_due)
    assert detail["delay"]["items"][0]["approved_by"] == "Dev SubHead"


def test_reassigned_deadline_notifies_loop_ceo_and_founder_in_same_company(client, as_user, seeded):
    abc_id = eid(seeded, ABC)
    with seeded() as s:
        abc = s.get(Employee, abc_id)
        dept_id = abc.department_id
        company_id = abc.company_id
        devhead_id = eid(seeded, "EMP-0004")

        # Add an unrelated Founder & Company to verify isolation on ROLE:owner
        other_u = User(email="otherfounder@otherco.com", password_hash=hash_password(PASSWORD), is_active=True)
        s.add(other_u)
        s.flush()
        owner_role = s.scalar(select(Role).where(Role.code == "owner"))
        s.add(UserRole(user_id=other_u.id, role_id=owner_role.id))
        other_co = Company(
            code="OTH",
            name="Other Co",
            founder_id=other_u.id,
            is_active=True,
        )
        s.add(other_co)
        s.flush()
        other_dept = Department(company_id=other_co.id, code="OTH-ENG", name="Other Eng", is_active=True)
        s.add(other_dept)
        s.flush()
        s.add(
            Employee(
                user_id=other_u.id,
                employee_code="OTH-0001",
                full_name="Other Founder",
                job_title="Founder",
                department_id=other_dept.id,
                company_id=other_co.id,
                status="active",
            )
        )
        s.commit()

    _create_subhead(seeded, dept_id=dept_id, company_id=company_id, manager_emp_id=devhead_id)

    due1 = date.today() + timedelta(days=3)
    task = make(client, as_user, seeded, who="owner", assignee=ABC, due_date=str(due1))
    tid = task["id"]

    clock.freeze(datetime.combine(due1 + timedelta(days=1), time(11, 0)))
    reason_text = "Database index rebuild took longer"
    r = client.post(
        f"{API}/tasks/{tid}/delay-reasons",
        headers=as_user("abc"),
        json=_delay_payload(reason_text, due1 + timedelta(days=4)),
    )
    assert r.status_code == 201, r.text
    reason_id = r.json()["delay"]["items"][0]["id"]

    new_due = due1 + timedelta(days=7)
    res = client.post(
        f"{API}/delay-reasons/{reason_id}/review",
        headers=as_user("devhead"),
        json={"decision": "revised_deadline_approved", "due_date": str(new_due), "comment": "Granted 4 extra days"},
    )
    assert res.status_code == 200, res.text

    _relay(seeded)

    with seeded() as s:
        notifs = s.execute(
            select(User.email, Notification)
            .join(Notification, Notification.user_id == User.id)
            .where(Notification.event_type == "TASK_DEADLINE_CHANGED", Notification.task_id == tid)
        ).all()
        emails = s.execute(
            select(User.email, EmailLog)
            .join(EmailLog, EmailLog.to_user_id == User.id)
            .join(Notification, Notification.id == EmailLog.notification_id)
            .where(Notification.event_type == "TASK_DEADLINE_CHANGED", Notification.task_id == tid)
        ).all()

    notif_by_prefix = {email.split("@")[0]: n for email, n in notifs}
    email_by_prefix = {email.split("@")[0]: e for email, e in emails}

    # Employee + SubHead + Manager + CEO + Tenant Founder all notified; actor(devhead), unrelated hrhead & otherfounder excluded
    for expected in ("abc", "devsubhead", "manager", "ceo", "owner"):
        assert expected in notif_by_prefix, f"Missing notification for {expected}: {list(notif_by_prefix)}"
        assert expected in email_by_prefix, f"Missing email for {expected}: {list(email_by_prefix)}"

    assert "hrhead" not in notif_by_prefix
    assert "otherfounder" not in notif_by_prefix

    sample_notif = notif_by_prefix["owner"]
    assert "New deadline date" in sample_notif.body
    assert "is provided to" in sample_notif.body
    assert reason_text in sample_notif.body

    sample_email = email_by_prefix["ceo"]
    assert "New Deadline Assigned" in sample_email.subject
    assert "New deadline date" in sample_email.body_text
    assert reason_text in sample_email.body_text


def test_deadline_miss_counter_and_history_for_employee_and_leadership(client, as_user, seeded):
    abc_id = eid(seeded, ABC)
    fe_id = eid(seeded, FE)

    due1 = date.today() + timedelta(days=2)
    task = make(client, as_user, seeded, who="owner", assignee=ABC, due_date=str(due1))
    tid = task["id"]

    # Miss #1 (deadline version 1)
    clock.freeze(datetime.combine(due1 + timedelta(days=1), time(9, 30)))
    r1 = client.post(
        f"{API}/tasks/{tid}/delay-reasons",
        headers=as_user("abc"),
        json=_delay_payload("Initial API dependency delayed", due1 + timedelta(days=3)),
    )
    assert r1.status_code == 201, r1.text
    reason1_id = r1.json()["delay"]["items"][0]["id"]

    # Clarification requested + update on same version must NOT double-count
    clar = client.post(
        f"{API}/delay-reasons/{reason1_id}/review",
        headers=as_user("manager"),
        json={"decision": "clarification_requested", "comment": "Need concrete ETA"},
    )
    assert clar.status_code == 200, clar.text

    r1_upd = client.post(
        f"{API}/tasks/{tid}/delay-reasons",
        headers=as_user("abc"),
        json=_delay_payload("Vendor confirmed delivery tomorrow", due1 + timedelta(days=4)),
    )
    assert r1_upd.status_code == 201, r1_upd.text
    reason1_upd_id = r1_upd.json()["delay"]["items"][0]["id"]

    me_mid = client.get(f"{API}/me/deadline-misses", headers=as_user("abc")).json()
    assert me_mid["total_misses"] == 1

    # Approve & reassign to due2
    due2 = due1 + timedelta(days=4)
    appr = client.post(
        f"{API}/delay-reasons/{reason1_upd_id}/review",
        headers=as_user("devhead"),
        json={"decision": "revised_deadline_approved", "due_date": str(due2), "comment": "New target set"},
    )
    assert appr.status_code == 200, appr.text

    # Miss #2 on the newly reassigned deadline (deadline version 2)
    clock.freeze(datetime.combine(due2 + timedelta(days=1), time(10, 15)))
    r2 = client.post(
        f"{API}/tasks/{tid}/delay-reasons",
        headers=as_user("abc"),
        json=_delay_payload("Load testing exposed memory leak", due2 + timedelta(days=3)),
    )
    assert r2.status_code == 201, r2.text

    # Employee sees their own full history (2 misses, reasons, approver, new deadline date)
    me_hist = client.get(f"{API}/me/deadline-misses", headers=as_user("abc"))
    assert me_hist.status_code == 200, me_hist.text
    me_data = me_hist.json()
    assert me_data["total_misses"] == 2
    assert me_data["revised_deadlines_count"] == 1
    assert len(me_data["items"]) == 2
    v1_item = [x for x in me_data["items"] if x["deadline_version"] == 1][0]
    v2_item = [x for x in me_data["items"] if x["deadline_version"] == 2][0]
    assert v1_item["new_due_at"][:10] == str(due2)
    assert v1_item["reviewed_by"] is not None
    assert "Load testing exposed memory leak" in (v2_item["reason"] or "")

    # Loop members, CEO, and Founder can all inspect summary and abc's detailed miss history
    for role_user in ("devhead", "manager", "ceo", "owner"):
        summ = client.get(f"{API}/deadline-misses/summary", headers=as_user(role_user))
        assert summ.status_code == 200, f"{role_user} summary failed: {summ.text}"
        abc_rows = [row for row in summ.json() if row["employee_id"] == abc_id]
        assert len(abc_rows) == 1
        assert abc_rows[0]["total_misses"] == 2

        det = client.get(f"{API}/employees/{abc_id}/deadline-misses", headers=as_user(role_user))
        assert det.status_code == 200, f"{role_user} detail failed: {det.text}"
        assert det.json()["total_misses"] == 2

    # Out-of-loop HR Head cannot view Engineering employee's misses; abc cannot view fellow employee FE's misses
    assert client.get(f"{API}/employees/{abc_id}/deadline-misses", headers=as_user("hrhead")).status_code in (403, 404)
    assert client.get(f"{API}/employees/{fe_id}/deadline-misses", headers=as_user("abc")).status_code in (403, 404)
