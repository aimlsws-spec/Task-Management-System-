# ADR 009: Founder -> CEO -> COO Executive Hierarchy, Invitation Permissions, and Collaborative Deadline Flow

**Status:** accepted (2026-11-30).  
**Context:** Standardizing the executive leadership chain, role-based invitation authorities, department creation, and collaborative task/project deadline planning.

---

## 1. Executive Hierarchy & Role Authority

The organizational chain of command is structured as follows:

```
Founder (Owner, Rank 120)
    │  [Admin Panel & Founder Panel, Creates Company, Appoints/Invites CEO, COO, or authorized roles]
    ▼
   CEO (Rank 90, Company Scoped)
    │  [Creates Departments & Hierarchy, Invites COO, Dept Heads, Employees]
    ▼
   COO (Rank 80, Company Scoped - Chief Operating Officer)
    │  [Invites Dept Heads & Employees, Creates Tasks/Projects, Edits Deadlines]
    ▼
 Department Heads (Rank 50) & SubHeads (Rank 40)
    │  [Adds/Proposes Deadlines on leadership tasks, Assigns within Department, Verifies work]
    ▼
 Employees (Rank 10)
       [Executes tasks, reports progress, raises blockers, explains delays]
```

### Hierarchy & Panel Access Rules:
1. **Founder (Owner):**
   - Access to **Founder Executive Panel** and **Admin Panel**.
   - Creates and manages Companies.
   - Can add/appoint or invite a **CEO**, **COO**, or any authorized role.
   - Full organization-wide authority over departments, hierarchy, and work.
2. **CEO (Chief Executive Officer):**
   - Access to **CEO Executive Panel** scoped to authorized companies (`company_ceos`).
   - Can create and manage **Departments**.
   - Can build and update the **Company Hierarchy** (reporting lines).
   - Can invite **COO**, **Department Heads**, and **Employees**.
   - Can create tasks and projects, and edit deadlines.
3. **COO (Chief Operating Officer):**
   - New dedicated executive role (`code: coo`, rank 80).
   - Operational executive scoped to company operations.
   - Can invite **Department Heads** and **Employees**.
   - Can create tasks and projects across the company.
   - Can edit and approve task/project deadlines.
   - Supervises cross-department operational delivery alongside CEO and Founder.

---

## 2. Invitation & Onboarding Rules

| Role | Permitted to Invite | Target Requirements |
|---|---|---|
| **Founder** | CEO, COO, Managers, Dept Heads, Employees | CEO/COO are Executive Posts (no department required). Others require Department. |
| **CEO** | COO, Dept Heads, Managers, Employees | COO is an Executive Post (no department required). Others require Department. |
| **COO** | Dept Heads, Managers, Employees | Must specify target Department for invitee. |
| **Admin** | Any system role | Administrative registration. |

---

## 3. Collaborative Task Creation & Deadline Workflow

### The Decision:
* Tasks can be created by **Founder, CEO, COO, and Department Head**.
* **Collaborative Planning:** When CEO or COO creates a task or project, they can delegate deadline scheduling to the **Department Head**.
* The Department Head inspects the work requirements and adds the realistic deadline date.
* **Review & Verification:** Founder, CEO, and COO check the submitted deadline and task scope.
* **Deadline Edit Authority:** Deadlines can be edited by **Founder, CEO, and COO** (and by Department Heads within their department during planning/initial setting).
* **Transparent Deadline History:** Every deadline update (original deadline, revised deadline, actor, timestamp, reason, version) is explicitly recorded in `task_deadline_history` and rendered transparently for **everyone** in the task loop.

---

## 4. Required Codebase Adjustments

1. **RBAC Seed & Model:**
   - Register role `coo` (rank 80, display "COO") in `backend/app/modules/rbac/seed.py` and database migration.
   - Add `coo` to executive exemptions (no mandatory department on invitations).
   - Add `coo` to `LEADERSHIP_ROLES = {"owner", "ceo", "coo"}` for edit/cancel/deadline authority.
2. **Invitations (`invites.py` / `RoleEmails.tsx`):**
   - CEO invite form includes option to select role **COO** (`value: "coo"`).
   - COO users can access `RoleEmails` / `Invite by Email` with options to invite Department Heads and Employees for their company.
3. **Tasks & Deadlines (`tasks/service.py`, `tasks/deadlines.py`, `NewTask.tsx`, `TaskDetail.tsx`):**
   - Allow task creation by leadership (CEO/COO) where deadline can optionally be delegated to the Department Head to specify, or set directly.
   - Ensure `task.deadline.edit` permissions permit Founder, CEO, and COO org-wide.
   - Display full deadline change history (`TaskDeadlineHistory`) to all viewers regardless of role.
4. **Hierarchy & Tree Components (`OrgHierarchyTree.tsx`, `Hierarchy.tsx`):**
   - Display COO in the executive tier beneath CEO and above Department Heads.
   - Allow CEO and Founder to manage tree placements for COO, Dept Heads, and Employees.

---

## 5. Consequences & Invariants
- Existing tasks and projects remain fully backward compatible.
- Role rank integrity: Founder (120) > Admin (110) > CEO (90) > COO (80) > Manager (70) > Department Head (50) > SubHead (40) > Employee (10). Upward assignment remains strictly blocked.
- Single source of truth: `docs/adr/009-founder-ceo-coo-hierarchy-and-deadline-flow.md` and `docs/14-revised-executive-flow-and-plan.md`.
