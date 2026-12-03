# SeaWind TMS — Complete QA & Feature Testing Guide (Version 1: Part 1 + Part 2)

> **Audience:** Manual QA testers, UAT reviewers, and developers verifying every feature end-to-end before release.  
> **Scope:** Covers **every active feature** across authentication, multi-company setup, hierarchy, tasks, projects, QA review chains, voice notes, speech-to-text, AI assistant, time tracking, deadlines/delays, blockers, notifications, department reminders, reports, and system administration.

---

## Table of Contents

1. [Environment, URLs & Starting State](#1-environment-urls--starting-state)
2. [Roles, Ranks & Access Matrix](#2-roles-ranks--access-matrix)
3. [Recommended 15-Minute Test Data Setup](#3-recommended-15-minute-test-data-setup)
4. [Module 1 — Authentication, Founder Registration, Account Settings & OTP](#4-module-1--authentication-founder-registration-account-settings--otp)
5. [Module 2 — Multi-Company Setup, Logos & Data Isolation](#5-module-2--multi-company-setup-logos--data-isolation)
6. [Module 3 — Departments, Hierarchy Blueprint, Invites & Employees](#6-module-3--departments-hierarchy-blueprint-invites--employees)
7. [Module 4 — Task Creation (Multi-Assignee, Voice Notes, STT & AI Assist)](#7-module-4--task-creation-multi-assignee-voice-notes-stt--ai-assist)
8. [Module 5 — Task Lifecycle, Review Chain (QA → Head → Leadership) & Transfers](#8-module-5--task-lifecycle-review-chain-qa--head--leadership--transfers)
9. [Module 6 — Projects, Project Points, Team Scoping & Project Review](#9-module-6--projects-project-points-team-scoping--project-review)
10. [Module 7 — Time Tracking, Active Timer Bar & Daily Manual Hours](#10-module-7--time-tracking-active-timer-bar--daily-manual-hours)
11. [Module 8 — Deadlines, Overdue Grace, Delay Reviews, Misses & Extensions](#11-module-8--deadlines-overdue-grace-delay-reviews-misses--extensions)
12. [Module 9 — Comments, @Mentions & Blockers](#12-module-9--comments-mentions--blockers)
13. [Module 10 — Notifications, Email Outbox & Background Jobs (Cron)](#13-module-10--notifications-email-outbox--background-jobs-cron)
14. [Module 11 — Department Reminders (Accounts, HR, Sales, Digital Marketing)](#14-module-11--department-reminders-accounts-hr-sales-digital-marketing)
15. [Module 12 — Dashboards, Workload, Calendar, Reports (CSV/XLSX) & Audit Log](#15-module-12--dashboards-workload-calendar-reports-csvxlsx--audit-log)
16. [Sign-Off Checklist & Bug Reporting Template](#16-sign-off-checklist--bug-reporting-template)

---

## 1. Environment, URLs & Starting State

### 1.1 Access URLs
| Environment | Frontend UI | Backend API | Health Check |
|---|---|---|---|
| **Production (cPanel)** | `https://aitms.seawindsolution.com` | `https://api.aitms.seawindsolution.com/api/v1` | `https://api.aitms.seawindsolution.com/healthz` |
| **Local Development** | `http://localhost:5173` | `http://localhost:8000/api/v1` (proxied via `/api`) | `http://localhost:8000/healthz` |

### 1.2 Realistic Health & Error Behavior
- `GET /healthz` (and `GET /` on API-only servers) dynamically checks live MySQL connectivity and Alembic migration revision (`0032`):
  - Returns **`200 OK`** only when DB is connected and `up_to_date: true`.
  - Returns **`503 Service Unavailable`** if MySQL is stopped, unreachable, or behind schema migrations (never hardcoded `200`).
- Look at the bottom footer on `/login` (`Build ... · API ...`) to confirm which API host the UI is connected to.

### 1.3 Clean Database Starting State (`tms_db_dump.sql`)
- Starts with **`0` user/employee/company/task rows**.
- Pre-populated with only **11 system priority tables** (`alembic_version`, `roles`, `permissions`, `role_permissions`, `departments` holding `MGMT` & `UNASSIGNED`, `notification_rules`, `reminder_rules`, `work_calendar_rules`, `system_settings`, `task_categories`, `task_types`).
- Database uses `utf8mb4` (`utf8mb4_unicode_ci`) across all 66 tables.

### 1.4 Multi-Account Browser Testing Tip
- In production (`TMS_ENV=prod`), the refresh cookie is shared per browser profile. To test **multiple roles simultaneously** (e.g., Founder, Head, QA, Employee), open each account in a **separate Chrome/Edge browser profile** or **Incognito/Private window** (note the browser tab title automatically displays `<Full Name> · SeaWind` so tabs are easy to tell apart).

---

## 2. Roles, Ranks & Access Matrix

Verified from `backend/app/modules/rbac/seed.py` (`SEED_VERSION = 15`):

| Role Code | Display Name | Rank | Scope & Core Capabilities | Cannot Do |
|---|---|---:|---|---|
| `owner` | **Owner (Founder)** | **120** | Full `organization` scope across all 29 permissions: companies, employees, roles, audit log, system settings, tasks, projects, final review, `Account Settings` (`/account-settings`), `System Control` (`/admin`). | Cannot review/verify own submitted task without proper checks. |
| `admin` | **Admin** | **110** | Organization setup & system admin (`employee.manage`, `department.manage`, `hierarchy.manage`, `role.manage`, `settings.manage`, `notification.rules.manage`, `audit.view`, all department reminders). | Has **no** task/project creation, assignment, or review authority (`dashboard.view = self`). |
| `ceo` | **CEO** | **90** | Full `organization` scope for all work operations (companies assigned to them, tasks, projects, reviews, delays, reports, department reminders). | Does **not** have `role.manage`, `settings.manage`, `notification.rules.manage`, or `audit.view`. |
| `manager` | **Manager / COO** | **70** | `organization` view scope (`task.view`, `time.view`, `delay.view`, `blocker.view`, `report.view/export`, `dashboard.view`), `organization` employee/dept management, `team` task editing/verification/hierarchy. | Does **not** access Roles/Settings/Audit Log. |
| `department_head` | **Department Head** | **50** | `department` scope for tasks, projects, delays, extensions, blockers, workload, reports, and department reminders (if dept is Account/HR/Sales/DM). | Cannot view other departments' tasks or org-wide admin settings. |
| `sub_head` | **Department SubHead** | **40** | `department` scope matching Head operational task/delay/blocker review duties; can assign peer leaders (`PEER_LEADER_ROLES`). | Cannot access org-wide setup/admin tabs. |
| `employee` | **Employee** | **10** | `self` scope only: view/work on own tasks & assigned projects, log time/manual hours, raise blockers, request extensions, explain delays, comment. | Cannot create/assign tasks, change deadlines/priority, view other employees' tasks, or access `/reminders`. |

> **Security Isolation Rule:** When a user tries to access a task, project, or blocker outside their visibility scope via direct URL, the API returns **`404 Not Found`** (not `403`) so unauthorized IDs cannot be probed.

---

## 3. Recommended 15-Minute Test Data Setup

To test every workflow smoothly from a clean DB:

1. **Register the Founder (`/founder-signup`):**
   - Go to `/login` -> click **"Register as Founder →"** (`/founder-signup`).
   - Register Founder (e.g., `founder@yourdomain.com`). Complete email OTP if `TMS_OTP_ENABLED=true`.
   - Use **real mailboxes you can read** if testing email OTP, password reset, and task email alerts!
2. **Create Companies (`/companies`):**
   - Create at least **2 companies** (e.g., `SeaWind Tech` & `SeaWind Labs`) and upload distinct PNG/JPG/WebP logos so multi-company scoping & logos can be verified.
3. **Create Departments (`/departments`):**
   - Create `Engineering` (code `ENG`), `QA` (code `QA`), `Accounts` (`ACC`), `HR` (`HR`), `Sales` (`SALES`), `Digital Marketing` (`DM`) — sharing `Engineering` across both companies if testing shared departments.
4. **Create Core Test Team (`/role-emails` or `/employees`):**
   - **CEO** (`ceo@yourdomain.com`) + assign to Company 1 via `/companies`
   - **COO / Manager** (`manager` role, `job_title` containing `COO` if verifying `"COO Panel"` label)
   - **Department Head** (Engineering) & **SubHead** (Engineering)
   - **2 Developers** (`employee` role, Engineering, reporting to Department Head)
   - **1 QA Tester** (`employee` role, QA department, set as QA member on department/project/task)
   - **1 Accounts/HR Head** (for Department Reminders testing)
5. **Configure Reporting Lines (`/hierarchy`):**
   - Set: `Developers -> Engineering Head -> COO/Manager -> CEO`.

---

## 4. Module 1 — Authentication, Founder Registration, Account Settings & OTP

### 4.1 Founder Self-Registration (`/founder-signup`)
| ID | Steps | Expected Result |
|---|---|---|
| AUTH-01 | On `/login`, click **"Register as Founder →"**. Fill Full name, Email, Password (`< 10` chars or missing digit/uppercase). Submit. | Validation rejects weak passwords (`WEAK_PASSWORD`: needs `>= 10` chars, upper + lower case, and a digit). |
| AUTH-02 | Enter valid details (`>= 10` chars, mixed case + digit) and click **Create Founder Account**. | Account created with `owner` role (`rank 120`) in `UNASSIGNED` holding dept. If OTP is enabled (`TMS_OTP_ENABLED=true`), redirects to 6-digit OTP verification; if disabled, signs in directly. |
| AUTH-03 | Submit >5 `founder-signup` requests rapidly from same IP. | Rate limit triggers HTTP `429` protection. |

### 4.2 Login, Lockout, OTP & Password Reset (`/login`, `/forgot-password`)
| ID | Steps | Expected Result |
|---|---|---|
| AUTH-04 | Enter unknown email on `/login`. | Shows `USER_NOT_FOUND` message with shortcut link to `/signup?email=...`. |
| AUTH-05 | Enter valid email + wrong password **1 to 4 times**. | Shows `INCORRECT_PASSWORD` with remaining attempt count (`5` max before lock) and link to `/forgot-password`. |
| AUTH-06 | Enter wrong password **5th time**. | Account locks for **`15` minutes** (`ACCOUNT_LOCKED`). Valid password during lock still fails until lock expires or password reset completes. |
| AUTH-07 | Login with valid credentials (OTP enabled). | 6-digit code emailed (valid `10` min). Test: wrong code fails; `5` wrong codes invalidate challenge; **Resend** button unlocks after **`30` seconds** (max `5` resends). |
| AUTH-08 | Login with **"Remember me on this device"** checked vs unchecked, refresh page (`F5`). | Session persists cleanly across reload via refresh token/cookie. |
| AUTH-09 | Click **Forgot password?** -> enter email -> use reset link/token -> set new strong password. | Resets password, clears lockout, revokes old tokens, allows login with new password. |
| AUTH-10 | Click **Logout** -> press browser **Back** button. | Redirects to `/login`; protected routes cannot render stale private data; notification bell polling stops. |

### 4.3 Self-Signup, Invite Pre-Fill, Onboarding & Pending Approval (`/signup`)
| ID | Steps | Expected Result |
|---|---|---|
| AUTH-11 | Admin/Founder invites `dev1@yourdomain.com` via `/role-emails` for Company A + Engineering. Open `/signup` and enter that email. | `GET /api/v1/auth/invite-info` auto-detects the pending invite and pre-configures company/department/role cleanly. |
| AUTH-12 | Sign up with an **uninvited** email -> verify OTP -> log in. | Lands on `/onboarding` (if `pending_setup`, user chooses department & designation) OR `PendingApproval` screen if company rules require leadership approval (`Employees -> Pending Approvals -> Approve / Reject`). |

### 4.4 Founder Account Settings (`/account-settings`)
| ID | Steps | Expected Result |
|---|---|---|
| AUTH-13 | Log in as Non-Owner (e.g. CEO/Admin/Employee) and navigate to `/account-settings`. | Sidebar does not show **Account Settings**; visiting `/account-settings` directly displays `"You do not have access to this page."` |
| AUTH-14 | Log in as **Owner (Founder)** -> open **Account Settings** -> **Change Password** (mismatch vs matching). | Mismatched confirm fails locally; matching strong password + valid current password succeeds via `POST /api/v1/auth/change-password`. |
| AUTH-15 | On **Account Settings** -> **Change Email** -> enter new email -> click **Update Email**. | Calls `PATCH /api/v1/auth/me/email`, shows confirmation, revokes active sessions server-side, logs user out after ~2 seconds, and requires signing in with the **new** email. |

---

## 5. Module 2 — Multi-Company Setup, Logos & Data Isolation

| ID | Steps | Expected Result |
|---|---|---|
| CO-01 | As Founder (`/companies`), click Add Company -> enter Company Name (`>= 2` chars), optional Code, upload PNG/JPG logo. | Logo uploads via `/api/v1/companies/upload-logo`, saves to `company_logos` table in MySQL (`LONGBLOB`), and renders in Companies list and dashboard cards across server restarts/cPanel deploys. |
| CO-02 | Assign a CEO (`company_ceos`) to **Company A only** (not Company B). Log in as that CEO. | CEO sees Company A departments, employees, projects, tasks, and notifications — **never** Company B-only data. |
| CO-03 | Edit Company details (`PATCH /api/v1/companies/{id}`), replace logo, and test **Delete Company** on a test company with employees/tasks vs empty company. | Edits/logo update save cleanly; deleting a company cleans child links safely (`0` PK/FK errors) and removes it without orphaned broken views. |

---

## 6. Module 3 — Departments, Hierarchy Blueprint, Invites & Employees

### 6.1 Departments (`/departments`)
| ID | Steps | Expected Result |
|---|---|---|
| ORG-01 | Create a new department (`POST /api/v1/departments`) and link it to multiple companies (`/departments/{id}/companies`). | Department appears under all linked companies (shared department support). |
| ORG-02 | Assign Department **Head** (`/departments/{id}/head`), **SubHead** (`/subhead`), **Leaders** (`/leaders`), and **QA** (`/qa`). Test **"Regroup members under head"**. | Assigned users gain corresponding dept leadership/QA roles; regroup updates reporting lines for department members whose rank <= Head's rank (without creating cycles). |
| ORG-03 | Try deleting system department (`MGMT` / `UNASSIGNED`) or non-empty department vs empty department. | System/non-empty departments rejected (`SYSTEM_DEPARTMENT` / `DEPARTMENT_NOT_EMPTY`); empty custom department deletes cleanly without FK constraint failures. |

### 6.2 Pre-Invite Org Hierarchy Blueprint (`/hierarchy`)
| ID | Steps | Expected Result |
|---|---|---|
| ORG-04 | Open **Hierarchy** (`/hierarchy`) -> create **Org Positions** (`POST /api/v1/hierarchy/positions`) before inviting employees (e.g., `"Backend Lead"` reporting to CEO seat, `"Dev 1"` reporting to `"Backend Lead"`). | Visual org chart renders seats and reporting hierarchy cleanly (`Interactive Organization Chart` & `Reporting Lines Directory`). |
| ORG-05 | Create a direct invite linked to one of the blueprint positions (`position_id` / `reports_to_employee_id`). Have the invitee sign up. | Newly created employee automatically links to the blueprint seat and manager reporting line. |
| ORG-06 | Attempt to create a **circular reporting relationship** (A reports to B while B reports to A). | Backend rejects cycle with clear validation error. |

### 6.3 Employees, Invites & Roles (`/employees`, `/role-emails`, `/roles`, `/admin`)
| ID | Steps | Expected Result |
|---|---|---|
| ORG-07 | Create an employee directly on `/employees` -> **Add Employee Directly**. Inspect generated employee code. | Auto-generated code uses `SW-XXXXXX` format (`SW-` + alphanumeric). |
| ORG-08 | On `/employees`, try editing/deactivating an **Owner** or **Admin** account as non-owner/lower rank. | Blocked (`403 Forbidden`); protected accounts cannot be deactivated or demoted by subordinates. |
| ORG-09 | **Deactivate** an employee (`POST /employees/{id}/deactivate`), check login with their account -> then **Reactivate**. | Deactivated user cannot sign in (`ACCOUNT_INACTIVE`); reactivation restores access cleanly. |
| ORG-10 | Admin opens `/roles` -> edit a custom/system role permission scope and verify `/admin` (**System Control**) tabs. | Permission updates reflect immediately for affected users on next API call / reload. |

---

## 7. Module 4 — Task Creation (Multi-Assignee, Voice Notes, STT & AI Assist)

Screen: **`/tasks/new`** (available to Owner, CEO, Manager/COO, Department Head, SubHead — **not** plain Employee).

### 7.1 Single & Multi-Assignee Validation
| ID | Steps | Expected Result |
|---|---|---|
| TSKC-01 | Submit blank form or title `< 3` chars or empty description (when no voice note attached). | Form / API rejects short title (`min_length=3`) and requires description or attached voice note. |
| TSKC-02 | Enter past `due_date` (yesterday). | Rejected: past deadlines are disallowed. |
| TSKC-03 | Attempt to assign a task upward to someone who **outranks** you (e.g., Head tries assigning task to CEO/Founder). | Blocked/disallowed; assignee dropdown restricts to eligible targets and API enforces rank/scope rules. |
| TSKC-04 | Expand **Multi-Assignee** picker -> select **3 assignees** -> optionally attach Voice Note -> Submit. | Creates **3 individual tasks** (1 per assignee), cloning instructions/description/voice notes cleanly across all 3 tasks and notifying each assignee. |

### 7.2 Optional Deadlines (`deadline_pending`) by Founder / CEO / COO
| ID | Steps | Expected Result |
|---|---|---|
| TSKC-05 | As **Founder / CEO / COO**, assign a task to an Employee **under a Department Head**, and **leave `due_date` blank**. | Task creates in `deadline_pending = true` state; Task Detail shows **"Deadline pending — Task held for {assignee}"**; Head receives `TASK_DEADLINE_NEEDED` notification & email. |
| TSKC-06 | As **Department Head** or **Employee** (with no Head above), try creating a task with blank `due_date`. | Rejected — only Founder/CEO/COO can omit the deadline when an intermediate Head sits in the chain. |
| TSKC-07 | Log in as that **Head** -> open the task -> click **Set Deadline & Release** (`POST /tasks/{id}/set-deadline`). | Sets initial deadline, clears `deadline_pending`, records deadline history, and fires `TASK_DEADLINE_SET` notification to assignee & loop. |

### 7.3 Voice Notes (`VoiceNoteInput.tsx`)
| ID | Steps | Expected Result |
|---|---|---|
| TSKC-08 | Record a browser audio clip OR upload `.webm`/`.mp3`/`.wav`/`.m4a`/`.ogg` for `description`, `special_note`, or `general` (up to `25 MB`). | Uploads draft to `POST /api/v1/voice-notes`; creates task **even with empty text description** if description voice note is attached. |
| TSKC-09 | On Task Detail, test **Play/Pause**, **1x / 1.5x playback speed**, **Download**, and **Delete** (creator vs unauthorized user). | Audio streams securely (`GET /voice-notes/{id}/stream`) only to users who can view the task; non-authorized users get `404`/`403`. |
| TSKC-10 | Try uploading a renamed non-audio file (e.g. `.txt` renamed to `.mp3`). | Server checks magic-byte file signature and rejects invalid audio. |

### 7.4 Free Speech-to-Text Smart Dictation (`SpeechToText.tsx`)
| ID | Steps | Expected Result |
|---|---|---|
| TSKC-11 | Click the **Smart Voice Dictation** bar on `/tasks/new` or `/projects` -> speak: *"High priority bug fix for login page timeout due tomorrow..."* -> Stop & Apply. | In Chrome/Edge: live Web Speech transcript populates -> calls `POST /api/v1/ai/parse-transcript` and auto-fills extracted `title`, `description`, `special_note`, `priority`, and `due_date`. In Firefox (without Web Speech API): falls back to MediaRecorder -> `POST /api/v1/ai/transcribe`. |

### 7.5 AI Task Assistant (`AiAssistModal.tsx`)
| ID | Steps | Expected Result |
|---|---|---|
| TSKC-12 | Enter a task **Title** containing an unknown product/domain term -> click **AI Assist**. | Returns either `READY` suggestions (`description` + `special_note`) OR `NEEDS_CONTEXT` asking about the unknown term. |
| TSKC-13 | Fill in **Learn Entity** (`POST /api/v1/ai/learn-entity`) with description & tech stack -> re-run **AI Assist** -> Apply (Replace vs Append). | Remembers company term across future tasks (`GET /ai/entities`), regenerates tailored text, and inserts into Description/Special Note cleanly. |

---

## 8. Module 5 — Task Lifecycle, Review Chain (QA → Head → Leadership) & Transfers

### 8.1 Core Status Transitions
Valid status graph:  
`assigned -> acknowledged -> in_progress -> (on_hold / blocked) -> under_review -> completed`, plus `reopened` and `cancelled`.

| ID | Steps | Expected Result |
|---|---|---|
| TSK-01 | As Employee on `assigned` task: click **Acknowledge** (`POST /tasks/{id}/acknowledge`), then **Start** (`POST /tasks/{id}/start`). | Status updates `assigned -> acknowledged -> in_progress`; timeline logs every transition; active timer starts automatically. |
| TSK-02 | Click **Update progress** -> enter `%` (`0`–`100`) and short note (`< 3` chars vs `>= 3` chars). | Note `< 3` chars rejected; valid note updates `progress_pct` & logs progress event. |
| TSK-03 | Click **Put on hold** (reason required `>= 3` chars) -> then **Resume from hold**. | Timer pauses on hold; resumes cleanly on **Resume from hold** (`in_progress`). |
| TSK-04 | Try **Mark complete / Submit for review** with summary `< 5` chars or `tested = false` without `test_notes`. | Validation blocks empty/short assurance summary and requires `test_notes` if untested. |

### 8.2 Sequential QA → Head → CEO/Owner Review Loop
Setup: Task has **Developer** (assignee), **QA Tester**, and **Department Head**.

| ID | Steps | Expected Result |
|---|---|---|
| TSK-05 | Developer completes work -> submits assurance (`POST /submit-for-review`). | Status becomes `under_review`, stage = **`qa`**. QA receives app notification & email. Head and Owner do **not** get review permission yet. |
| TSK-06 | While stage is `qa`, log in as **Head** or **Owner** and try to approve/verify. | Action blocked (`not allowed` / hidden) — QA must act first. |
| TSK-07 | Log in as **QA Tester** -> choose **Reject / Report bugs** without comment vs with bug description + optional bug sheet URL. | Comment required; submitting moves task to **`reopened`**, notifies Developer & loop, and Developer can fix & re-submit back to **`qa`** stage. |
| TSK-08 | QA marks **Approve (all bugs solved)** (`POST /tasks/{id}/review`). | Advances stage **`qa` -> `head`**. Head receives notification & email. |
| TSK-09 | Head chooses **Approve** (`POST /tasks/{id}/review`). | Advances stage **`head` -> `leadership`** (CEO / Owner both notified). |
| TSK-10 | CEO **or** Owner clicks **Verify** (`POST /tasks/{id}/verify`). | Status becomes **`completed`**. Loop notified. |
| TSK-11 | **Edge cases to test:** (a) Task with no QA & no Head -> finishes directly to `leadership`; (b) Task where `assignee == QA` -> skips QA stage automatically; (c) Task created by CEO -> test **Submit to Owner** (`POST /submit-to-owner`); (d) Completed task -> Head/Owner clicks **Revert** (`POST /revert`) with reason -> moves back to **`reopened`**. | Stages with missing/self-conflicted reviewers skip automatically; nobody reviews their own work; Revert restores task to `reopened` cleanly. |

### 8.3 Task Edit, Priority, Transfer (Reassign), Cancel & Delete
| ID | Steps | Expected Result |
|---|---|---|
| TSK-12 | Change Priority (`POST /tasks/{id}/priority`) or Transfer Task (`POST /tasks/{id}/reassign`) to another employee. | Transfer resets open task to `assigned` for new assignee and fires transfer alerts to loop + CEO/COO/Founder. |
| TSK-13 | Head/Leader clicks **Take ownership** (`POST /tasks/{id}/take-ownership`) on a department task. | Assigns caller into active oversight/ownership chain cleanly. |
| TSK-14 | Cancel task (reason `>= 3` chars required), verify closed/cancelled task cannot be edited; test **Restore** if Owner/CEO. | Cancelled/completed tasks block regular edits; Owner/CEO can restore cancelled task back to `assigned`. |
| TSK-15 | Click **Delete Task** (`DELETE /api/v1/tasks/{id}`) as Manager/Head vs Founder/CEO. | **Only Founder & CEO** can permanently delete a task (`204`/clean delete including comments, voice notes, time logs, blockers); lower ranks get `403`. |

---

## 9. Module 6 — Projects, Project Points, Team Scoping & Project Review

Screens: **`/projects`** and **`/projects/:id`**.

| ID | Steps | Expected Result |
|---|---|---|
| PRJ-01 | As **Head/SubHead**, try creating a project without `ends_on` (deadline) or with `ends_on < starts_on` or past `ends_on`. | Rejected (`ends_on` mandatory for Head/SubHead; past dates and end-before-start blocked). |
| PRJ-02 | As **Founder / CEO / COO**, create a project with **blank `ends_on`** when a Department Head is assigned. | Project enters **`deadline_pending`** (`"Project deadline pending — Held before team release"`); Head receives `PROJECT_DEADLINE_NEEDED` and releases it via **Set Deadline & Release Project** (`POST /projects/{id}/set-deadline`). |
| PRJ-03 | Add **Team Members** (`member_ids`), **Head(s)**, **QA(s)**, **Voice Notes**, and **Project Points** (`Add point` -> title/details/expected result). | Members, Head, QA, and CEO/Owner get project notifications & emails including deadline and expected result. |
| PRJ-04 | Try creating a task under this project for an employee **outside** the project's `member_ids` team. | Rejected — when team members are defined on a project, tasks can only go to team members; tasks also auto-inherit project's Head & QA. |
| PRJ-05 | Click **Assign task** on a Project Point (`POST /projects/{id}/points/{pid}/assign`), edit/toggle/delete an unassigned point. | Point converts into a linked task (`point` status updates); edited/deleted points save cleanly. |
| PRJ-06 | Try clicking **Mark project completed** (`POST /projects/{id}/complete`) while a point is unassigned or a linked task is incomplete. | Blocked until **all points are assigned** AND **all linked tasks are `completed`**, then Head approves -> Founder/CEO marks completed. |
| PRJ-07 | Edit project as Creator (COO/Head/SubHead) vs Non-creator Head vs Founder/CEO; Delete test project as Founder/CEO. | Creators/Founder/CEO can edit; Founder/CEO can delete cleanly (`DELETE /projects/{id}`) with full child cleanup. |

---

## 10. Module 7 — Time Tracking, Active Timer Bar & Daily Manual Hours

Screens: **Top Header Active Timer Bar**, Task/Project Detail timer buttons, and **`/time`** (`TimeTracking.tsx`).

| ID | Steps | Expected Result |
|---|---|---|
| TIME-01 | Start timer on **Task A** -> observe top header active timer bar -> navigate across pages & reload (`F5`). | Server-side timer state (`GET /api/v1/time/active`) keeps running smoothly across page navigation and reloads. |
| TIME-02 | Start timer on **Task B** (or **Project P** `POST /projects/{id}/start`) while Task A timer is running (`switch: true`). | Confirms switch -> pauses Task A's open `TimeLog` and starts Task B / Project P timer automatically (only 1 active timer per employee). |
| TIME-03 | Click **Pause** (`POST /.../pause`) and **Stop/End** (`POST /.../stop`). | Recorded active minutes match elapsed work duration accurately; zero time logged while task is `blocked` or `on_hold`. |
| TIME-04 | Leave timer idle past check-in threshold / test `POST /admin/jobs/timer-guard` (admin) -> open **Unconfirmed Sessions**. | Auto-closed idle session appears in `GET /time/unconfirmed`; employee can **Confirm** (or shorten `ended_at` only earlier) or submit **Adjust** / **Missing Time Correction** (`POST /time/corrections`) for Manager approval (`approve`/`reject`). |
| TIME-05 | Open **Daily Hours** (`/time`) -> click **Log Manual Hours (Forgot Start / End?)** (`POST /time/manual-daily`). Test `0h 0m`, `> 16h`, or note `< 3` chars, then valid `2h 30m` on a task/project. | Invalid inputs rejected; valid manual log saves cleanly and immediately updates **Today**, **Avg / Day**, **Avg / Task**, and the **Project / Task Breakdown** (`GET /time/daily-summary`). |

---

## 11. Module 8 — Deadlines, Overdue Grace, Delay Reviews, Misses & Extensions

Screens: **`/tasks/:id`** & **`/delays`** (`DelayReviews.tsx`).

### 11.1 Deadline Format & Non-Working Days
| ID | Steps | Expected Result |
|---|---|---|
| DL-01 | Verify deadlines use date-only (falling at `18:30` `Asia/Kolkata` EOD) and try setting a **Sunday / 2nd Saturday / Company Holiday** as deadline. | Sending timestamp in API rejected; choosing a non-working day shows a non-blocking **warning** (`warnings[]`) while permitting submission if confirmed. |

### 11.2 40-Minute Overdue Grace & Delay Explanations
| ID | Steps | Expected Result |
|---|---|---|
| DL-02 | Test finishing a task **`< 40` minutes** after its deadline (`18:30`–`19:10` IST). | Finishes **without** requiring a delay reason (`overdue_grace_minutes = 40`). |
| DL-03 | Test finishing a task **`> 40` minutes** past deadline without delay explanation vs submitting Delay Reason (`reason`, `progress_pct`, `work_completed`, `remaining_work`, `expected_date`, optional attachment). | Finish is blocked until delay reason is submitted (or `late_reason` supplied). Delay enters **`/delays`** review queue. |
| DL-04 | Verify delay visibility: check **CEO / Owner** view **before** Head/Manager reviews it -> then Head/Manager submits `POST /delay-reasons/{id}/review` (`accepted`, `clarification_requested`, `rejected`, `escalated`, or **`revised_deadline_approved`** with `due_date`). | CEO/Owner does **not** count unapproved delay until Head/Manager releases/escalates it. Choosing `revised_deadline_approved` updates the task's deadline and notifies employee, loop, CEO, and Founder. |

### 11.3 Deadline Miss Tracker & Extension Requests
| ID | Steps | Expected Result |
|---|---|---|
| DL-05 | After a task misses its deadline, inspect **Employees**, **Delay Reviews**, **Dashboard**, and **Task Accountability**. | **`Missed ×N`** badges increment cleanly; clicking opens `DeadlineMissModal` (`GET /me/deadline-misses`, `/deadline-misses/summary`, `/employees/{id}/deadline-misses`) showing exact history. |
| DL-06 | Employee requests an **Extension** (`reason >= 10` chars, future `due_date`). Manager approves/declines (optionally overriding `due_date`). | `original_due_at` stays preserved permanently in **`deadline-history`** (`GET /tasks/{id}/deadline-history`) while `due_at` updates only on approval. |

---

## 12. Module 9 — Comments, @Mentions & Blockers

Screens: **`/tasks/:id`** & **`/blockers`**.

| ID | Steps | Expected Result |
|---|---|---|
| COL-01 | Post a `comment`, `question`, and `clarification` (test long text `1500+` chars with line breaks) and type `@` to open mention autocomplete. | Full text + line breaks saved & mailed to everyone in the task loop (**not** the author); `@mentions` list (`GET /tasks/{id}/mentionable`) strictly offers people involved in the task. |
| COL-02 | Edit your own comment **within 10 minutes**, then try after 10 minutes (or try editing someone else's comment). | Editable for `10` minutes by author (`PATCH /comments/{id}`); locked after 10 min; original text preserved in audit trail. |
| COL-03 | Raise a **Blocker** with **`blocks_work = true`** while employee's timer is running on `in_progress` task. | Task status immediately flips to **`blocked`**, `status_before_block` saves `in_progress`, and the active timer **stops cleanly**. |
| COL-04 | Assign blocker owner (`POST /blockers/{id}/assign`) to someone outside that dept -> log in as that blocker owner. Test **Acknowledge -> Start -> Reply -> Resolve -> Reopen -> Close -> Escalate**. | Assigned `owner_user_id` can see and act on that blocker even if outside their normal dept (`GET /blockers/{id}`). Resolving/closing the **last** open `blocks_work=true` blocker automatically restores the task back to `in_progress` (`status_before_block`). |

---

## 13. Module 10 — Notifications, Email Outbox & Background Jobs (Cron)

Screens: **Bell Icon**, **`/notifications`**, and **`/admin/notifications`** (`AdminNotifications.tsx`).

| ID | Steps | Expected Result |
|---|---|---|
| NOTIF-01 | Trigger task assignment / comment / blocker in Browser A while logged in as recipient in Browser B (wait up to `20s` without refreshing). | Notification bell unread badge updates automatically (~`20s` poll); opening bell fetches latest; **Mark read** and **Mark all read** decrement counter cleanly. |
| NOTIF-02 | Open `/notifications` preferences -> toggle categories / mute preferences (`PUT /me/notification-preferences`). | Updates persist and control future non-critical alert delivery. |
| NOTIF-03 | As Admin/Owner, open **Notifications & Jobs** (`/admin/notifications`): inspect **Notification Rules** (`194` seeded rules), **Reminder Rules** (`7` rules), **Email Logs**, and **Jobs Status**. | Can toggle rules, view `sent`/`failed` email logs (and **Retry** failed emails via `POST /admin/email-logs/{id}/retry`), check cron heartbeat/failures, and click **"Run a pass now"** (`POST /admin/jobs/run-now`). |
| NOTIF-04 | Verify automated **Reminder Rules** schedule: `24h` before due, `2h` before due, at due (`18:30`), `+1`, `+3`, `+7` working days overdue (escalating assignee -> line -> CEO -> Owner); and project reminders (`-1d`, `0d`, overdue). | Outgoing reminders fire once per rule per milestone and stop automatically once completed, cancelled, or deadline moves. |

---

## 14. Module 11 — Department Reminders (Accounts, HR, Sales, Digital Marketing)

Screen: **`/reminders`** (`Reminders.tsx`, minimum rank `> 10` AND belonging to / leading an eligible department, or Founder/CEO/Admin).

| ID | Steps | Expected Result |
|---|---|---|
| REM-01 | Log in as **plain Employee (`rank 10`)** OR **Engineering Head** (`ENG` dept). Check sidebar & `/reminders`. | Sidebar hides **Reminders**; visiting `/reminders` directly shows access denied (`Forbidden`). |
| REM-02 | Log in as **Accounts / HR / Sales / Digital Marketing Head or SubHead** (or Founder/CEO/Admin). | Only see reminder tabs for their allowed department type(s) (`Founder`/`CEO`/`Admin` see all 4). |
| REM-03 | Create reminders across categories: **Accounts** (`insurance`, `tax_compliance`, `financial_audit` with amount), **Sales** (`client_contract_sla`, `lead_followup`, `quota_target`, `client_pitch`), **DM** (`ad_budget_recharge`, `campaign_deadline`, `social_media_schedule`, `seo_audit`) with recurrence (`none`, `daily`, `weekly`, `monthly`, `quarterly`, `yearly`) and `advance_notice_days` (e.g. `[7, 2, 0]`). | Saves cleanly (`POST /department-reminders`), shows upcoming `next_due_date`, supports **Edit**, **Toggle Active/Pause**, and **Delete**. |
| REM-04 | Under **HR**, update an employee's **Date of Birth** and **Joining Date** (`PUT /department-reminders/hr/employees/{id}`). | Saves HR dates cleanly so automated Birthday & Work Anniversary reminders compute and fire cleanly. |

---

## 15. Module 12 — Dashboards, Workload, Calendar, Reports (CSV/XLSX) & Audit Log

### 15.1 Role-Aware Dashboards & Activity Feed (`/`)
| ID | Steps | Expected Result |
|---|---|---|
| RPT-01 | View `/` as **Founder (`Owner`)**, **CEO**, **COO (`Manager`)**, **Head**, **Admin**, and **Employee**. | Sidebar top label reflects `"Founder"`, `"CEO Panel"`, `"COO Panel"`/`"Manager Panel"`, `"Dashboard"`; metrics reflect caller's exact RBAC scope (`organization` for Founder/CEO/COO, `department` for Head, `self` for Employee). |
| RPT-02 | On Founder/CEO/COO Dashboard, verify **Recent Leadership Activity** (`GET /api/v1/reports/recent-activity`). | Lists recent internal tasks, assignments, transfers, blockers, and project milestones across company scope; Employees/Heads receive `403` on this endpoint. |

### 15.2 Workload, Reports & Export (`/workload`, `/reports`, `/audit`, `/work-calendar`)
| ID | Steps | Expected Result |
|---|---|---|
| RPT-03 | Open **Team Workload** (`/workload`). | Shows open task count, overdue count, and load per person within caller's scope (`GET /api/v1/workload`). |
| RPT-04 | Open **Reports** (`/reports`), run all **8 reports** (`completion`, `on_time`, `overdue`, `extensions`, `time`, `rework`, `blockers`, `workload`) with filters (`department`, `assignee`, `priority`, `date_from`, `date_to`), and export both **CSV** and **XLSX**. | Every report loads within RBAC scope, distinguishes active hours vs elapsed time, and downloads valid `.csv` (UTF-8) and `.xlsx` spreadsheets. |
| RPT-05 | As Admin/Owner (`/admin` -> Holidays & Calendar), verify default working windows (`09:30–13:30`, `14:00–18:30`, Sundays + 2nd/4th Saturdays off), add a **Holiday** (`is_working_override = false` & `true`), and query `GET /api/v1/work-calendar`. | Calendar accurately flags weekends, holidays, and working overrides cleanly. |
| RPT-06 | Log in as **Owner** or **Admin** -> open **Audit Log** (`/audit`); then check as **CEO / Manager / Head**. | Owner & Admin see full tamper-evident action logs (`AUTH_LOGIN`, `TASK_*`, `DEPARTMENT_*`, `REPORT_EXPORTED`, `EMAIL_CHANGED`, etc.); CEO/Manager/Head have no access (`403` / hidden). |

---

## 16. Sign-Off Checklist & Bug Reporting Template

### 16.1 Quick Release Gate Checklist
- [ ] `GET /healthz` returns `200` with `current_revision: 0032` and returns `503` if DB is unreachable
- [ ] Founder `/founder-signup` + `/account-settings` (email change revokes session; password change works)
- [ ] Login OTP, 5-attempt lockout, Forgot Password, Invite pre-fill, Onboarding & Approval gate pass
- [ ] Multi-company isolation + MySQL company logos render cleanly
- [ ] Pre-invite hierarchy blueprint + shared departments + `SW-...` employee codes pass
- [ ] Multi-assignee tasks, optional Founder/CEO/COO deadlines, Voice Notes, STT dictation & AI Assist work end-to-end
- [ ] QA -> Head -> CEO/Owner sequential review chain, bug-report revert, and Founder/CEO task delete pass
- [ ] Projects + Points + Project Timer + team-only assignee enforcement + completion gate pass
- [ ] Live timer switching, idle check-in/unconfirmed adjustment & Daily Manual Hours (`/time`) pass
- [ ] 40-min overdue grace, Head-gated delay reviews, `revised_deadline_approved`, `Missed ×N`, and Extensions pass
- [ ] Scoped `@mentions`, 10-min comment edit, and work-blocking timer auto-stop/resume pass
- [ ] Notification bell `20s` polling, Admin Email Outbox retry, Cron `run-now`, and Department Reminders pass
- [ ] All 8 Reports + CSV/XLSX exports + Audit Log access restrictions pass

### 16.2 Bug Report Template
When reporting an issue, always include:
1. **Build & API line** (footer on `/login`, e.g., `Build 2026-12-02 ... · API api.aitms.seawindsolution.com`)
2. **Account Email & Role** (`owner`, `admin`, `ceo`, `manager`, `department_head`, `sub_head`, or `employee`)
3. **Page URL & Action Taken** (exact steps to reproduce)
4. **Expected vs. Actual Result** + full screenshot
5. **Browser Network JSON Error & `request_id`** (backend JSON errors include `{"code", "message", "details", "request_id"}`)
6. **Exact Timestamp** (note `Asia/Kolkata` company timezone)
