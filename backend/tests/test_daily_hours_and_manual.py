"""End-to-end verification for daily hours tracking, Start/Pause/End, averages, manual daily entries, and team visibility."""

from datetime import date, timedelta

from sqlalchemy import select

from app.modules.auth.models import User
from app.modules.auth.service import hash_password
from app.modules.org.models import DepartmentHead, Employee, ReportingRelationship
from app.modules.rbac.models import Role, UserRole
from tests.conftest import PASSWORD, login

from .helpers import ABC, API, HR1, at, do, eid, make, ok


def _create_subhead(seeded, dept_id: int, company_id: int, manager_emp_id: int, email: str = "subhead_time@demo.example.com") -> int:
    with seeded() as s:
        u = User(email=email, password_hash=hash_password(PASSWORD), is_active=True)
        s.add(u)
        s.flush()
        emp = Employee(
            user_id=u.id,
            employee_code="EMP-9100",
            full_name="Eng SubHead",
            job_title="Sub Head",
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


def test_task_start_pause_end_and_multi_day_average_hours(client, as_user, seeded):
    at(0)
    t = make(client, as_user, seeded, who="owner", assignee=ABC)
    tid = t["id"]

    # Day 1: 2h work (1h before pause + 1h before stop)
    d1 = ok(client, as_user, "abc", tid, "start")
    assert d1["timer_running"] is True
    at(60)
    d2 = ok(client, as_user, "abc", tid, "pause")
    assert d2["timer_running"] is False
    assert d2["time"]["active_seconds"] == 3600

    at(120)
    ok(client, as_user, "abc", tid, "start")
    at(180)
    d3 = ok(client, as_user, "abc", tid, "stop")
    assert d3["time"]["active_seconds"] == 7200
    assert d3["time"]["today_seconds"] == 7200
    assert d3["time"]["days_worked"] == 1
    assert d3["time"]["avg_daily_seconds"] == 7200

    # Day 2 (+24h): 4h work -> total 6h across 2 days -> avg 3h/day (10800s)
    at(24 * 60)
    ok(client, as_user, "abc", tid, "start")
    at(24 * 60 + 240)
    d4 = ok(client, as_user, "abc", tid, "stop")
    assert d4["time"]["active_seconds"] == 6 * 3600
    assert d4["time"]["today_seconds"] == 4 * 3600
    assert d4["time"]["days_worked"] == 2
    assert d4["time"]["avg_daily_seconds"] == 3 * 3600


def test_project_timer_manual_daily_hours_and_team_visibility(client, as_user, seeded):
    at(0)
    abc_id = eid(seeded, ABC)
    hr1_id = eid(seeded, HR1)
    with seeded() as s:
        abc = s.get(Employee, abc_id)
        dept_id = abc.department_id
        company_id = abc.company_id
        devhead_id = eid(seeded, "EMP-0004")

    _create_subhead(seeded, dept_id=dept_id, company_id=company_id, manager_emp_id=devhead_id)

    # Create a project with ABC on the team
    pr_res = client.post(
        f"{API}/projects",
        headers=as_user("owner"),
        json={
            "name": "Daily Time Portal",
            "ends_on": str(date.today() + timedelta(days=10)),
            "assignee_id": abc_id,
            "member_ids": [abc_id],
        },
    )
    assert pr_res.status_code == 201, pr_res.text
    pid = pr_res.json()["id"]

    # Create a task inside the project assigned to ABC
    task = make(client, as_user, seeded, who="owner", assignee=ABC, project_id=pid, title="API Integration")
    tid = task["id"]

    # 1. Start / Pause / End directly on Project (1 hour)
    assert client.post(f"{API}/projects/{pid}/start", headers=as_user("abc"), json={}).status_code == 200
    at(60)
    assert client.post(f"{API}/projects/{pid}/stop", headers=as_user("abc"), json={}).status_code == 200

    # 2. Employee forgot timer on Task -> submits Manual Today Hours (2h 30m = 9000s)
    manual_task = client.post(
        f"{API}/time/manual-daily",
        headers=as_user("abc"),
        json={"task_id": tid, "hours": 2, "minutes": 30, "note": "Built and verified daily time endpoint"},
    )
    assert manual_task.status_code == 201, manual_task.text
    assert manual_task.json()["source"] == "manual"
    assert manual_task.json()["seconds"] == 9000

    # Validation: >16h rejected cleanly; non-assignee cannot submit manual hours for someone else's task
    assert client.post(
        f"{API}/time/manual-daily",
        headers=as_user("abc"),
        json={"task_id": tid, "hours": 17, "minutes": 0, "note": "Too long entry"},
    ).status_code == 422
    assert client.post(
        f"{API}/time/manual-daily",
        headers=as_user("hr1"),
        json={"task_id": tid, "hours": 1, "minutes": 0, "note": "Not my task"},
    ).status_code in (403, 404)

    # Project detail rolls up timer (1h) + manual task (2.5h) = 3.5h (12600s) today & total
    pr_det = client.get(f"{API}/projects/{pid}", headers=as_user("owner")).json()
    assert pr_det["time"]["today_seconds"] == 12600
    assert pr_det["time"]["total_seconds"] == 12600
    assert pr_det["time"]["timer_seconds"] == 3600
    assert pr_det["time"]["manual_seconds"] == 9000
    assert pr_det["time"]["by_employee"][0]["employee_id"] == abc_id
    assert pr_det["time"]["by_employee"][0]["today_seconds"] == 12600

    # HR1 logs 1h on an HR task
    hr_task = make(client, as_user, seeded, who="owner", assignee=HR1, title="HR Policy Review")
    assert client.post(
        f"{API}/time/manual-daily",
        headers=as_user("hr1"),
        json={"task_id": hr_task["id"], "hours": 1, "minutes": 0, "note": "Drafted HR checklist"},
    ).status_code == 201

    # Visibility on /time/daily-summary:
    # a) Employee (abc) sees ONLY self (3.5h today)
    abc_sum = client.get(f"{API}/time/daily-summary", headers=as_user("abc")).json()
    assert [e["employee_id"] for e in abc_sum["employees"]] == [abc_id]
    assert abc_sum["employees"][0]["today_seconds"] == 12600
    assert abc_sum["employees"][0]["today_timer_seconds"] == 3600
    assert abc_sum["employees"][0]["today_manual_seconds"] == 9000

    # b) SubHead & Dept Head see Engineering (abc) but NOT HR (hr1)
    for leader_hdr in (login(client, "subhead_time@demo.example.com"), as_user("devhead")):
        ds = client.get(f"{API}/time/daily-summary", headers=leader_hdr).json()
        seen_ids = {e["employee_id"] for e in ds["employees"]}
        assert abc_id in seen_ids
        assert hr1_id not in seen_ids
        abc_row = next(e for e in ds["employees"] if e["employee_id"] == abc_id)
        assert abc_row["today_seconds"] == 12600
        assert len(abc_row["today_breakdown"]) == 2

    # c) CEO and Founder (owner) see BOTH abc (3.5h) and hr1 (1h)
    for exec_user in ("ceo", "owner"):
        es = client.get(f"{API}/time/daily-summary", headers=as_user(exec_user)).json()
        by_id = {e["employee_id"]: e for e in es["employees"]}
        assert by_id[abc_id]["today_seconds"] == 12600
        assert by_id[hr1_id]["today_seconds"] == 3600

    # Same-day manual entry can be deleted cleanly by the employee
    log_id = manual_task.json()["id"]
    assert client.delete(f"{API}/time/logs/{log_id}", headers=as_user("abc")).status_code == 204
    after_del = client.get(f"{API}/time/daily-summary", headers=as_user("abc")).json()
    assert after_del["employees"][0]["today_seconds"] == 3600
