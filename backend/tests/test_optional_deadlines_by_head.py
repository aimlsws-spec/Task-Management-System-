"""Tests for optional deadlines for Founder/CEO/COO -> Head sets initial deadline before Employee receives Task/Project."""

from datetime import date, timedelta

from .helpers import ABC, API, DEVHEAD, FE, HRHEAD, MANAGER, SUPPORT, eid
from .test_notifications import by_user, relay


def _future(days: int = 7) -> str:
    return str(date.today() + timedelta(days=days))


def test_task_without_deadline_held_until_head_sets_it(client, as_user, seeded):
    """CEO assigns ABC without a deadline -> DEVHEAD notified -> ABC blind until DEVHEAD sets deadline."""
    abc_id = eid(seeded, ABC)
    r = client.post(
        f"{API}/tasks",
        headers=as_user("ceo"),
        json={
            "title": "Build SSO login flow",
            "description": "Implement OAuth callback and token refresh.",
            "assignee_id": abc_id,
            "priority": "high",
            "due_date": None,
        },
    )
    assert r.status_code == 201, r.text
    task = r.json()["task"]
    tid = task["id"]
    assert task["due_at"] is None
    assert task["deadline_pending"] is True

    relay(seeded)
    assert "devhead" in by_user(seeded, "TASK_DEADLINE_NEEDED")
    assert "abc" not in by_user(seeded, "TASK_CREATED")

    # Employee cannot see the task or list it before deadline is set
    assert client.get(f"{API}/tasks/{tid}", headers=as_user("abc")).status_code == 404
    listed_for_emp = client.get(f"{API}/tasks", headers=as_user("abc")).json()["items"]
    assert all(x["id"] != tid for x in listed_for_emp)

    # Department Head sees it with `set_deadline` action and sets the deadline
    head_view = client.get(f"{API}/tasks/{tid}", headers=as_user("devhead")).json()
    assert "set_deadline" in head_view["allowed_actions"]
    assert "start" not in head_view["allowed_actions"]

    r2 = client.post(
        f"{API}/tasks/{tid}/set-deadline",
        headers=as_user("devhead"),
        json={"due_date": _future(5), "reason": "Scheduled for Friday release"},
    )
    assert r2.status_code == 200, r2.text
    updated = r2.json()["task"]
    assert updated["due_at"] is not None
    assert updated["original_due_at"] is not None
    assert updated["deadline_pending"] is False
    assert updated["deadline"]["version"] == 1

    relay(seeded)
    assert "abc" in by_user(seeded, "TASK_CREATED")
    assert "ceo" in by_user(seeded, "TASK_DEADLINE_SET")
    assert "owner" in by_user(seeded, "TASK_DEADLINE_SET")

    # Employee can now see and work on the task
    emp_view = client.get(f"{API}/tasks/{tid}", headers=as_user("abc"))
    assert emp_view.status_code == 200
    assert "start" in emp_view.json()["allowed_actions"]


def test_task_deadline_head_precedence_explicit_then_project_then_dept_then_direct_head(client, as_user, seeded):
    """Explicit Task Head overrides Dept Head; direct manager handles head-less department (Support -> Manager)."""
    abc_id = eid(seeded, ABC)
    hrhead_id = eid(seeded, HRHEAD)
    sup_id = eid(seeded, SUPPORT)

    # 1. Explicit Task Head on ABC (HRHEAD overrides ABC's DEVHEAD)
    r1 = client.post(
        f"{API}/tasks",
        headers=as_user("owner"),
        json={
            "title": "Cross-team onboarding audit",
            "description": "Audit permissions and checklist.",
            "assignee_id": abc_id,
            "head_employee_id": hrhead_id,
            "priority": "medium",
        },
    )
    assert r1.status_code == 201, r1.text
    tid1 = r1.json()["task"]["id"]
    relay(seeded)
    needed1 = by_user(seeded, "TASK_DEADLINE_NEEDED")
    assert "hrhead" in needed1
    assert "devhead" not in needed1

    # 2. COO (manager) creates task for Support (head-less SUP dept, reports to Manager) without deadline
    r2 = client.post(
        f"{API}/tasks",
        headers=as_user("ceo"),
        json={
            "title": "Resolve escalated ticket queue",
            "description": "Clear priority P1 queue.",
            "assignee_id": sup_id,
            "priority": "critical",
        },
    )
    assert r2.status_code == 201, r2.text
    tid2 = r2.json()["task"]["id"]
    relay(seeded)
    needed2 = by_user(seeded, "TASK_DEADLINE_NEEDED")
    assert "manager" in needed2

    # Manager sets Support's task deadline -> Support now sees it
    assert client.get(f"{API}/tasks/{tid2}", headers=as_user("support1")).status_code == 404
    assert client.post(f"{API}/tasks/{tid2}/set-deadline", headers=as_user("manager"), json={"due_date": _future(3), "reason": ""}).status_code == 200
    assert client.get(f"{API}/tasks/{tid2}", headers=as_user("support1")).status_code == 200
    assert tid1 != tid2


def test_department_head_still_must_supply_deadline_on_task_and_project(client, as_user, seeded):
    abc_id = eid(seeded, ABC)
    r_task = client.post(
        f"{API}/tasks",
        headers=as_user("devhead"),
        json={"title": "Dept head must pass due date", "description": "Testing rule.", "assignee_id": abc_id, "priority": "medium"},
    )
    assert r_task.status_code == 422
    assert r_task.json()["code"] == "DEADLINE_REQUIRED"

    r_proj = client.post(
        f"{API}/projects",
        headers=as_user("devhead"),
        json={"name": "Dept project no deadline", "head_employee_id": eid(seeded, DEVHEAD)},
    )
    assert r_proj.status_code == 422
    assert r_proj.json()["code"] == "DEADLINE_REQUIRED"


def test_project_without_deadline_held_until_head_sets_it(client, as_user, seeded):
    """Owner/CEO/COO creates project without deadline -> Project Head gets PROJECT_DEADLINE_NEEDED -> team sees only after Head sets ends_on."""
    abc_id = eid(seeded, ABC)
    fe_id = eid(seeded, FE)
    devhead_id = eid(seeded, DEVHEAD)

    r = client.post(
        f"{API}/projects",
        headers=as_user("manager"),  # COO / Manager can also omit deadline
        json={
            "name": "Q4 Mobile Rewrite",
            "expected_result": "Ship iOS and Android beta",
            "head_employee_id": devhead_id,
            "qa_employee_id": fe_id,
            "assignee_id": abc_id,
            "member_ids": [abc_id],
            "ends_on": None,
        },
    )
    assert r.status_code == 201, r.text
    proj = r.json()
    pid = proj["id"]
    assert proj["ends_on"] is None
    assert proj["deadline_pending"] is True

    relay(seeded)
    assert "devhead" in by_user(seeded, "PROJECT_DEADLINE_NEEDED")
    assert "abc" not in by_user(seeded, "PROJECT_MEMBER_ADDED")
    assert "frontend" not in by_user(seeded, "PROJECT_QA_NAMED")

    # Team member & QA cannot see the project until Head sets deadline
    assert client.get(f"{API}/projects/{pid}", headers=as_user("abc")).status_code == 404
    assert client.get(f"{API}/projects/{pid}", headers=as_user("frontend")).status_code == 404
    assert all(p["id"] != pid for p in client.get(f"{API}/projects", headers=as_user("abc")).json())

    # Head sees the project and sets the deadline
    head_proj = client.get(f"{API}/projects/{pid}", headers=as_user("devhead"))
    assert head_proj.status_code == 200
    assert head_proj.json()["can_set_deadline"] is True

    ends = _future(14)
    r_set = client.post(f"{API}/projects/{pid}/set-deadline", headers=as_user("devhead"), json={"ends_on": ends})
    assert r_set.status_code == 200, r_set.text
    released = r_set.json()
    assert released["ends_on"] == ends
    assert released["deadline_pending"] is False

    relay(seeded)
    assert "abc" in by_user(seeded, "PROJECT_MEMBER_ADDED")
    assert "frontend" in by_user(seeded, "PROJECT_QA_NAMED")
    assert "ceo" in by_user(seeded, "PROJECT_DEADLINE_SET")
    assert "owner" in by_user(seeded, "PROJECT_DEADLINE_SET")

    # Team & QA now have full access
    assert client.get(f"{API}/projects/{pid}", headers=as_user("abc")).status_code == 200
    assert client.get(f"{API}/projects/{pid}", headers=as_user("frontend")).status_code == 200


def test_omitting_deadline_when_no_head_exists_returns_422(client, as_user, seeded):
    from sqlalchemy import delete
    from app.modules.org.models import ReportingRelationship

    r_proj = client.post(f"{API}/projects", headers=as_user("owner"), json={"name": "Headless project"})
    assert r_proj.status_code == 422
    assert r_proj.json()["code"] == "DEADLINE_HEAD_REQUIRED"

    sup_id = eid(seeded, SUPPORT)
    with seeded() as s:
        s.execute(delete(ReportingRelationship).where(ReportingRelationship.employee_id == sup_id))
        s.commit()

    wl = client.get(f"{API}/workload", headers=as_user("ceo")).json()
    by_id = {row["employee_id"]: row for row in wl}
    assert by_id[sup_id]["has_head"] is False
    assert by_id[eid(seeded, ABC)]["has_head"] is True

    r_task = client.post(
        f"{API}/tasks",
        headers=as_user("ceo"),
        json={"title": "Headless task", "description": "No dept head or manager", "assignee_id": sup_id, "priority": "low"},
    )
    assert r_task.status_code == 422
    assert r_task.json()["code"] == "DEADLINE_HEAD_REQUIRED"


def test_top_level_or_direct_to_ceo_employee_requires_deadline_from_leadership(client, as_user, seeded):
    """Employee moved to Top Level (reports_to=None) OR directly under CEO/Founder has NO intermediate Head,
    even if their department has a Dept Head -> has_head=False and CEO/Founder must supply a deadline."""
    abc_id = eid(seeded, ABC)
    ceo_id = eid(seeded, "EMP-0002")

    # 1. Move ABC (who is in DEV dept WITH devhead!) to Top Level (reports_to_id = None) via hierarchy API
    r_top = client.post(
        f"{API}/hierarchy/relationships",
        headers=as_user("ceo"),
        json={"employee_id": abc_id, "reports_to_id": None},
    )
    assert r_top.status_code == 204, r_top.text

    wl = client.get(f"{API}/workload", headers=as_user("ceo")).json()
    by_id = {row["employee_id"]: row for row in wl}
    assert by_id[abc_id]["has_head"] is False

    # Omitting deadline as CEO or Owner is rejected because there is no Head between CEO/Founder and ABC
    r_no_due = client.post(
        f"{API}/tasks",
        headers=as_user("owner"),
        json={"title": "Top level task", "description": "Direct to Founder", "assignee_id": abc_id, "priority": "high"},
    )
    assert r_no_due.status_code == 422
    assert r_no_due.json()["code"] == "DEADLINE_HEAD_REQUIRED"

    r_proj_no_due = client.post(
        f"{API}/projects",
        headers=as_user("ceo"),
        json={"name": "Top level project", "assignee_id": abc_id},
    )
    assert r_proj_no_due.status_code == 422
    assert r_proj_no_due.json()["code"] == "DEADLINE_HEAD_REQUIRED"

    # 2. Point ABC directly to CEO (Company Leadership): still NO intermediate Head
    r_direct_ceo = client.post(
        f"{API}/hierarchy/relationships",
        headers=as_user("owner"),
        json={"employee_id": abc_id, "reports_to_id": ceo_id},
    )
    assert r_direct_ceo.status_code == 204, r_direct_ceo.text

    wl2 = client.get(f"{API}/workload", headers=as_user("owner")).json()
    assert {row["employee_id"]: row for row in wl2}[abc_id]["has_head"] is False

    r_no_due2 = client.post(
        f"{API}/tasks",
        headers=as_user("ceo"),
        json={"title": "Direct to CEO task", "description": "No middle head", "assignee_id": abc_id, "priority": "medium"},
    )
    assert r_no_due2.status_code == 422
    assert r_no_due2.json()["code"] == "DEADLINE_HEAD_REQUIRED"


def test_caller_relative_mediator_rule_for_coo_and_dept_head(client, as_user, seeded):
    """Caller-relative mediator rule:
    - COO assigning direct report (DEVHEAD -> manager): 0 mediators -> deadline compulsory.
    - COO assigning DEV employee (ABC -> DEVHEAD -> manager): DEVHEAD is mediator -> deadline optional.
    - Dept Head assigning direct report (ABC -> DEVHEAD): 0 mediators -> deadline compulsory.
    - Dept Head assigning via Sub-Head (FE -> SubHead -> DEVHEAD): SubHead is mediator -> deadline optional.
    """
    from app.modules.org.models import Department

    abc_id = eid(seeded, ABC)
    fe_id = eid(seeded, FE)
    devhead_id = eid(seeded, DEVHEAD)
    hrhead_id = eid(seeded, HRHEAD)

    # 1. COO checks /workload and /employees -> DEVHEAD reports directly to COO (has_head=False); ABC has DEVHEAD between them (has_head=True)
    coo_wl = {row["employee_id"]: row for row in client.get(f"{API}/workload", headers=as_user("manager")).json()}
    assert coo_wl[devhead_id]["has_head"] is False
    assert coo_wl[abc_id]["has_head"] is True

    coo_emps = {row["id"]: row for row in client.get(f"{API}/employees", headers=as_user("manager")).json()["items"]}
    assert coo_emps[devhead_id]["has_head"] is False
    assert coo_emps[abc_id]["has_head"] is True

    # COO omitting deadline when assigning direct report (DEVHEAD) fails 422
    r_coo_direct = client.post(
        f"{API}/tasks",
        headers=as_user("manager"),
        json={"title": "COO direct to DEVHEAD", "description": "Direct report task", "assignee_id": devhead_id, "priority": "high"},
    )
    assert r_coo_direct.status_code == 422
    assert r_coo_direct.json()["code"] == "DEADLINE_HEAD_REQUIRED"

    # COO omitting deadline when assigning ABC (DEVHEAD is mediator) succeeds and notifies DEVHEAD
    r_coo_mediated = client.post(
        f"{API}/tasks",
        headers=as_user("manager"),
        json={"title": "COO mediated task", "description": "DEVHEAD sets deadline", "assignee_id": abc_id, "priority": "medium"},
    )
    assert r_coo_mediated.status_code == 201, r_coo_mediated.text
    relay(seeded)
    assert "devhead" in by_user(seeded, "TASK_DEADLINE_NEEDED")

    # 2. DEVHEAD checks /workload -> ABC reports directly to DEVHEAD (has_head=False)
    head_wl = {row["employee_id"]: row for row in client.get(f"{API}/workload", headers=as_user("devhead")).json()}
    assert head_wl[abc_id]["has_head"] is False

    # 3. Put FE under a Sub-Head (`hrhead` acting as sub-head in hierarchy/dept) reporting to DEVHEAD
    assert client.post(
        f"{API}/hierarchy/relationships",
        headers=as_user("ceo"),
        json={"employee_id": hrhead_id, "reports_to_id": devhead_id},
    ).status_code == 204
    assert client.post(
        f"{API}/hierarchy/relationships",
        headers=as_user("ceo"),
        json={"employee_id": fe_id, "reports_to_id": hrhead_id},
    ).status_code == 204
    with seeded() as s:
        dept = s.get(Department, seeded_dept := s.get(Department, 1) and 1)
        if dept:
            dept.sub_head_employee_id = hrhead_id
            s.commit()
    assert seeded_dept == 1

    head_wl2 = {row["employee_id"]: row for row in client.get(f"{API}/workload", headers=as_user("devhead")).json()}
    assert head_wl2[fe_id]["has_head"] is True
    assert head_wl2[abc_id]["has_head"] is False

    # DEVHEAD assigns FE without deadline -> Sub-Head (`hrhead`) gets TASK_DEADLINE_NEEDED & releases task to FE!
    r_sub_task = client.post(
        f"{API}/tasks",
        headers=as_user("devhead"),
        json={"title": "UI polish via SubHead", "description": "Sub-head sets deadline", "assignee_id": fe_id, "priority": "medium"},
    )
    assert r_sub_task.status_code == 201, r_sub_task.text
    sub_tid = r_sub_task.json()["task"]["id"]
    relay(seeded)
    assert "hrhead" in by_user(seeded, "TASK_DEADLINE_NEEDED")
    assert client.get(f"{API}/tasks/{sub_tid}", headers=as_user("frontend")).status_code == 404
    assert client.post(
        f"{API}/tasks/{sub_tid}/set-deadline",
        headers=as_user("hrhead"),
        json={"due_date": _future(4), "reason": "Sub-head sets deadline"},
    ).status_code == 200
    assert client.get(f"{API}/tasks/{sub_tid}", headers=as_user("frontend")).status_code == 200

    # DEVHEAD creates project assigning FE (SubHead is mediator) without deadline -> succeeds!
    r_sub_proj = client.post(
        f"{API}/projects",
        headers=as_user("devhead"),
        json={"name": "Sub-Head Mediated Project", "assignee_id": fe_id, "member_ids": [fe_id]},
    )
    assert r_sub_proj.status_code == 201, r_sub_proj.text
    relay(seeded)
    assert "hrhead" in by_user(seeded, "PROJECT_DEADLINE_NEEDED")
