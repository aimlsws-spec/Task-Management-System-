# Document 14 — Revised Executive Flow, Role Hierarchy & Implementation Plan

**Reference Decision:** ADR 009 (2026-11-30)  
**Standardized Flow:** Founder (Owner) ➔ CEO ➔ COO ➔ Department Heads ➔ Employees

---

## 1. Flow Definition & Core Objectives

This document establishes the official standard flow for the SeaWind Task Management System (TMS). All future features, UI enhancements, and permission models must align with this architectural agreement.

```mermaid
flowchart TD
    F[Founder / Owner\nRank 120]
    A[Admin Panel]
    FP[Founder Panel]
    C[Create Company]
    CEO[CEO\nRank 90]
    COO[COO - Chief Operating Officer\nRank 80]
    DH[Department Heads\nRank 50]
    E[Employees\nRank 10]
    
    F --> A
    F --> FP
    F --> C
    F -- "Invites / Appoints" --> CEO
    F -- "Can state role & invite" --> COO
    
    CEO -- "Creates" --> DEPTS[Company Departments]
    CEO -- "Creates & Manages" --> HIER[Company Hierarchy Tree]
    F -- "Creates & Manages" --> DEPTS
    F -- "Creates & Manages" --> HIER
    
    CEO -- "Sends Invite" --> COO
    
    F -- "Sends Invite" --> DH
    CEO -- "Sends Invite" --> DH
    COO -- "Sends Invite" --> DH
    
    F -- "Sends Invite" --> E
    CEO -- "Sends Invite" --> E
    COO -- "Sends Invite" --> E
    
    subgraph TaskAndDeadlines ["Task, Project & Deadline Workflow"]
        T_CREATE["Create Tasks & Projects\n(Founder, CEO, COO, Department Head)"]
        T_DH_SET["Department Head adds / refines deadline & details\n(when created by CEO / COO)"]
        T_REVIEW["Founder, CEO, COO review & verify deadlines"]
        T_EDIT["Edit Deadlines:\nCEO, Founder, COO (and Dept Head in dept)"]
        T_HISTORY["Deadline Change History:\nPublicly transparent & visible to everyone in the task"]
        
        T_CREATE --> T_DH_SET
        T_DH_SET --> T_REVIEW
        T_REVIEW --> T_EDIT
        T_EDIT --> T_HISTORY
    end
```

---

## 2. Granular Permissions & Responsibilities

### 2.1 Founder (Owner)
* **Access Panels:** Founder Executive Panel + Admin Panel (toggle on Dashboard header).
* **Company Setup:** Can create new companies (`POST /api/v1/companies`), edit company details, and authorize CEOs per company (`company_ceos`).
* **Leadership Appointments:** Can add or invite a **CEO**, **COO**, or any authorized role, explicitly choosing their role code.
* **Departments & Hierarchy:** Org-wide creation, editing, and structure management.
* **Work Authority:** Can create tasks/projects, view all work org-wide, edit deadlines, verify/revert work, cancel tasks.

### 2.2 CEO (Chief Executive Officer)
* **Access Panel:** CEO Executive Panel (scoped to authorized companies).
* **Department Management:** Can create, rename, and activate/deactivate departments within their authorized company scope (`department.manage`).
* **Hierarchy Management:** Can manage the live company hierarchy tree, moving reporting lines between managers/heads/employees (`hierarchy.manage`).
* **Invitations:** Can send email invitations to **COO** (executive post, no department required), **Department Heads**, and **Employees**.
* **Work Authority:** Can create tasks/projects, edit deadlines across the company, reassign tasks, review work, and complete & submit tasks to the Founder.

### 2.3 COO (Chief Operating Officer)
* **Role Code:** `coo` (Rank: 80, between CEO and Manager).
* **Scope:** Operational management across the authorized company.
* **Invitations:** Can send email invitations to **Department Heads**, **Managers**, and **Employees** (must specify target department).
* **Work Authority:**
  * Can create tasks and projects across the company.
  * Can edit and revise deadlines across the company.
  * Can review operational progress and verify completed deliverables.

### 2.4 Department Heads & SubHeads
* **Scope:** Own department queue and peer Department Heads.
* **Collaborative Planning:**
  * When CEO or COO creates a task or project for a department, the Department Head can specify or refine the deadline date and assign internal department members.
* **Deadline Review:** Proposes/adds deadlines; views all deadline revisions and history.
* **Execution & Verification:** Manages department workflow, reviews assignee assurances, passes work to QA / Leadership.

### 2.5 Employees
* **Scope:** Assigned tasks.
* **Actions:** Acknowledge, start work, report progress, raise blockers, explain delays when overdue, finish work with completion assurance.
* **Transparency:** Can see the full chronological history of deadline changes (who changed it, old date, new date, reason).

---

## 3. Gap Analysis: Current System vs New Agreement

| Capability / Flow | Current Implementation | Target Required Implementation | Gap / Action Required |
|---|---|---|---|
| **COO Role** | Roles: Owner, Admin, CEO, Manager, Dept Head, SubHead, Employee. | Explicit **COO** role (Rank 80). | Add `coo` to RBAC seed, database migration, backend `LEADERSHIP_ROLES`, policy rank, and frontend badge/types. |
| **CEO Invites COO** | CEO invites `department_head`, `manager`, `sub_head`, `employee`. | CEO can invite `coo` as an Executive Post (no department required). | Update `RoleEmails.tsx`, `invites.py`, and `BOSS_ROLES`. |
| **COO Invites Heads & Employees** | Only Owner, Admin, CEO hold `employee.manage`. | COO holds `employee.manage` for Heads and Employees within company. | Grant `employee.manage` in COO role permissions; expose Invite button in UI. |
| **CEO Hierarchy & Department Management** | CEO has `department.manage` and `hierarchy.manage` within company scope (implemented in v10 seed). | CEO & Founder create departments & hierarchy. | Verify and ensure complete UI/API parity. |
| **COO Task & Project Creation** | Owner, CEO, Manager, Dept Head can create tasks. | Founder, CEO, COO, and Dept Head can create tasks and projects. | Grant `task.create`, `task.assign`, `project.manage` to COO. |
| **Department Head Adding Deadline on CEO/COO Tasks** | Task creation currently requires deadline immediately (or inherits project `ends_on`). | Support collaborative scheduling: CEO/COO can create tasks/points delegating deadline setting to Dept Head. | Allow Dept Head to set deadline on tasks assigned to/belonging to their department where deadline is pending or requested. |
| **Deadline Edit Authority** | Founder and CEO (Rank $\ge 90$) edit deadlines. | Founder, CEO, and COO edit deadlines. | Add `coo` to deadline editing authority. |
| **Transparent Deadline History** | `TaskDeadlineHistory` table exists; rendered partially on TaskDetail. | Full deadline history (dates, actor, reason, version) clearly visible to **everyone** viewing the task. | Enhance `TaskDetail.tsx` Deadline card to prominently show the full audit trail to all users. |

---

## 4. Step-by-Step Implementation Plan

### Phase 1: Database & RBAC Foundation (COO Role Integration)
1. **Alembic Migration (`0021_add_coo_role.py`)**:
   - Insert `coo` into `roles` table: `code='coo'`, `name='COO'`, `rank=80`, `description='Chief Operating Officer, operational executive'`.
   - Update `company_ceos` or add `company_executives` if COO requires independent company authorization (or link COO via `employee.company_id` / `employee_companies`).
2. **RBAC Seed Update (`backend/app/modules/rbac/seed.py`)**:
   - Define `coo` in `ROLES` (rank 80).
   - Assign permissions: `task.view`, `task.create`, `task.assign`, `task.edit`, `task.reassign`, `task.priority.change`, `task.deadline.edit`, `task.verify`, `task.cancel`, `project.manage`, `employee.view`, `employee.manage`, `report.view`, `report.export`, `dashboard.view`, `comment.create`, `blocker.view`, `blocker.raise`, `blocker.manage`, `delay.view`, `delay.review`. Scope = `organization` (scoped to company via company filter).
3. **Backend Constants Alignment**:
   - Update `LEADERSHIP_ROLES = {"owner", "ceo", "coo"}` in [backend/app/modules/tasks/service.py](file:///c:/TMS/backend/app/modules/tasks/service.py) and [backend/app/modules/tasks/projects.py](file:///c:/TMS/backend/app/modules/tasks/projects.py).
   - Update `loop.py:is_leadership` to include `coo`.

### Phase 2: Invitations & Scoping Updates
1. **Invite Logic (`backend/app/modules/org/invites.py`)**:
   - Add `coo` to `MANAGEMENT_ROLES`.
   - Set `BOSS_ROLES["coo"] = ["ceo", "owner"]`.
   - Treat `coo` as an executive post (department not mandatory at invite time; `department_id=None`).
   - Allow CEO to invite `coo`. Allow COO to invite `department_head`, `sub_head`, `manager`, `employee`.
2. **Frontend Invite Form (`frontend/src/pages/RoleEmails.tsx`)**:
   - Add `coo` option to role dropdown for Owner and CEO.
   - When role is `coo`, display "Executive Post (No Department)".
   - Allow COO users to access invite page to invite department leaders and staff.

### Phase 3: Task & Project Deadline Flow Refinements
1. **Collaborative Deadline Setting (`tasks/service.py` & `tasks/router.py`)**:
   - Permit Department Head to set the initial deadline (`change_deadline` or dedicated `set_initial_deadline`) when a task is created by leadership for their department.
   - Support `task.deadline.edit` by COO, CEO, and Founder.
2. **Transparent Deadline Change History UI (`frontend/src/pages/TaskDetail.tsx`)**:
   - Ensure the `Deadline & Extensions` card on `TaskDetail.tsx` renders all records from `deadline.history` for every user role (assignee, head, COO, CEO, Founder).
   - Display:
     - Original Deadline
     - Current Deadline
     - Version Counter (e.g. *Extension #2*)
     - Who modified it (Actor name + Role badge)
     - Timestamp (in user's timezone)
     - Reason for change

### Phase 4: Frontend UI, Hierarchy Tree & Navigation
1. **AppShell & Navigation (`frontend/src/app/AppShell.tsx`)**:
   - Detect `isCOO = me?.roles.includes("coo")`.
   - COO gets Executive quick links: "Assign Task", "Assign Project", "Invite Employees".
   - App title and dashboard welcome banner reflect COO status.
2. **Hierarchy Tree (`frontend/src/components/OrgHierarchyTree.tsx`)**:
   - COO cards displayed with distinctive purple/indigo styling and "COO" badge.
   - Placed below CEO and above Department Heads in default hierarchy ordering.
3. **Dashboard Quick Actions (`frontend/src/pages/Dashboard.tsx`)**:
   - COO sees leadership execution widgets (Pending Approvals, Attention, ReviewWaiting, Org Tree).

### Phase 5: Automated Testing & Verification
1. **Pytest Test Suites**:
   - Test COO role creation and permissions (`test_permission_matrix.py`).
   - Test CEO inviting COO and COO inviting Department Heads (`test_ceo_hierarchy_and_invites.py`).
   - Test task creation by Founder, CEO, COO, and Dept Head.
   - Test deadline updates and history visibility.
2. **Production Build**:
   - Run `npm run build` to verify 0 TypeScript/Vite errors.
   - Re-export `tms_db_dump.sql` and update deployment packages.

---

*This document is the official blueprint agreed upon on 30-11-2026 for the SeaWind Task Management System.*
