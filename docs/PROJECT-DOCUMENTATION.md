# SeaWind Task Management System (TMS) — Complete Project Documentation (Version 1: Part 1 + Part 2)

---

## 1. Project Scope

**SeaWind Task Management System (TMS)** is a multi-company enterprise task assignment, project delivery, accountability, time tracking, and operational reminder platform.

### 1.1 In-Scope Capabilities
- **Multi-Company & Shared-Department Organization:** A Founder (`owner`) can run one or more companies under one deployment, assign company-specific CEOs, store persistent company logos inside MySQL (`LONGBLOB`), share departments across companies, design pre-invite org hierarchy blueprints (`org_positions`), and manage role-based employee onboarding.
- **Role-Based Access Control (RBAC):** Seven ranked system roles (`owner` `120`, `admin` `110`, `ceo` `90`, `manager` `70`, `department_head` `50`, `sub_head` `40`, `employee` `10`) with granular resource/scope policies (`organization`, `department`, `team`, `self`) enforced server-side on every endpoint.
- **Task & Project Execution:** Single and multi-assignee task creation, structured project breakdowns (`ProjectPoint` items), optional deadline holding (`deadline_pending`) for Founder/CEO/COO assignments until a Department Head sets the release date, sequential multi-stage review chains (`qa` → `head` → `leadership`), rework/revert loops, task transfers, and leadership task/project deletion.
- **Voice, Dictation & AI Assistance:** Audio voice notes (`description`, `special_note`, `general`) stored with draft linking and authenticated streaming; dual-mode smart voice dictation (browser Web Speech API + backend `faster-whisper` / Gemini multimodal fallback); and AI description/note recommendations backed by company domain memory (`CompanyKnowledge`).
- **Active Time Tracking & Accountability:** Server-side live task timers and project timers, automatic idle check-ins (`4h`, `8h`, `19:00`) and cap enforcement (`10h` continuous / `22:00`), unconfirmed session review, manual daily hours entry, `40`-minute overdue grace window, Head-gated delay explanations, deadline extension history, and automated deadline-miss counters.
- **Collaboration, Reminders & Reporting:** Scoped threaded comments/questions/clarifications with `@mentions` (`10`-minute author edit window), work-stopping blockers with automatic timer pause and status restoration, rule-driven in-app notifications (`4`-second polling) and transactional email outbox/cron reminders, specialized Department Reminders (Accounts, HR, Sales, Digital Marketing), 8 analytics reports with CSV/XLSX export, working calendar/holiday rules, and tamper-evident audit logging.

### 1.2 Architectural Constraints & Boundaries
- **MySQL 8+ / MariaDB Only:** No SQLite, PostgreSQL, MongoDB, or Redis. Storage and engine validation enforce `mysql+pymysql://...` (`utf8mb4` / `utf8mb4_unicode_ci`). Schema revision `0032` operates with **0 `PRIMARY KEY`s**, **0 `FOREIGN KEY`s** (secondary indexes preserved on `AUTO_INCREMENT` `id` columns), and all non-auto_increment, non-generated columns `NULLABLE`.
- **cPanel Shared Hosting Compatible (No Docker / No Redis / No WebSockets):** Production backend runs through Phusion Passenger WSGI (`passenger_wsgi.py` → `a2wsgi` → FastAPI `app.main:app`) on Python `3.12.16`. Scheduled alerts/retries run via CLI cron (`app.jobs.run_once`) plus optional post-request email kick (`TMS_MAIL_AFTER_REQUEST`). Live notifications use HTTP REST polling (`4` seconds) rather than persistent WebSockets.
- **Scope Isolation Rule:** Unauthorized resource lookups (`tasks`, `projects`, `blockers`, `voice-notes`) return `404 Not Found` rather than `403` to prevent cross-scope ID enumeration.

---

## 2. Tech Stack

| Layer | Technology / Library | Version / Details |
|---|---|---|
| **Frontend Framework** | React + React DOM | `^19.0.0` |
| **Language & Build** | TypeScript + Vite | TypeScript `~5.6.3`, Vite `^6.0.0` (Node `20+`) |
| **Styling** | Tailwind CSS v4 + `@tailwindcss/vite` | `^4.0.0` (`clsx`, `tailwind-merge`, `class-variance-authority`, `lucide-react`) |
| **State & Routing** | TanStack React Query + React Router DOM | `@tanstack/react-query ^5.62.0`, `react-router-dom ^7.1.0` |
| **Browser Speech** | `react-speech-recognition` + MediaRecorder API | `^4.0.1` (Web Speech live mode + WebM/OGG/MP4 recording fallback) |
| **Backend Language** | Python | `3.12.16` (supports `>=3.12, <3.14`) |
| **Web Framework & Validation** | FastAPI + Pydantic v2 + `pydantic-settings` | `fastapi==0.163.1`, `pydantic==2.14.3`, `pydantic-settings==2.16.3`, `email-validator==2.4.0` |
| **ASGI / WSGI Runtime** | `a2wsgi` (cPanel Passenger) / Uvicorn (local dev) | `a2wsgi==1.10.10`, `uvicorn[standard]==0.54.0`, `python-multipart==0.0.34` |
| **Database, ORM & Migrations** | MySQL 8+ / MariaDB + SQLAlchemy + PyMySQL + Alembic | `sqlalchemy==2.1.9`, `pymysql==1.2.4`, `cryptography==50.0.2`, `alembic==1.20.1` |
| **Authentication & Security** | Argon2 (`argon2-cffi`) + JWT (`pyjwt`) | `argon2-cffi==25.1.0`, `pyjwt==2.15.1`, `python-dotenv==1.2.4` |
| **Calendar & Timezones** | `tzdata` + `zoneinfo` | `tzdata==2026.6` (Default: `Asia/Kolkata`, naive-UTC DB storage) |
| **Exports & Outbound HTTP** | `openpyxl` + `httpx` | `openpyxl==3.1.5`, `httpx==0.28.1` |
| **AI & Local Speech-to-Text** | Google Gemini API, OpenRouter Free Pool, `faster-whisper`, PyAV, NumPy | `faster-whisper==1.2.1`, `av==19.0.2`, `numpy==2.5.5` (optional on cPanel; lazy-imported inside audio decoder) |
| **Deployment Topology** | cPanel Subdomains (Apache SPA + Passenger Python App) | Frontend: `https://aitms.seawindsolution.com`, API: `https://api.aitms.seawindsolution.com` |

---

## 3. Whole System Flow Diagram

```mermaid
flowchart TD
    %% Entry & Organization Setup
    Start(["User Visits System"]) --> Entry{"Account Entry"}
    Entry -->|"/founder-signup"| FSignup["Founder Self-Registration (owner role, rank 120)"]
    Entry -->|"/signup (Invited Email)"| InvSignup["Invite-Matched Signup (auto company/dept/role)"]
    Entry -->|"/signup (Open)"| OpenSignup["Self-Signup -> Pending Approval or Onboarding"]
    Entry -->|"/login"| Login["Email + Password + 6-Digit Email OTP"]

    FSignup --> OTPVerify["6-Digit Email OTP (10 min expiry, 5 tries, 30s resend)"]
    InvSignup --> OTPVerify
    OpenSignup --> OTPVerify
    OTPVerify --> Dashboard["Role-Aware Dashboard & Sidebar Navigation"]
    Login --> Dashboard

    %% Org & Blueprint Setup
    Dashboard --> OrgSetup["Organization Setup"]
    OrgSetup --> CoSetup["Companies & MySQL Logos (/companies)"]
    OrgSetup --> DeptSetup["Shared Departments + Head / SubHead / QA (/departments)"]
    OrgSetup --> PosSetup["Pre-Invite Org Blueprint & Reporting Tree (/hierarchy)"]

    %% Task & Project Creation
    Dashboard --> WorkCreate{"Leadership Creates Work"}
    WorkCreate -->|"Single or Multi-Assignee"| TaskNew["Create Task (/tasks/new)<br/>Voice Notes · STT Dictation · AI Assist"]
    WorkCreate -->|"Structured Work"| ProjNew["Create Project (/projects)<br/>Team Members · Head · QA · Points"]

    TaskNew --> DLCheck1{"Founder/CEO/COO omitted deadline & Head in chain?"}
    DLCheck1 -->|"Yes"| TaskHeld["deadline_pending = true<br/>Held until Head sets deadline"]
    DLCheck1 -->|"No (Deadline Set)"| TaskAssigned["Status: assigned -> Notifies Assignee & Loop"]
    TaskHeld -->|"Head: /set-deadline"| TaskAssigned

    ProjNew --> DLCheck2{"Founder/CEO/COO omitted ends_on & Head assigned?"}
    DLCheck2 -->|"Yes"| ProjHeld["Project deadline_pending = true"]
    DLCheck2 -->|"No"| ProjActive["Active Project -> Assign Points to Team"]
    ProjHeld -->|"Head: /set-deadline"| ProjActive
    ProjActive -->|"Assign Point"| TaskAssigned

    %% Task Execution & Time / Blockers
    TaskAssigned --> Ack["Employee Acknowledges (acknowledged)"]
    Ack --> InProg["Starts Work (in_progress) + Server Timer Starts"]
    InProg --> ExecOps{"During Execution"}
    ExecOps -->|"Pause / Switch Task / Project Timer"| TimerBar["Header Live Timer Bar + 4h/8h/19:00 Check-ins<br/>Auto-cap at 10h or 22:00 (Provisional)"]
    ExecOps -->|"Forgot Timer"| ManualTime["Manual Daily Hours Entry (/time)"]
    ExecOps -->|"blocks_work = true"| BlockerStop["Status: blocked · Timer Stops Automatically"]
    BlockerStop -->|"Last Blocking Issue Resolved/Closed"| InProg
    ExecOps -->|"On Hold"| OnHold["Status: on_hold · Timer Stops"]
    OnHold -->|"Unhold"| InProg
    ExecOps -->|"Needs More Time"| ExtReq["Extension Request (reason >= 10 chars)<br/>Manager Approves/Rejects (original_due_at kept)"]

    %% Overdue & Submission Gate
    InProg --> FinishCheck{"Past Deadline + 40 min Grace?"}
    FinishCheck -->|"Yes"| DelayGate["Submit Delay Explanation -> /delays Queue<br/>Held at Head/Manager until Approved/Escalated"]
    DelayGate -->|"Manager: revised_deadline_approved / accepted"| SubmitWork
    FinishCheck -->|"No"| SubmitWork["Submit Assurance (summary >= 5 chars + tested flag)"]

    %% Sequential Review Chain
    SubmitWork --> ReviewStart{"Has QA Assigned?"}
    ReviewStart -->|"Yes (QA != Assignee)"| StageQA["under_review (Stage: qa)"]
    StageQA -->|"QA Rejects (Bugs Found)"| Reopened["Status: reopened -> Returns to Assignee"]
    Reopened --> InProg
    StageQA -->|"QA Approves"| StageHead
    ReviewStart -->|"No QA"| StageHead{"Has Head Assigned?"}
    StageHead -->|"Yes (Head != Assignee)"| HeadStep["under_review (Stage: head)"]
    HeadStep -->|"Head Rejects"| Reopened
    HeadStep -->|"Head Approves"| StageLead
    StageHead -->|"No Head"| StageLead["under_review (Stage: leadership)"]
    StageLead -->|"CEO / Owner Verifies"| Completed["Status: completed"]
    Completed -->|"Owner/Head Revert"| Reopened

    %% Side Subsystems
    Completed --> ProjGate{"All Project Points & Tasks Completed?"}
    ProjGate -->|"Yes"| ProjDone["Head Review -> Founder/CEO Marks Project Completed"]
    Dashboard --> SubSys["Continuous Background & Support Systems"]
    SubSys --> Bell["Notification Bell (4s REST Poll) + Sound Chime"]
    SubSys --> Cron["Cron (run_once): Task/Project Reminders & Email Retries"]
    SubSys --> DeptRem["Dept Reminders: Accounts, HR, Sales, Digital Marketing"]
    SubSys --> Reports["8 Reports (CSV/XLSX), Workload, Calendar & Audit Log"]
```

---

## 4. Detailed Feature Breakdown & Minor System Specifications

### 4.1 Authentication, Security & Sessions
- **Password Policy (`validate_password_policy`):** Minimum **`10` characters**, maximum `200`, at least **1 lowercase letter**, **1 uppercase letter**, and **1 digit** (`422 WEAK_PASSWORD`). Hashed using **Argon2** (`argon2-cffi`).
- **Tokens & Storage:**
  - **Access Token:** Short-lived **HS256 JWT** (`15` minutes default, `TMS_ACCESS_TOKEN_MINUTES`), stored in browser memory only (never `localStorage`). Carries `user_id`, `token_version`, `jti`, `iat`, `exp`.
  - **Refresh Token:** `14`-day opaque DB-backed token (`RefreshToken`, stored as SHA-256 hash) tracked by `family_id` (rotation on refresh). Sent as an `HttpOnly`, `SameSite=Strict` cookie (`tms_refresh` at path `/api/v1/auth`, `Secure=true` when `TMS_COOKIE_SECURE=true`), with `TMS_DEV_MULTI_SESSION` strictly disabled outside `TMS_ENV=dev`.
  - **Session Revocation triggers:** Email change (`PATCH /auth/me/email`), password reset, forced logout-all (`POST /auth/logout-all`), and user deactivation bump `token_version` / revoke active refresh families.
- **Brute-Force & Lockout Rules:**
  - Distinct login error codes: `USER_NOT_FOUND` (email absent), `ACCOUNT_INACTIVE`, `ACCOUNT_LOCKED`, and `INCORRECT_PASSWORD` (shows remaining attempts).
  - **`5` consecutive failed logins** lock the account for **`15` minutes** (`AUTH_LOCKOUT` audit event).
  - Rate limits: **`10` login attempts/min** per IP; **`5` signup / `founder-signup` attempts** per window per IP.
- **6-Digit Email OTP (`TMS_OTP_ENABLED=true` default):**
  - Triggered on login, employee `/signup`, and `/founder-signup`.
  - Code lifetime: **`10` minutes** (`otp_minutes = 10`).
  - Maximum wrong OTP guesses: **`5` attempts** (`otp_max_attempts = 5`).
  - Resend cooldown: **`30` seconds**; max resends per challenge: **`5`**.
- **Public Entry Flows:**
  - **Founder Self-Registration (`/founder-signup` → `POST /api/v1/auth/founder-signup`):** Creates active `User` + `Employee` assigned `owner` role (`rank 120`) in system department `UNASSIGNED`.
  - **Employee Sign-Up (`/signup`):** Calls `GET /api/v1/auth/invite-info?email=...` to pre-fill invited company/department/role. Uninvited sign-ups land in `pending_setup` (must finish `/onboarding`: department + designation) or `pending_approval` (leadership approves/rejects via `/employees/pending-approvals`).
  - **Forgot / Reset Password (`/forgot-password`):** `30`-minute opaque reset token (`reset_token_minutes = 30`).
  - **Forced Password Change:** Users flagged `must_change_password = true` are locked to the `ChangePassword` screen until updated.
  - **Founder Account Settings (`/account-settings`):** Restricted to `rank >= 120`. Includes **Change Email** (`PATCH /api/v1/auth/me/email`, signs user out after session revocation) and **Change Password** (`POST /api/v1/auth/change-password`).

---

### 4.2 Role-Based Access Control (RBAC) & Visibility Rules
Defined in `backend/app/modules/rbac/seed.py` (`SEED_VERSION = 15`, `29` permissions across `7` system roles):

| Role Code | Rank | Dashboard Label | Default Permission Scope Summary |
|---|---:|---|---|
| `owner` | `120` | `Founder` | All `29` permissions with `organization` scope (`role.manage`, `settings.manage`, `notification.rules.manage`, `audit.view`, work & org management). |
| `admin` | `110` | `Dashboard` | Org/admin setup (`employee.*`, `department.manage`, `hierarchy.manage`, `role.manage`, `settings.manage`, `notification.rules.manage`, `audit.view`, `dashboard.view = self`). No task/project work permissions. |
| `ceo` | `90` | `CEO Panel` | `organization` scope for all work permissions (`task.*`, `project.manage`, `time.*`, `delay.*`, `blocker.*`, `report.*`, `employee.*`, `department.manage`, `hierarchy.manage`), **excluding** `role.manage`, `settings.manage`, `notification.rules.manage`, and `audit.view`. Isolated to assigned companies when configured in `company_ceos`. |
| `manager` | `70` | `COO Panel` (if job title contains `COO`) or `Manager Panel` | `organization` view scope (`task.view`, `time.view`, `delay.view`, `blocker.view`, `report.view`, `report.export`, `dashboard.view`), `organization` `employee.manage`/`department.manage`, and `team` scope for task actions, verification, and hierarchy. |
| `department_head` | `50` | `Dashboard` | `department` scope across work, delays, blockers, time approvals, projects, and reports. |
| `sub_head` | `40` | `Dashboard` | `department` scope matching Head work/review duties; permitted to assign peer leaders (`PEER_LEADER_ROLES`). |
| `employee` | `10` | `Dashboard` | `self` scope (`task.view`, `time.view`, `delay.view`, `blocker.view`, `blocker.raise`, `comment.create`, `report.view`, `report.export`, `dashboard.view`, `employee.view`). |

- **Upward Assignment Block:** Users cannot assign tasks to anyone whose rank is higher than their own.
- **Self-Review Prohibition:** Assignees never verify or review their own submitted task stage.

---

### 4.3 Multi-Company, Logos, Departments, Employees & Org Blueprint
- **Companies (`/companies`):**
  - Auto-generates normalized lowercase company `code` from name if omitted.
  - Supports assigning one or more CEOs per company (`company_ceos`); company CEOs and task/project notifications for `owner`/`ceo` are scoped cleanly by company.
  - **Company Logos:** Uploaded via `POST /api/v1/companies/upload-logo` and persisted as binary data (`LONGBLOB`) inside MySQL table `company_logos` so logos never break on stateless or ephemeral filesystems; served via `/api/v1/companies/logos/{filename}`.
  - Safe deletion cleans company mappings without FK failures.
- **Departments (`/departments`):**
  - System holding departments: `MGMT` and `UNASSIGNED` (`is_system = true`, cannot be deleted).
  - Multi-company sharing via `department_companies` (`PUT /departments/{id}/companies`).
  - Supports multi-Head (`department_heads`), SubHead (`department_subheads`), Leaders, and Department QA (`department_qa_members`).
  - **"Regroup members under head":** Updates reporting lines for non-inactive department members with `rank <= head.rank` (skipping cycles) and connects orphan heads up to default Manager.
  - Deleting a department requires 0 active employees in it and 0 child sub-departments; automatically cleans mapping tables and unlinks blueprint positions/invites.
- **Employee Codes (`codes.py`):**
  - Auto-generated format: `SW-` + shuffled 3 letters (`ABCDEFGHJKLMNPQRSTUVWXYZ`) + 3 digits (`23456789`), omitting `I`, `O`, `0`, `1` to prevent visual ambiguity (e.g., `SW-7K2QX9`).
  - Admin-entered custom codes: `4`–`30` chars uppercase alphanumeric/dash (`^[A-Z0-9][A-Z0-9-]{2,28}[A-Z0-9]$`), must contain both letter and digit, rejects sequential patterns (`EMP-001`, `ID12`, etc.).
- **Protected Accounts:** `owner` and `admin` employee profiles cannot be edited/deactivated from standard employee management by lower-ranked users.
- **Pre-Invite Hierarchy Blueprint (`/hierarchy`):**
  - `org_positions` table allows designing named seats, parent reporting positions, department/company links, and target roles before hiring.
  - Role invites (`role_invites`) link to `position_id` / `reports_to_employee_id` so employees automatically snap into the designed org chart on signup.
  - Reporting lines (`ReportingRelationship`) enforce cycle prevention.

---

### 4.4 Tasks, Multi-Assignee, Optional Deadlines & Review Pipeline
- **Task Schema Limits:**
  - `title`: `3`–`200` chars.
  - `description`, `instructions`, `special_note`: up to `20,000` chars each (text `description` may be omitted if a `description` voice note is attached).
  - `priority`: `critical` | `high` | `medium` | `low`.
  - `estimated_hours`: optional `> 0` and `<= 1000`.
  - `assignee_ids` (Multi-Assignee): Up to `50` assignees in one submission; creates an individual tracked task per assignee and clones instructions/special notes/voice notes cleanly.
- **Optional Deadlines (`deadline_pending`):**
  - Available exclusively to **Founder (`owner`), `ceo`, and COO (`manager`)** when an intermediate Department Head sits in the loop (`mediator_ids_between` / `deadline_head_ids_for_task`).
  - Task stays held in `deadline_pending = true` (`due_at = null`, `original_due_at = null`) while notifying the responsible Head (`TASK_DEADLINE_NEEDED`).
  - Head sets initial deadline and releases the task via `POST /tasks/{id}/set-deadline` (`TASK_DEADLINE_SET`).
- **Task Status Machine (`state_machine.py`):**
  - States: `assigned`, `acknowledged`, `in_progress`, `on_hold`, `blocked`, `under_review`, `completed`, `reopened`, `cancelled`.
  - Progress updates require `progress_pct` (`0`–`100`) + `note` (`>= 3` chars).
  - On-hold & Cancel actions require `reason` (`>= 3` chars).
  - Completion assurance (`FinishIn`): `summary` (`5`–`5000` chars), `tested` boolean, optional `test_notes`, `evidence_url`, `no_time_reason` (required if 0 tracked minutes), and `late_reason` (if overdue past grace with no approved delay reason).
  - Revert (`RevertIn`): Completed task can be reverted back to `reopened` with `reason_code` (`qa_defect` | `incomplete` | `requirement_change` | `other`), `reason` (`>= 5` chars), optional `found_by` & `bug_sheet_url`.
  - Restore & Hard Delete: Owner/CEO can restore `cancelled` tasks (`assigned`); **only Founder & CEO** can permanently `DELETE /tasks/{id}` (removes child history, voice notes, time logs, comments, blockers cleanly).
- **Sequential Review Loop (`qa` → `head` → `leadership`):**
  1. **`qa` stage:** Active if task, its project, or assignee's department has QA member(s) who are not the assignee. Reject moves task to `reopened` (bug report required); Approve advances to `head` (or `leadership`).
  2. **`head` stage:** Active if task, its project, or department has Head(s)/SubHead(s) who are not the assignee.
  3. **`leadership` stage:** CEO or Founder verifies (`POST /tasks/{id}/verify`) → `completed`. CEO can also submit completed executive tasks upward via `POST /tasks/{id}/submit-to-owner`.
  - Empty or self-conflicted stages skip automatically; Owner/CEO own tasks complete directly when appropriate.

---

### 4.5 Projects & Project Points
- **Project Fields:** `name` (`2`–`150`), optional `code` (`^[A-Za-z0-9_-]+$`, `2`–`30`), `description` / `special_note` / `expected_result` (up to `5000` chars), `priority`, `starts_on`, `ends_on`, `member_ids` (up to `500`), `points` (up to `200`), multi-Head, multi-QA, voice notes.
- **Deadlines & Releasing:** Mandatory `ends_on` for Head/SubHead; optional `ends_on` for Founder/CEO/COO if Head is assigned (held in `deadline_pending = true` until Head calls `POST /projects/{id}/set-deadline`). Past dates and `ends_on < starts_on` are rejected.
- **Team & Inheritance Guardrails:** Tasks linked to a project auto-inherit project Head/QA and can only be assigned to employees listed in `member_ids` (when a team list is configured).
- **Points & Completion Gate:** Each `ProjectPoint` (`title`, `details`, `expected_result`) can be created, edited, toggled, deleted, or converted into a live assigned task (`POST /projects/{id}/points/{point_id}/assign`). A project cannot be marked `completed` (`POST /projects/{id}/complete`) until **all points are assigned** and **all linked tasks reach `completed`**, moving through Head Review and Final Leadership Review (Founder/CEO). Adding tasks/points to a completed project reopens it; Founder/CEO can edit/delete any project while creators (COO/Head/SubHead) can edit their own.

---

### 4.6 Voice Notes, Smart Dictation (STT), AI Assist & Attachments
- **Voice Notes (`voice_notes.py`):**
  - Purposes: `description`, `special_note`, `general` (`voice brief`).
  - Accepted audio formats (strict magic-byte signature validation): `.webm`, `.ogg`, `.opus`, `.wav`, `.mp3`, `.m4a`, `.mp4`, `.3gp`, `.aac`, `.flac`.
  - Supports pre-save draft uploads linked via `voice_note_ids` (up to `20` per task/project) and cloned cleanly in multi-assignee creation.
  - Played via custom authenticated streamer (`GET /voice-notes/{id}/stream`) with `1x` / `1.5x` speed toggle and download.
- **Smart Voice Dictation (`SpeechToText.tsx` & `ai/stt.py`):**
  - **Primary (Chromium/Edge):** Live browser speech recognition (`react-speech-recognition`) captures transcript and parses structured task/project fields (`title`, `description`, `special_note`, `expected_result`, `priority`, `due_date`) via `POST /api/v1/ai/parse-transcript`.
  - **Fallback (Firefox / no Web Speech):** Records audio via `MediaRecorder` (`audio/webm;codecs=opus`, `audio/mp4`, `audio/ogg`) and transcribes via `POST /api/v1/ai/transcribe` (local `faster-whisper` using lazy-imported PyAV/NumPy, or Google Gemini multimodal if configured).
- **AI Task Assistant (`AiAssistModal.tsx` & `ai/router.py`):**
  - Dual cloud free engine (`TMS_GEMINI_API_KEY` / `TMS_OPENROUTER_API_KEY` pool + deterministic heuristic fallback) via `POST /api/v1/ai/recommend`.
  - Uses per-company `CompanyKnowledge` (`ai_entities`): returns `READY` suggestions or `NEEDS_CONTEXT` asking the user to define unknown product/domain terms via `POST /api/v1/ai/learn-entity` (`entity_name`, `entity_type`, `description`, `tech_stack`, `default_notes`).
- **Task File Attachments (`attachments.py`):**
  - Max file size: `25 MB` (`max_upload_mb = 25`).
  - Magic-byte verified types only: `.pdf`, `.png`, `.jpg`, `.jpeg`, `.gif`, `.zip`, `.docx`, `.xlsx`, `.pptx`, `.doc`, `.xls`, `.txt`, `.csv`. Stored with randomized names and served as downloads (`GET /attachments/{id}/download`) after visibility re-check.

---

### 4.7 Time Tracking & Daily Manual Hours
- **Server-Persisted Active Timer Bar:** Polls `/time/active` every `15` seconds, persists across navigation and page reloads, and supports single active timer per user (switching tasks/projects prompts `switch: true` and pauses the prior running `TimeLog`). Works for both tasks (`/tasks/{id}/start|pause|stop`) and projects (`/projects/{id}/start|pause|stop`).
- **Idle Guard & Hard Cap (`guard.py`):**
  - Browser tab closure does **not** kill active timers.
  - Check-in notifications (`TIMER_CHECKIN`): **`4` hours** (`after_4h`), **`8` hours** (`after_8h`), and **`19:00` company time** (`evening`).
  - Hard cap: **`10` hours** of continuous work or **`22:00` company time**, whichever comes first — auto-closes the log and flags it **`PROVISIONAL`** (`GET /time/unconfirmed`) until the employee confirms (`ended_at` may only be shortened, never lengthened) or submits a manager-approved time adjustment (`POST /time/logs/{id}/adjust`).
- **Manual Daily Hours (`/time` & `ManualTimeForm.tsx`):**
  - `POST /api/v1/time/manual-daily`: Accepts `task_id` or `project_id`, `hours` (`0`–`16`), `minutes` (`0`–`59`), `work_date`, `note` (`3`–`2000` chars).
  - `GET /api/v1/time/daily-summary`: Aggregates Today total, Average Hours/Day, Average Hours/Task, and per-employee Project/Task breakdown within RBAC scope.
- **Time Corrections:** Employees can file missing time (`POST /time/corrections`) or adjust auto-closed logs; managers approve/reject (`time.correct.approve`).

---

### 4.8 Deadlines, Working Calendar, Overdue Delays, Misses & Extensions
- **Deadline Precision & Grace:**
  - All task/project deadlines are **date-only** (`YYYY-MM-DD`, timestamps rejected), expiring at **`18:30` `Asia/Kolkata`** (`eod_time` setting).
  - Overdue grace period: **`40` minutes** (`overdue_grace_minutes = 40`). Tasks finished within `40` min after `18:30` require no delay reason; beyond `40` min, finishing is blocked until delay explanation or `late_reason` is supplied.
- **Working Calendar & Holidays (`workcal`):**
  - Default daily work windows: **`09:30–13:30`** and **`14:00–18:30`** (`8.5` hrs).
  - Default non-working days: **Every Sunday** and **2nd & 4th Saturdays**.
  - Admins/Owners can configure timezone/EOD (`PUT /admin/settings`) and custom holidays or working overrides (`is_working_override`) via `/holidays`. Setting a deadline on a non-working day returns a non-blocking warning.
- **Delay Explanations (`/delays` & `delays.py`):**
  - Submissions capture `reason`, `progress_pct`, `work_completed`, `remaining_work`, `expected_date`, and optional `attachment_id`.
  - Release gate: CEO/Owner do not count/act on unreviewed employee delays until approved or escalated by the Head/Manager.
  - Review decisions: `accepted`, `clarification_requested`, `rejected`, `escalated`, and **`revised_deadline_approved`** (updates deadline + notifies employee, loop, CEO, and Founder).
- **Deadline Miss Tracking:**
  - Migration `0023` tracks `was_overdue` on `task_deadline_history` and cumulative `missed_deadline_count` on `employees`.
  - Surfaces `Missed ×N` badges in UI + `DeadlineMissModal` (`GET /me/deadline-misses`, `/deadline-misses/summary`, `/employees/{id}/deadline-misses`).
- **Extension Requests:** Employee requests (`due_date`, `reason >= 10 chars`); authorized Manager/Head approves (can adjust date) or rejects. **`original_due_at` is permanently preserved** in `task_deadline_history`.

---

### 4.9 Collaboration: Comments & Blockers
- **Comments (`comments.py`):**
  - Types: `comment`, `question`, `clarification` (immutable deletion policy — no delete).
  - Author edit window: **`10` minutes** from creation (`EDIT_WINDOW = 10 min`), original text retained in audit logs.
  - Scoped `@mentions` (`GET /tasks/{id}/mentionable`): Restricted strictly to stakeholders in that task's loop/chain (`assignee`, `assigner`, `head`, `qa`, reporting line, `ceo`, `owner`). Sends full untruncated text via notification + email to the loop (excluding author).
- **Blockers (`blockers.py`):**
  - Blockable task statuses: `assigned`, `acknowledged`, `in_progress`, `on_hold`, `reopened`, `blocked`.
  - When `blocks_work = true`, raising a blocker saves `status_before_block`, switches the task to **`blocked`**, and **immediately stops any active task timer** so wait time is never billed as work time.
  - Lifecycle: `open` → `acknowledge` → `start` → `reply` → `resolve` → `close` (or `reopen` / `escalate`), with full event log (`TaskBlockerEvent`).
  - **Owner Cross-Scope Access:** Anyone assigned as `owner_user_id` via `POST /blockers/{id}/assign` can view and manage that blocker even outside their own department.
  - Resolving or closing the **last open `blocks_work = true` blocker** automatically restores the task back to `status_before_block`.

---

### 4.10 Notifications, Outbox Emails & Cron Scheduler
- **In-App Notification Bell (`NotificationBell.tsx`):**
  - Polls `GET /api/v1/notifications/unread-count` every **`4` seconds** (pauses in hidden background tabs, stops cleanly on `401`, backs off to `60s` on error), with optional notification sound chime (`notificationSound.ts`).
- **Notification & Reminder Rules Engine (`194` + `7` pre-seeded DB rules):**
  - De-duplicated per recipient per event (`OutboxEvent.dedupe_key`).
  - Default task reminder offsets: `24` hours before due, `2` hours before due, at due (`18:30`), then `+1`, `+3`, and `+7` **working days** overdue (escalating assignee → manager chain → CEO → Owner).
  - Default project reminder offsets: `-1` day, `0` day (due), and overdue.
  - Reminders automatically cancel/stop on completion, cancellation, or deadline change.
- **Email Outbox & Cron (`run_once.py`):**
  - Retry schedule on transient SMTP failure: **`1` min**, **`5` min**, **`30` min**, **`2` h**, **`12` h**.
  - Admin controls at `/admin/notifications`: inspect/toggle rules, inspect & retry email logs, inspect cron heartbeat/failures, trigger immediate pass (`POST /admin/jobs/run-now`) or timer guard (`POST /admin/jobs/timer-guard`).

---

### 4.11 Specialized Department Reminders (`/reminders`)
- **Strict Access Gate (`require_reminder_access`):** Unavailable to plain employees (`rank <= 10`) and non-eligible departments (e.g., Engineering/Development). Accessible to **Owner, CEO, Admin** (all 4 suites) and **Heads/SubHeads/Managers** belonging to or leading the corresponding department (`ACC`, `HR`, `SALES`, `DM` matched by dept code/name).
- **4 Supported Suites & Categories:**
  - **Accounts (`ACC`):** `insurance`, `tax_compliance`, `financial_audit`, `other` (supports monetary `amount` field).
  - **HR (`HR`):** `birthday`, `work_anniversary` + employee `date_of_birth` & `joined_on` management (`PUT /department-reminders/hr/employees/{id}`).
  - **Sales (`SALES`):** `client_contract_sla`, `lead_followup`, `quota_target`, `client_pitch`, `other`.
  - **Digital Marketing (`DM`):** `ad_budget_recharge`, `campaign_deadline`, `social_media_schedule`, `seo_audit`, `other`.
- **Recurrence & Advance Alerts:** Supports `none`, `daily`, `weekly`, `monthly`, `quarterly`, `yearly`, custom time (`target_time`, default `09:00`), custom `advance_notice_days` arrays (e.g., `[7, 2, 0]`), and active/paused toggle.

---

### 4.12 Dashboards, Reports, Exports & Audit Log
- **Dashboards & Activity Feed (`/`):**
  - Role-scoped overview (`GET /api/v1/dashboard`).
  - **Recent Leadership Activity (`GET /api/v1/reports/recent-activity`):** Exclusive to `owner`, `ceo`, and `manager` (COO); aggregates live tasks, transfers, blockers, and project milestones across scope.
- **8 Built-In Analytics Reports (`/reports` & `/reports/{name}/export`):**
  1. `completion` — Finished tasks, on-time vs late counts
  2. `on_time` — Delivery vs current and original deadlines
  3. `overdue` — Overdue tasks & delay explanation statuses
  4. `extensions` — Frequency and reasons for moved deadlines
  5. `time` — Active hours worked vs estimated hours & elapsed time (kept strictly separate)
  6. `rework` — Reverted & reopened task metrics
  7. `blockers` — Raised blockers & wait duration
  8. `workload` — Open task counts per person vs capacity
  - Supports filtering by `department_id`, `assignee_id`, `priority`, `date_from`, `date_to`, and streaming exports up to **`50,000` rows** in **UTF-8 CSV** and **XLSX** formats.
- **Audit Log (`/audit`):** Accessible solely to **`owner` and `admin`** (`audit.view`); records immutable security, auth, email change, organization, task, project, deletion, and export events with request ID, IP, user agent, before/after JSON snapshots.

---

### 4.13 API & UI Surface Summary
- **Backend REST API:** **`162` route paths** under `/api/v1/...`, plus `/healthz` (and `/` when deployed API-only without bundled static UI). Standard error envelope: `{"code", "message", "details", "request_id"}` with `X-Request-ID` header on every response.
- **Frontend SPA Routes:**
  - **Public:** `/login`, `/signup`, `/founder-signup`, `/forgot-password`
  - **Authenticated Gates:** Forced `ChangePassword`, `PendingApproval`, `Onboarding`
  - **Workspace:** `/`, `/tasks`, `/tasks/new`, `/tasks/:id`, `/projects`, `/projects/:id`, `/blockers`, `/delays`, `/workload`, `/time`, `/notifications`, `/reminders`, `/reports`
  - **Administration:** `/admin`, `/companies`, `/employees`, `/departments`, `/hierarchy`, `/role-emails`, `/invites`, `/roles`, `/admin/notifications`, `/audit`, `/account-settings`
