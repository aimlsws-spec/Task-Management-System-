# SeaWind Task Management System (TMS) — Features, Role-Wise Guide & Connected Flow

---

## 1. System Overview & Feature Count

SeaWind TMS brings company setup, team hierarchy, daily work execution, deadlines, quality checks, time tracking, department reminders, and management reporting into **one connected workflow** across **7 user roles**.

Altogether, the platform includes **12 Core Modules comprising 42 Features**:

| # | Core Module | Feature Count | Features Included |
|---:|---|---:|---|
| 1 | **Accounts, Access & Security** | 4 | Founder Self-Registration, Account Settings (Email & Password), Invited/Open Employee Sign-Up & Approval, Login & 6-Digit Email Verification |
| 2 | **Multi-Company & Organization Structure** | 4 | Multi-Company Workspaces & Logos, Shared Departments Across Companies, Pre-Invite Org Hierarchy Blueprint, Reporting Lines & Org Chart |
| 3 | **People & Permissions** | 3 | Employee Directory & Unique Staff IDs, Role & Scope Management, Employee Activation & Deactivation |
| 4 | **Smart Task Creation** | 5 | Single & Multi-Assignee Task Creation, Optional Leadership Deadlines (Head Release), Audio Voice Notes, Smart Voice Dictation, AI Task Description Assistant & Company Knowledge |
| 5 | **Task Execution & Lifecycle** | 4 | Step-by-Step Task Status Tracking, Work-Stopping Blockers, Threaded Comments & Mentions, Task Transfers, Holds, Cancellation & Deletion |
| 6 | **Quality & Leadership Review Chain** | 3 | QA Testing & Bug-Report Rework Loop, Department Head Approval & Ownership, Final CEO / Founder Verification & Revert |
| 7 | **Projects & Milestones** | 3 | Project Creation & Team Member Scoping, Project Points Breakdown & Conversion to Tasks, Project Completion Gate & Leadership Review |
| 8 | **Time Tracking & Daily Hours** | 4 | Live Task & Project Timer Bar, Automatic Idle Check-Ins & Daily Cap Guard, Unconfirmed Time Review & Corrections, Manual Daily Hours Entry & Summary |
| 9 | **Deadlines, Delays & Accountability** | 4 | Company Working Calendar & Holidays, 40-Minute Overdue Grace & Head-Gated Delay Explanations, Deadline Extension Requests, Employee Missed-Deadline History |
| 10 | **Alerts & Email Follow-Ups** | 3 | Live Notification Bell with Sound Alerts, Automated Deadline & Overdue Escalation Reminders, Email Delivery Tracking & Manual Retry |
| 11 | **Department Reminders (Operations)** | 2 | Recurring Reminders for Accounts, Sales & Digital Marketing, HR Employee Birthdays & Work Anniversaries |
| 12 | **Dashboards, Analytics & Oversight** | 3 | Role-Specific Dashboards & Recent Leadership Activity Feed, Team Workload Balance, 8 Management Reports (CSV/Excel Exports) & Audit Log |
| | **Total** | **42** | **Across 12 Connected Modules** |

---

## 2. Whole System Flow Diagram

```mermaid
flowchart TD
    %% Setup Flow
    Start(["1. Organization Entry"]) --> FReg["Founder Registers Organization<br/>(Founder Account)"]
    Start --> EmpReg["Employee Signs Up<br/>(Via Invite or Open Sign-Up)"]

    FReg --> CoSetup["Founder / Admin Sets Up<br/>Companies, Logos & Shared Departments"]
    CoSetup --> HierSetup["Assigns Department Heads, SubHeads, QA<br/>& Designs Org Blueprint / Reporting Lines"]
    EmpReg --> HierSetup

    %% Work Assignment Flow
    HierSetup --> AssignWork{"2. Leadership Creates Work<br/>(Founder / CEO / COO / Head / SubHead)"}
    AssignWork -->|"Task (1 or Many Staff)<br/>+ Voice Notes / AI / Dictation"| HoldCheck{"Did Founder / CEO / COO<br/>leave deadline blank?"}
    AssignWork -->|"Project + Team Members<br/>+ Project Points"| ProjHold{"Did Founder / CEO / COO<br/>leave end date blank?"}

    HoldCheck -->|"Yes"| TaskWait["Held for Department Head<br/>to Set Initial Deadline"]
    HoldCheck -->|"No (Deadline Set)"| Assigned["Task Assigned to Employee<br/>(App Alert + Email Sent)"]
    TaskWait -->|"Head Sets Deadline & Releases"| Assigned

    ProjHold -->|"Yes"| ProjWait["Project Held for Department Head<br/>to Set End Date"]
    ProjHold -->|"No (End Date Set)"| ProjLive["Project Active -> Assign Points<br/>to Project Team Members"]
    ProjWait -->|"Head Sets End Date & Releases"| ProjLive
    ProjLive -->|"Point Assigned"| Assigned

    %% Execution Flow
    Assigned --> Ack["3. Employee Acknowledges & Starts Work<br/>(Live Timer Starts Automatically)"]
    Ack --> WorkOps{"During Execution"}
    WorkOps -->|"Switch Task / Project Timer"| Timer["Top-Bar Live Clock<br/>(Idle Check-Ins & 10h / 10 PM Cap)"]
    WorkOps -->|"Forgot to Start Timer"| Manual["Logs Daily Manual Hours"]
    WorkOps -->|"Raises Work-Stopping Blocker"| Blocked["Work Paused (Blocked)<br/>Timer Stops Until Blocker Resolved"]
    Blocked -->|"Last Blocker Resolved"| Ack
    WorkOps -->|"Needs Extra Time"| Ext["Requests Deadline Extension<br/>(Original Deadline Always Kept)"]

    %% Overdue & Completion Flow
    Ack --> DueCheck{"4. Finished Within<br/>Deadline + 40 Min Grace?"}
    DueCheck -->|"Past Grace Period"| DelaySub["Employee Submits Delay Explanation<br/>(Head / Manager Reviews First)"]
    DelaySub -->|"Approved / Revised Deadline Given"| Submit
    DueCheck -->|"Within Time"| Submit["Employee Completes Work<br/>(Summary + Tested Yes/No)"]

    %% Review Flow
    Submit --> QAStage{"5. QA Assigned?"}
    QAStage -->|"Yes"| QATest["QA Reviews Work"]
    QATest -->|"Bugs Reported"| Reopen["Task Reopened<br/>Returned to Employee"]
    Reopen --> Ack
    QATest -->|"Bugs Cleared / Passed"| HeadStage
    QAStage -->|"No QA"| HeadStage{"Department Head Assigned?"}
    HeadStage -->|"Yes"| HeadRev["Head / SubHead Reviews Work"]
    HeadRev -->|"Changes Requested"| Reopen
    HeadRev -->|"Approved"| LeadStage
    HeadStage -->|"No Head"| LeadStage["CEO / Founder Final Verification"]
    LeadStage -->|"Verified"| Complete["Task Completed"]
    Complete -->|"Issue Found Later"| Reopen

    %% Downstream Connected Flows
    Complete --> ProjFinish{"All Project Points & Tasks Completed?"}
    ProjFinish -->|"Yes"| ProjEnd["Head Review -> Founder / CEO<br/>Marks Project Completed"]
    Complete --> Reports["Dashboards, Recent Activity,<br/>8 Exportable Reports & Missed Counts"]
```

---

## 3. Role-Wise Features & Responsibilities

Every person in SeaWind TMS only sees and acts on what belongs to their role and scope.

### 3.1 Founder (Owner) — Highest Business & System Authority
- **Creates & Owns the Workspace:** Can self-register to start the organization and manage their login email and password anytime from **Account Settings** (changing login email automatically signs out active sessions for security).
- **Multi-Company Control:** Creates one or more companies, uploads company logos, and assigns company CEOs.
- **Full System Control:** Accesses the **System Control** panel to manage company settings, holidays, working hours, notification rules, email logs, and background reminder checks.
- **People & Structure:** Invites or creates employees, manages departments, sets Heads/SubHeads/QA, designs the org hierarchy, and adjusts role permissions.
- **Work Without Bottlenecks:** Can assign single or multiple-person tasks and projects across any company, with the option to omit deadlines when delegating through a Department Head (the Head sets the exact deadline before release).
- **Final Sign-Off & Cleanup:** Gives final verification on tasks and projects, approves reverts, permanently deletes mistaken tasks/projects, views organization-wide **Recent Leadership Activity**, accesses **Department Reminders** for all 4 business departments, views all **8 Reports**, and inspects the **Audit Log**.

### 3.2 System Admin — Setup & Governance Specialist
- **Dedicated to Organization Setup:** Sets up companies, shared departments, employee accounts, invites, onboarding approvals, reporting hierarchy lines, roles & permissions, working calendar/holidays, notification rules, email delivery retries, background job runs, and **Audit Logs**.
- **Cannot Interfere in Daily Work:** Does **not** create, assign, edit, or verify tasks or projects (clear separation between system administration and operational work).
- **Department Reminder Access:** Can access and configure reminders across Accounts, HR, Sales, and Digital Marketing if needed for setup.

### 3.3 CEO — Executive Company Leadership
- **Multi-Company Executive View:** Manages all work across companies assigned to them without ever seeing unrelated companies.
- **Assigns & Releases Work:** Assigns tasks (single or multi-assignee) and projects; can leave initial deadlines open for Department Heads to finalize.
- **Approvals & Final Verification:** Gives final completion approval on reviewed tasks and projects alongside the Founder, can revert completed work back for rework, and can delete mistaken tasks/projects.
- **Executive Oversight:** Views the **CEO Panel**, **Recent Leadership Activity**, team workload, delay reviews, all **8 Reports** (with Excel/CSV export), and **Department Reminders** across Accounts, HR, Sales, and Digital Marketing.
- **Boundaries:** Cannot alter system roles/permissions, system-wide settings, notification rules, or view the Audit Log.

### 3.4 Manager / COO — Operations & Cross-Department Oversight
- **Organization-Wide Operational Visibility:** Views tasks, time logs, daily hours summaries, blockers, delay reviews, workload, and reports across the company, plus the **Recent Leadership Activity** feed.
- **Team Execution Control:** Assigns tasks and projects to their team/reporting line (and can omit deadlines for intermediate Heads to fill in when acting as COO), manages reporting relationships, edits team tasks, reviews overdue explanations, approves deadline extensions, approves missing time corrections, and verifies team tasks before leadership sign-off.
- **Boundaries:** Cannot access Roles & Permissions, System Settings, or the Audit Log, and cannot permanently delete tasks/projects.

### 3.5 Department Head & Department SubHead — Department Execution Leaders
- **Runs the Department:** Views and manages all tasks, projects, blockers, workload, daily hours, and reports inside their own department (never sees other departments).
- **Sets Held Deadlines:** When the Founder, CEO, or COO creates a task or project without a deadline through them, the Department Head receives an alert and sets the official deadline to release the work to the assignee/team.
- **Assigns & Regroups Staff:** Assigns tasks and projects within their department, takes ownership of unowned department tasks, regroups team reporting lines under themselves, and (as SubHead) can also assign peer leaders.
- **First Gate for Delays, Extensions & Reviews:** Approves or declines extension requests, reviews employee delay explanations (before leadership counts them) and can grant a revised deadline, reviews completed work after QA before sending it to CEO/Founder, and reverts flawed tasks.
- **Department Operations Reminders:** If leading Accounts, HR, Sales, or Digital Marketing, manages recurring reminders (and HR employee birth/joining dates) for their own department only.

### 3.6 QA Member — Quality Assurance Gatekeeper
- **Quality Stage Reviewer:** Automatically inserted as the **first review gate** whenever attached to a task, project, or department (skipped automatically only if the QA person did the task themselves).
- **Pass or Reopen Loop:**
  - If issues exist: chooses **Report Bugs** with details (and optional bug-sheet link), which immediately **reopens** the task back to the employee and alerts everyone in the loop.
  - Once bugs are fixed and re-submitted by the employee: tests again and approves to advance the task to the **Department Head** stage.

### 3.7 Employee — Individual Contributor
- **Focused Personal Workspace:** Sees only their own assigned tasks and projects they are part of (never sees coworkers' private tasks, team workload, or department reminders).
- **Executes Work & Tracks Time:** Acknowledges tasks, updates progress percentage with notes, uses live **Start / Pause / End** task or project timers, switches smoothly between active timers, confirms/shortens auto-closed sessions, requests missed-time corrections, or logs forgotten time via **Manual Daily Hours**.
- **Raises Blockers & Extensions:** Flags obstacles (optionally pausing both task progress and the live clock when work stops), posts questions/comments with `@mentions` to involved people, and requests deadline extensions or explains overdue delays.
- **Submits for Review:** Marks tasks ready with a completion summary and testing confirmation, moving work cleanly into the review pipeline.

---

## 4. How All Features Are Connected

Everything in SeaWind TMS is designed as a chain where one module's action automatically updates the others:

1. **Setup Connects to Every Screen (`Companies → Departments → Blueprint → People`):**
   - Creating a **Company** (with its safely stored company logo) scopes who sees what.
   - A **Department** can be shared across multiple companies so teams don't have to be duplicated.
   - Designing **Org Positions** on the hierarchy blueprint connects directly to **Invites** — when an invited person signs up, their account, company, department, role, and manager reporting line link up automatically without manual re-entry.

2. **Creation Features Connect Together (`Tasks + Projects + Voice + Dictation + AI`):**
   - Before saving a task or project, leaders can **dictate by voice** to auto-fill title, description, priority, and due date, refine wording using **AI Suggestions** (which remembers company product names/terms over time), attach **Voice Notes** for description/special notes, and pick **multiple assignees** at once (creating an independent tracked copy per person).
   - If a task belongs to a **Project**, it automatically inherits the project's Head and QA and limits assignment to the project's **Team Members** (when defined). If created from a **Project Point**, finishing that task updates the project's completion progress automatically.

3. **Leadership Delegation Connects to Department Heads (`Optional Deadlines`):**
   - When the **Founder, CEO, or COO** assigns work through an intermediate **Department Head** without specifying a date, the system holds the task or project in a **"Deadline Pending"** state and alerts that Head. Once the Head enters the deadline and releases it, the employee/team is notified and the tracking clock starts.

4. **Daily Execution Connects Timers, Blockers & Calendar (`Execution ↔ Time ↔ Calendar`):**
   - Starting work activates the **top-bar live timer**; switching to another task or project pauses the first one automatically so only one timer runs at a time.
   - Raising a **work-stopping blocker** changes the task to **Blocked** and immediately stops the running timer so waiting time is separated from active work time; once the last blocking issue is resolved, the task returns to its prior state. Anyone assigned to solve a blocker can see and resolve it even if they sit in another department.
   - If a timer is left running unattended, **4-hour / 8-hour / evening check-ins** prompt the user, and it auto-closes at **10 hours** or **10:00 PM** for confirmation — or employees can enter **Daily Manual Hours** if they forgot to start the timer.
   - All deadlines honor the **Working Calendar** (weekends: Sundays + 2nd & 4th Saturdays + custom company holidays) and warn if a deadline lands on an off-day.

5. **Overdue Accountability Connects Deadlines, Delays & Miss History:**
   - Every task deadline lands at end of working day (**6:30 PM** default) with a **40-minute grace period**.
   - Finishing after grace requires a **Delay Explanation**, which goes to the **Department Head / Manager** first before leadership sees it. Approving a delay can grant a **revised deadline** while permanently preserving the **original deadline** in history.
   - Every missed deadline updates the employee's **`Missed ×N` counter**, visible across Employee lists, Delay Reviews, Accountability cards, and Reports.

6. **Review Chain Connects QA, Department Heads & Leadership:**
   - Submitting work moves through **`QA → Department Head → CEO / Founder`**. Any missing stage (or stage where the reviewer is the same person who did the work) is skipped cleanly. Bugs found send work back to the employee; verified tasks close the loop and notify everyone involved.

7. **Notifications, Department Reminders & Reporting Run Continuously Across Everything:**
   - Every assignment, transfer, comment (`10`-minute author edit window, scoped `@mentions`), blocker, bug report, deadline change, and review triggers live **Notification Bell** alerts (checked every few seconds with sound option) and formatted **Email Alerts**, while scheduled **Reminder Rules** follow up before due dates (`24h`, `2h`, due day) and overdue working days (`+1`, `+3`, `+7`).
   - Meanwhile, non-project departments (**Accounts, HR, Sales, Digital Marketing**) run their own recurring **Department Reminders** (renewals, compliance, pitches, ad recharges, birthdays, and work anniversaries).
   - Every completed task, tracked hour, manual log, blocker wait time, delay, and rework feeds directly into **Dashboards**, **Team Workload**, **8 Exportable Reports (CSV/Excel)**, and the **Audit Log**.
