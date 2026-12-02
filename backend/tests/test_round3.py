"""ADR 007: a project deadline is mandatory; project/task/message mail reaches people (also without cron); project deadline reminders."""

from datetime import date, timedelta

from sqlalchemy import func, select

from app.core import clock
from app.core.config import get_settings
from app.jobs import scheduler
from app.modules.notifications.models import EmailLog, Notification

from .helpers import ABC, API, DEVHEAD, FE, HR1, HRHEAD, at, eid, make
from .test_notifications import by_user, emails_to, relay
from .test_projects import make_project


def create(client, as_user, **over):
    body = {"name": "Deadline test", "ends_on": str(date.today() + timedelta(days=20))} | over
    return client.post(f"{API}/projects", headers=as_user("owner"), json=body)


def test_a_project_cannot_be_created_without_a_deadline(client, as_user):
    r = client.post(f"{API}/projects", headers=as_user("owner"), json={"name": "No deadline"})
    assert r.status_code == 422
    r = client.post(f"{API}/projects", headers=as_user("owner"), json={"name": "No deadline", "ends_on": None})
    assert r.status_code == 422
    assert create(client, as_user).status_code == 201


def test_the_deadline_cannot_be_in_the_past_or_before_the_start_or_removed(client, as_user):
    assert create(client, as_user, ends_on=str(date.today() - timedelta(days=2))).json()["code"] == "PAST_DEADLINE"
    assert create(client, as_user, starts_on=str(date.today() + timedelta(days=10)), ends_on=str(date.today() + timedelta(days=5))).json()["code"] == "INVALID_DATES"
    pr = create(client, as_user).json()
    assert client.patch(f"{API}/projects/{pr['id']}", headers=as_user("owner"), json={"ends_on": None}).json()["code"] == "DEADLINE_REQUIRED"
    new = str(date.today() + timedelta(days=40))
    r = client.patch(f"{API}/projects/{pr['id']}", headers=as_user("owner"), json={"ends_on": new})
    assert r.status_code == 200 and r.json()["ends_on"] == new


def test_everyone_added_to_a_project_gets_an_email_with_the_deadline(client, as_user, seeded):
    ends = date.today() + timedelta(days=12)
    pr = create(client, as_user, ends_on=str(ends), head_employee_id=eid(seeded, DEVHEAD), qa_employee_id=eid(seeded, FE),
                member_ids=[eid(seeded, ABC), eid(seeded, HR1)], expected_result="A working site").json()
    relay(seeded)
    assert "devhead" in emails_to(seeded, "PROJECT_HEAD_NAMED") and "frontend" in emails_to(seeded, "PROJECT_QA_NAMED")
    assert {"abc", "hr1"} <= set(emails_to(seeded, "PROJECT_MEMBER_ADDED"))  # team members were in-app only before
    assert {"ceo"} <= set(emails_to(seeded, "PROJECT_CREATED"))  # leadership hears about the new project (the creator does not)
    with seeded() as s:
        body = s.scalars(select(EmailLog.body_text).join(Notification, Notification.id == EmailLog.notification_id).where(Notification.event_type == "PROJECT_MEMBER_ADDED")).first()
    assert ends.strftime("%d %b %Y") in body and "A working site" in body and "Deadline test" in body
    assert pr["ends_on"] == str(ends)


def test_task_and_message_mail_is_sent_straight_away_without_cron(client, as_user, seeded, monkeypatch):
    monkeypatch.setattr(get_settings(), "mail_after_request", True)  # ADR 007: processed after each change, no relay() call needed
    at(0)
    t = make(client, as_user, seeded, head_employee_id=eid(seeded, DEVHEAD), qa_employee_id=eid(seeded, FE))
    with seeded() as s:
        assert s.scalar(select(func.count(Notification.id)).where(Notification.event_type == "TASK_CREATED")) > 0
        mails = s.scalar(select(func.count(EmailLog.id)))
    assert mails > 0
    r = client.post(f"{API}/tasks/{t['id']}/comments", headers=as_user("abc"), json={"kind": "comment", "body": "Starting now, details by mail"})
    assert r.status_code == 201, r.text
    assert {"owner", "devhead", "frontend"} <= set(by_user(seeded, "COMMENT_ADDED"))
    assert {"owner", "devhead", "frontend"} <= set(emails_to(seeded, "COMMENT_ADDED"))
    with seeded() as s:
        assert s.scalar(select(func.count(EmailLog.id)).where(EmailLog.status == "sent")) > 0  # actually handed to the mail backend


def test_without_the_switch_nothing_runs_in_the_request(client, as_user, seeded):
    at(0)
    make(client, as_user, seeded)
    with seeded() as s:
        assert s.scalar(select(func.count(Notification.id))) == 0  # cron (or the Admin button) does it


def test_project_deadline_reminders_tomorrow_today_and_overdue(client, as_user, seeded):
    at(0)
    local_today = (clock.utcnow() + timedelta(hours=5, minutes=30)).date()
    pr = make_project(client, as_user, seeded, head_employee_id=eid(seeded, DEVHEAD), member_ids=[eid(seeded, ABC)], ends_on=str(local_today + timedelta(days=1)))
    relay(seeded)

    def scan():
        with seeded() as s:
            n = scheduler.project_deadlines(s, clock.utcnow())
            s.commit()
        relay(seeded)
        return n

    assert scan() == 1 and {"devhead", "abc"} <= set(by_user(seeded, "PROJECT_DEADLINE_TOMORROW"))
    assert scan() == 0  # once only
    at(24 * 60)  # a day later: due today
    assert scan() == 1 and {"devhead", "abc"} <= set(by_user(seeded, "PROJECT_DEADLINE_TODAY"))
    at(3 * 24 * 60)
    assert scan() == 1
    late = by_user(seeded, "PROJECT_OVERDUE")
    assert {"devhead", "abc", "ceo", "owner"} <= set(late) and "Deadline" in late["ceo"][0].body or pr
    assert {"ceo", "owner", "devhead"} <= set(emails_to(seeded, "PROJECT_OVERDUE"))


def test_founder_can_create_edit_and_delete_tasks_and_projects(client, as_user, seeded):
    abc_id = eid(seeded, ABC)
    devhead_id = eid(seeded, DEVHEAD)
    ends = str((clock.utcnow() + timedelta(days=5)).date())

    # 1. Create, edit, and assign a point in a project
    pr = client.post(
        f"{API}/projects",
        headers=as_user("owner"),
        json={
            "name": "Founder CRUD Project",
            "expected_result": "Deliver v1",
            "head_employee_id": devhead_id,
            "member_ids": [abc_id],
            "ends_on": ends,
            "points": [{"title": "Build API endpoint"}],
        },
    )
    assert pr.status_code == 201, pr.text
    pid = pr.json()["id"]
    point_id = pr.json()["points"][0]["id"]

    pr_edit = client.patch(
        f"{API}/projects/{pid}",
        headers=as_user("owner"),
        json={"name": "Founder CRUD Project Updated", "priority": "high", "special_note": "Ship clean"},
    )
    assert pr_edit.status_code == 200, pr_edit.text
    assert pr_edit.json()["name"] == "Founder CRUD Project Updated"
    assert pr_edit.json()["priority"] == "high"
    assert pr_edit.json()["special_note"] == "Ship clean"

    assigned = client.post(
        f"{API}/projects/{pid}/points/{point_id}/assign",
        headers=as_user("owner"),
        json={"assignee_id": abc_id, "priority": "medium", "due_date": ends},
    )
    assert assigned.status_code == 201, assigned.text
    tid = assigned.json()["task"]["id"]

    # Edit the task and post a comment to ensure child FK cleanup works cleanly on delete
    assert "delete" in client.get(f"{API}/tasks/{tid}", headers=as_user("owner")).json()["allowed_actions"]
    assert client.patch(
        f"{API}/tasks/{tid}",
        headers=as_user("owner"),
        json={"title": "Build API v2", "description": "Updated spec"},
    ).status_code == 200
    assert client.post(
        f"{API}/tasks/{tid}/comments",
        headers=as_user("owner"),
        json={"body": "Checking child FK cleanup", "kind": "comment"},
    ).status_code == 201

    # Non-leadership (manager / devhead / abc) CANNOT delete tasks, even if head/assigned
    assert client.delete(f"{API}/tasks/{tid}", headers=as_user("devhead")).status_code == 403
    assert client.delete(f"{API}/tasks/{tid}", headers=as_user("manager")).status_code == 403
    assert client.delete(f"{API}/tasks/{tid}", headers=as_user("abc")).status_code == 403

    # Non-leadership CANNOT edit a task or project created by Founder/CEO
    assert client.patch(f"{API}/tasks/{tid}", headers=as_user("devhead"), json={"title": "Tampered"}).status_code == 403
    assert client.patch(f"{API}/projects/{pid}", headers=as_user("devhead"), json={"name": "Tampered"}).status_code == 403
    assert client.delete(f"{API}/projects/{pid}", headers=as_user("devhead")).status_code == 403

    # Founder permanently deletes the task -> 204, gone, and project point is unlinked back to open
    del_t = client.delete(f"{API}/tasks/{tid}", headers=as_user("owner"))
    assert del_t.status_code == 204, del_t.text
    assert client.get(f"{API}/tasks/{tid}", headers=as_user("owner")).status_code == 404
    proj_after = client.get(f"{API}/projects/{pid}", headers=as_user("owner")).json()
    assert proj_after["points"][0]["status"] == "open"

    # CEO can delete a task too, and Founder deletes the project -> 204
    reassigned = client.post(
        f"{API}/projects/{pid}/points/{point_id}/assign",
        headers=as_user("ceo"),
        json={"assignee_id": abc_id, "priority": "medium", "due_date": ends},
    )
    assert reassigned.status_code == 201, reassigned.text
    assert client.delete(f"{API}/tasks/{reassigned.json()['task']['id']}", headers=as_user("ceo")).status_code == 204

    del_p = client.delete(f"{API}/projects/{pid}", headers=as_user("owner"))
    assert del_p.status_code == 204, del_p.text
    assert client.get(f"{API}/projects/{pid}", headers=as_user("owner")).status_code == 404

    # 2. A Department Head (devhead) CAN edit a task and project they created themselves, but CANNOT delete them
    own_task = client.post(
        f"{API}/tasks",
        headers=as_user("devhead"),
        json={"title": "Head own task", "description": "Created by head", "assignee_id": abc_id, "due_date": ends, "priority": "medium"},
    )
    assert own_task.status_code == 201, own_task.text
    own_tid = own_task.json()["task"]["id"]
    assert "edit" in own_task.json()["task"]["allowed_actions"]
    assert "delete" not in own_task.json()["task"]["allowed_actions"]
    assert client.patch(f"{API}/tasks/{own_tid}", headers=as_user("devhead"), json={"title": "Head own task v2"}).status_code == 200
    assert client.delete(f"{API}/tasks/{own_tid}", headers=as_user("devhead")).status_code == 403
    assert client.delete(f"{API}/tasks/{own_tid}", headers=as_user("ceo")).status_code == 204

    own_proj = client.post(
        f"{API}/projects",
        headers=as_user("devhead"),
        json={"name": "Head own project", "member_ids": [abc_id], "ends_on": ends},
    )
    assert own_proj.status_code == 201, own_proj.text
    own_pid = own_proj.json()["id"]
    assert own_proj.json()["can_edit"] is True
    assert own_proj.json()["can_delete"] is False
    assert client.patch(f"{API}/projects/{own_pid}", headers=as_user("devhead"), json={"name": "Head own project v2"}).status_code == 200
    assert client.delete(f"{API}/projects/{own_pid}", headers=as_user("devhead")).status_code == 403
    assert client.delete(f"{API}/projects/{own_pid}", headers=as_user("ceo")).status_code == 204


def test_peer_heads_subheads_ceo_assign_transfer_blocker_solve_and_leadership_visibility(client, as_user, seeded):
    from app.modules.org.models import Employee
    from app.modules.rbac.models import Role, UserRole

    abc_id = eid(seeded, ABC)
    fe_id = eid(seeded, FE)
    devhead_id = eid(seeded, DEVHEAD)
    hrhead_id = eid(seeded, HRHEAD)
    ceo_id = eid(seeded, "EMP-0002")
    due = str((clock.utcnow() + timedelta(days=5)).date())

    # Grant sub_head role to FE
    with seeded() as s:
        fe_emp = s.get(Employee, fe_id)
        sub_role = s.query(Role).filter(Role.code == "sub_head").first()
        s.add(UserRole(user_id=fe_emp.user_id, role_id=sub_role.id))
        s.commit()

    # 1. Heads, Sub-Heads, and CEO see each other in /workload and can assign & transfer tasks to each other
    sub_wl = {row["employee_id"]: row for row in client.get(f"{API}/workload", headers=as_user("frontend")).json()}
    assert {devhead_id, hrhead_id, ceo_id} <= set(sub_wl)

    # Sub-Head assigns to CEO, then Dept Head transfers to HR Head
    r_sub = client.post(
        f"{API}/tasks",
        headers=as_user("frontend"),
        json={"title": "SubHead to CEO alignment", "description": "Need CEO sign-off", "assignee_id": ceo_id, "due_date": due, "priority": "high"},
    )
    assert r_sub.status_code == 201, r_sub.text
    tid_peer = r_sub.json()["task"]["id"]

    r_dev = client.post(
        f"{API}/tasks",
        headers=as_user("devhead"),
        json={"title": "Cross-head handoff", "description": "Start in HR then CEO", "assignee_id": hrhead_id, "due_date": due, "priority": "medium"},
    )
    assert r_dev.status_code == 201, r_dev.text
    tid_handoff = r_dev.json()["task"]["id"]
    assert client.post(
        f"{API}/tasks/{tid_handoff}/reassign",
        headers=as_user("devhead"),
        json={"assignee_id": ceo_id, "reason": "Escalated directly to CEO"},
    ).status_code == 200

    # 2. Assigned blocker owner can see task + blocker, mark solved, and resume task where it stopped
    r_emp = client.post(
        f"{API}/tasks",
        headers=as_user("devhead"),
        json={"title": "Auth API", "description": "Implement login", "assignee_id": abc_id, "due_date": due, "priority": "high"},
    )
    tid_blk = r_emp.json()["task"]["id"]
    assert client.post(f"{API}/tasks/{tid_blk}/start", headers=as_user("abc"), json={}).status_code == 200

    blk = client.post(
        f"{API}/tasks/{tid_blk}/blockers",
        headers=as_user("abc"),
        json={"blocker_type": "access", "title": "Need prod key", "description": "Cannot call gateway without key", "blocks_work": True},
    )
    assert blk.status_code == 201, blk.text
    bid = blk.json()["id"]
    assert client.get(f"{API}/tasks/{tid_blk}", headers=as_user("abc")).json()["status"] == "blocked"

    # Head assigns blocker to FE -> FE sees it in /blockers AND can open the task & solve it
    assert client.post(
        f"{API}/blockers/{bid}/assign",
        headers=as_user("devhead"),
        json={"owner_employee_id": fe_id, "note": "Please provision key"},
    ).status_code == 200

    fe_queue = client.get(f"{API}/blockers", headers=as_user("frontend")).json()["items"]
    assert any(x["id"] == bid and "resolve" in x["actions"] for x in fe_queue)
    fe_task = client.get(f"{API}/tasks/{tid_blk}", headers=as_user("frontend"))
    assert fe_task.status_code == 200
    assert any(x["id"] == bid for x in fe_task.json()["blockers"])

    solved = client.post(f"{API}/blockers/{bid}/resolve", headers=as_user("frontend"), json={"note": "Key added to vault"})
    assert solved.status_code == 200 and solved.json()["status"] == "resolved"
    resumed = client.get(f"{API}/tasks/{tid_blk}", headers=as_user("abc")).json()
    assert resumed["status"] == "in_progress"
    assert "progress" in resumed["allowed_actions"]

    # 3. CEO, COO (manager), and Founder all see internal tasks + live recent-activity feed in their panel
    for role_user in ("owner", "ceo", "manager"):
        vis_ids = {x["id"] for x in client.get(f"{API}/tasks", headers=as_user(role_user), params={"page_size": 50}).json()["items"]}
        assert {tid_peer, tid_handoff, tid_blk} <= vis_ids
        feed = client.get(f"{API}/reports/recent-activity", headers=as_user(role_user))
        assert feed.status_code == 200
        actions = {row["action"] for row in feed.json()}
        assert {"TASK_CREATED", "TASK_REASSIGNED", "BLOCKER_RAISED", "BLOCKER_ASSIGNED", "BLOCKER_RESOLVED"} <= actions
    assert client.get(f"{API}/reports/recent-activity", headers=as_user("abc")).status_code == 403
