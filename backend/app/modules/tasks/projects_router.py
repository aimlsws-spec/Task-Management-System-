"""Project endpoints (ADR 003). Thin: validation here, rules in projects.py."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import Field

from app.core.deps import get_principal, require
from app.core.schemas import Strict
from app.modules.rbac.policy import Principal
from app.modules.tasks import projects, service

router = APIRouter(tags=["projects"])


class PointIn(Strict):
    title: str = Field(min_length=2, max_length=200)
    details: str | None = Field(None, max_length=20000)
    expected_result: str | None = Field(None, max_length=5000)


class PointPatch(Strict):
    title: str | None = Field(None, min_length=2, max_length=200)
    details: str | None = Field(None, max_length=20000)
    expected_result: str | None = Field(None, max_length=5000)


class ProjectIn(Strict):
    name: str = Field(min_length=2, max_length=150)
    code: str | None = Field(None, min_length=2, max_length=30, pattern=r"^[A-Za-z0-9_-]+$")
    description: str | None = Field(None, max_length=5000)
    special_note: str | None = Field(None, max_length=5000)
    priority: Literal["critical", "high", "medium", "low"] = "medium"
    expected_result: str | None = Field(None, max_length=5000)
    company_id: int | None = None
    assignee_id: int | None = None
    head_employee_id: int | None = None
    sub_head_employee_id: int | None = None
    head_employee_ids: list[int] | None = None
    qa_employee_id: int | None = None
    qa_employee_ids: list[int] | None = None
    member_ids: list[int] = Field(default_factory=list, max_length=500)
    points: list[PointIn] = Field(default_factory=list, max_length=200)
    department_id: int | None = None
    starts_on: date | None = None
    ends_on: date | None = None  # optional for Founder / CEO / COO (Head sets later)
    voice_note_ids: list[int] = Field(default_factory=list, max_length=20)


class ProjectPatch(Strict):
    name: str | None = Field(None, min_length=2, max_length=150)
    description: str | None = Field(None, max_length=5000)
    special_note: str | None = Field(None, max_length=5000)
    priority: Literal["critical", "high", "medium", "low"] | None = None
    expected_result: str | None = Field(None, max_length=5000)
    status: Literal["active", "on_hold", "archived"] | None = None
    company_id: int | None = None
    assignee_id: int | None = None
    head_employee_id: int | None = None
    sub_head_employee_id: int | None = None
    head_employee_ids: list[int] | None = None
    qa_employee_id: int | None = None
    qa_employee_ids: list[int] | None = None
    progress_pct: int | None = Field(None, ge=0, le=100)
    member_ids: list[int] | None = Field(None, max_length=500)
    starts_on: date | None = None
    ends_on: date | None = None
    voice_note_ids: list[int] | None = Field(None, max_length=20)


class AssignPointIn(Strict):
    assignee_id: int
    priority: Literal["critical", "high", "medium", "low"]
    due_date: date | None = None
    start_date: date | None = None
    estimated_hours: float | None = Field(None, gt=0, le=1000)
    instructions: str | None = Field(None, max_length=20000)
    special_note: str | None = Field(None, max_length=20000)
    voice_note_ids: list[int] = Field(default_factory=list, max_length=20)
    category_id: int | None = None
    type_id: int | None = None
    head_employee_id: int | None = None
    sub_head_employee_id: int | None = None
    head_employee_ids: list[int] | None = None
    qa_employee_id: int | None = None
    qa_employee_ids: list[int] | None = None


class CompleteIn(Strict):
    note: str | None = Field(None, max_length=2000)


class SetProjectDeadlineIn(Strict):
    ends_on: date


@router.get("/projects")
def list_projects(company_id: int | None = None, p: Principal = Depends(get_principal)):
    return projects.list_projects(p.db, p, company_id=company_id)


@router.post("/projects", status_code=201)
def create_project(body: ProjectIn, request: Request, p: Principal = Depends(require("project.manage"))):
    pr = projects.create_project(p.db, p, body.model_dump(), request)
    return projects.detail(p.db, p, pr)


@router.get("/projects/{project_id}")
def get_project(project_id: int, p: Principal = Depends(get_principal)):
    return projects.detail(p.db, p, projects.visible_project(p.db, p, project_id))


@router.patch("/projects/{project_id}")
def patch_project(project_id: int, body: ProjectPatch, request: Request, p: Principal = Depends(require("project.manage"))):
    pr = projects.get_project(p.db, project_id)
    if not projects.can_edit_project(p, pr):
        from app.core.errors import Forbidden
        raise Forbidden("Only CEO, Founder, or the project creator can edit this project")
    projects.update_project(p.db, p, pr, body.model_dump(exclude_unset=True), request)
    return projects.detail(p.db, p, pr)


@router.delete("/projects/{project_id}", status_code=204)
def delete_project(project_id: int, request: Request, p: Principal = Depends(get_principal)):
    if not projects.is_leadership(p):
        from app.core.errors import Forbidden
        raise Forbidden("Only Owner and CEO have authority to delete projects")
    projects.delete_project(p.db, p, project_id, request)


@router.patch("/projects/{project_id}/points/{point_id}/toggle")
def toggle_point(project_id: int, point_id: int, request: Request, p: Principal = Depends(get_principal)):
    pr = projects.visible_project(p.db, p, project_id)
    return projects.point_dict(p.db, projects.toggle_point(p.db, p, pr, point_id, request))


@router.post("/projects/{project_id}/points", status_code=201)
def add_point(project_id: int, body: PointIn, request: Request, p: Principal = Depends(require("project.manage"))):
    pr = projects.get_project(p.db, project_id)
    return projects.point_dict(p.db, projects.add_point(p.db, p, pr, body.model_dump(), request))


@router.patch("/projects/{project_id}/points/{point_id}")
def patch_point(project_id: int, point_id: int, body: PointPatch, request: Request, p: Principal = Depends(require("project.manage"))):
    if not projects.is_leadership(p):
        from app.core.errors import Forbidden
        raise Forbidden("Only Owner and CEO have authority to edit project points")
    pr = projects.get_project(p.db, project_id)
    return projects.point_dict(p.db, projects.update_point(p.db, p, pr, point_id, body.model_dump(exclude_unset=True), request))


@router.delete("/projects/{project_id}/points/{point_id}", status_code=204)
def delete_point(project_id: int, point_id: int, request: Request, p: Principal = Depends(require("project.manage"))):
    if not projects.is_leadership(p):
        from app.core.errors import Forbidden
        raise Forbidden("Only Owner and CEO have authority to delete project points")
    projects.delete_point(p.db, p, projects.get_project(p.db, project_id), point_id, request)


@router.post("/projects/{project_id}/points/{point_id}/assign", status_code=201)
def assign_point(project_id: int, point_id: int, body: AssignPointIn, request: Request,
                 p: Principal = Depends(require("project.manage", "task.create", "task.assign"))):  # fmt: skip
    pr = projects.get_project(p.db, project_id)
    task, point, warnings = projects.assign_point(p.db, p, pr, point_id, body.model_dump(), request)
    return {"task": service.task_dict(p.db, task, detail=True), "point": projects.point_dict(p.db, point), "warnings": warnings}


@router.post("/projects/{project_id}/complete")
def complete_project(project_id: int, body: CompleteIn, request: Request, p: Principal = Depends(get_principal)):
    pr = projects.complete_project(p.db, p, project_id, body.note, request)
    return projects.detail(p.db, p, pr)


@router.post("/projects/{project_id}/set-deadline")
def set_project_deadline(project_id: int, body: SetProjectDeadlineIn, request: Request, p: Principal = Depends(get_principal)):
    pr = projects.visible_project(p.db, p, project_id)
    pr = projects.set_project_deadline(p.db, p, pr, body.ends_on, request)
    return projects.detail(p.db, p, pr)


class ProjectStartIn(Strict):
    switch: bool = False


@router.post("/projects/{project_id}/start")
def start_project_timer(project_id: int, request: Request, body: ProjectStartIn | None = None, p: Principal = Depends(require("task.view"))):
    from app.modules.timetracking import service as ts

    pr = projects.visible_project(p.db, p, project_id)
    ts.start_project_timer(p.db, p, pr, bool(body and body.switch), request)
    return projects.detail(p.db, p, pr)


@router.post("/projects/{project_id}/pause")
def pause_project_timer(project_id: int, request: Request, p: Principal = Depends(require("task.view"))):
    from app.modules.timetracking import service as ts

    pr = projects.visible_project(p.db, p, project_id)
    ts.stop_project_timer(p.db, p, pr, "paused", request)
    return projects.detail(p.db, p, pr)


@router.post("/projects/{project_id}/stop")
def stop_project_timer(project_id: int, request: Request, p: Principal = Depends(require("task.view"))):
    from app.modules.timetracking import service as ts

    pr = projects.visible_project(p.db, p, project_id)
    ts.stop_project_timer(p.db, p, pr, "stopped", request)
    return projects.detail(p.db, p, pr)

