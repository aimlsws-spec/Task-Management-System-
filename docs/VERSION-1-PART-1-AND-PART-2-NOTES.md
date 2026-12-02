# TMS Release Notes — Version 1 Part 1 vs Version 1 Part 2

This document separates **Version 1 Part 1** (already shared with the deployer on `2026-12-01`) from **Version 1 Part 2** (all new features, tasks, schema changes, fixes, and removals added after Version 1 Part 1 that are pending delivery to the deployer).

> **Deployer Strategy:** Version 1 Part 2 is designed to layer cleanly onto the deployer's existing **Version 1 Part 1** deployment (additive Alembic migrations `0023`–`0030` + updated backend/frontend build) without breaking existing functionality.

---

## Quick Baseline Comparison

| Attribute | Version 1 Part 1 (Already Shared) | Version 1 Part 2 (Pending for Deployer) |
| :--- | :--- | :--- |
| **Reference Package** | `tms-complete-source-and-db.zip` (`2026-12-01 11:07`) | `tms-v1-part2-only.zip` (delta-only Part 2 overlay + `frontend-dist/` + `tms_db_dump.sql`) |
| **Alembic Schema Revision** | `0001` → **`0022`** | `0001` → **`0032`** (`10` new migrations: `0023`–`0032`) |
| **Hosting Target** | cPanel Setup Python App (Phusion Passenger, no Docker) | cPanel Setup Python App (Phusion Passenger, **Python 3.12.16**, subdomains `aitms.seawindsolution.com` / `api.aitms.seawindsolution.com`, no Docker) |
| **DB Dump Included** | `tms_db_dump.sql` (`216,927` bytes, `64` tables, rev `0022`) | Clean priority-data-only dump at rev **`0032`** (`66` tables, **no `PRIMARY KEY` / `FOREIGN KEY` constraints**, **all non-auto_increment/non-generated columns `NULLABLE`**, `0` users/employees) |

---

## Version 1 Part 1 — Baseline Already Sent to Deployer

Version 1 Part 1 covers everything up to Alembic revision **`0022_customer_tenants_and_founder_id`**:

1. **Core Platform & cPanel Setup**
   - FastAPI + SQLAlchemy 2.0 (sync) + MySQL 8 + Alembic (`0001`–`0022`).
   - React 19 + TypeScript + Vite + Tailwind CSS frontend.
   - cPanel Passenger (`backend/passenger_wsgi.py`) + cron worker (`python -m app.jobs.run_once`), no Redis/WebSockets, no Docker required in production.
2. **SaaS Multi-Tenant & Product Owner Layer (`0022`)**
   - `product_owner` role (rank `150`), `customer_tenants` table (`CustomerTenant`), `platform.manage` / `customer.manage` / `finance.manage` permissions, `ProductOwnerPanel.tsx` (`/product-owner/*`), `product_owner_router.py`, and `X-Inspect-Founder-Id` founder inspection mode.
3. **Authentication, Email OTP & Onboarding (`0009`, `0012`, `0019`, `0021`)**
   - Password login + 6-digit email OTP (`login_otps`), forgot/reset password, `RoleInvite` (`company_id`, `department_id`, `post_name`), self-signup approval gate (`PendingApproval.tsx`), and generic login failure messaging (`"Invalid email or password"`).
4. **Organization, Multi-Company & Hierarchy (`0001`, `0002`, `0008`, `0014`–`0017`)**
   - Multi-company (`Company` with `founder_id`, `CompanyCEO`, `EmployeeCompany`, `DepartmentCompany` shared departments across companies).
   - `Department` with multi-heads/sub-heads (`DepartmentHead`), `ReportingRelationship`, and live employee tree (`Hierarchy.tsx`).
   - Company logos saved to local disk (`uploads/logos/`).
5. **Tasks, Projects & Review Chain (`0003`, `0010`, `0011`, `0013`, `0016`)**
   - Single-assignee task creation (`assignee_id`) with mandatory `due_date` and mandatory text `description` (>= 3 chars).
   - Projects with `ProjectPoint` breakdown, multi-head (`TaskHead`, `ProjectHead`) and multi-QA (`TaskQAMember`, `ProjectQAMember`), sequential review chain (`qa` → `head` → `leadership`), reverts, completion assurances, task transfer (`reassign`), and CEO → Owner submission.
   - Deadlines-only mode (`time_tracking = False` in `backend/app/core/config.py`).
6. **Deadlines, Delays, Collaboration, AI & Reports (`0005`–`0007`, `0018`, `0020`)**
   - `TaskDeadlineHistory`, `ExtensionRequest`, `DelayReason`, `DelayReview` (`DelayReviews.tsx`).
   - Threaded comments with `@mentions`, `TaskBlocker` & `TaskBlockerEvent`, notification rules + outbox emailer, `DepartmentReminder` (`Reminders.tsx` for Account/HR/Sales/Digital Marketing), `CompanyKnowledge` + AI Task Assistant (`AiAssistModal.tsx`), work calendar/holidays/leaves, CSV/XLSX reports, and audit logs.

---

## Version 1 Part 2 — Pending Changes & Features to Send to Deployer

Everything below was added, upgraded, or removed **after** the Version 1 Part 1 zip (`tms-complete-source-and-db.zip`).

### A. Database Migrations Added (`0023` → `0032`)

| Migration | Description |
| :--- | :--- |
| `backend/alembic/versions/0023_deadline_miss_tracking.py` | Adds `was_overdue` and `delay_reason_id` to `task_deadline_history`, plus `missed_deadline_count` on `employees` (with backfill). |
| `backend/alembic/versions/0024_ensure_utf8mb4.py` | Converts database, existing tables, and text columns to `utf8mb4` / `utf8mb4_unicode_ci`. |
| `backend/alembic/versions/0025_voice_notes.py` | Creates `voice_notes` table for task and project audio notes. |
| `backend/alembic/versions/0026_daily_project_time_logs.py` | Makes `task_time_logs.task_id` nullable and adds `project_id` and `work_date` for project timers and daily manual hours. |
| `backend/alembic/versions/0027_org_hierarchy_positions.py` | Creates `org_positions` blueprint table and adds `position_id` and `reports_to_employee_id` to `role_invites`. |
| `backend/alembic/versions/0028_optional_deadline_pending_head.py` | Makes `tasks.original_due_at` and `tasks.due_at` nullable and adds `deadline_pending` on `tasks` and `projects`. |
| `backend/alembic/versions/0029_remove_product_owner.py` | Drops `customer_tenants` table and removes `product_owner` role, `platform.manage`/`customer.manage`/`finance.manage` permissions, and `productowner@tms.com`. |
| `backend/alembic/versions/0030_company_logos.py` | Creates `company_logos` table (`LONGBLOB`, no PK/FK) to persist uploaded logos in MySQL and backfills existing disk logos. |
| `backend/alembic/versions/0031_drop_pk_and_fk_constraints.py` | Drops all `FOREIGN KEY` and `PRIMARY KEY` constraints across all `66` tables (keeping secondary `INDEX`es on `AUTO_INCREMENT` `id` columns) so the deployer can freely delete/truncate/drop table data without constraint errors. |
| `backend/alembic/versions/0032_make_columns_nullable.py` | Converts all non-auto-increment, non-generated columns across all `65` application tables to `NULL` (nullable) so the deployer can freely clear or edit rows without `NOT NULL` errors. |

### B. Version 1 Part 2 Features & Changes

1. **Founder Self-Registration + Account Settings (Added `2026-12-02`)**
   - **Backend (`backend/app/modules/auth/router.py`, `backend/app/modules/auth/service.py`, `backend/app/modules/org/admin_service.py`):**
     - `POST /api/v1/auth/founder-signup`: Self-registration endpoint creating a new active `User` + `Employee` with the `owner` (Founder) role placed in `UNASSIGNED` holding department (rate-limited, triggers email OTP verification if OTP is enabled, logs `FOUNDER_SIGNUP`).
     - `PATCH /api/v1/auth/me/email`: Founder-only (`rank >= 120`) login email update (`update_email`), which revokes all active refresh sessions and logs `AUTH_EMAIL_CHANGED`.
   - **Frontend (`frontend/src/pages/FounderSignup.tsx`, `frontend/src/pages/FounderSettings.tsx`, `Login.tsx`, `App.tsx`, `AppShell.tsx`):**
     - `/founder-signup` public registration page + `"Register as Founder →"` link on `Login.tsx`.
     - `/account-settings` Founder Account Settings page (Change Email + Change Password) + `"Account Settings"` link in the sidebar for `rank >= 120`.
2. **Active Time Tracking, Project Timers & Daily Manual Hours (`0026`)**
   - Enabled `time_tracking: bool = True` in `backend/app/core/config.py`.
   - Added project-level timers (`POST /projects/{id}/start`, `/pause`, `/stop`), live active-timer bar in `AppShell.tsx`, manual daily entry (`POST /time/manual-daily`, `ManualTimeForm.tsx`), daily & average hours summary (`GET /time/daily-summary`), and dedicated `TimeTracking.tsx` (`/time`) page.
3. **Voice Notes for Tasks & Projects (`0025`)**
   - Added `backend/app/modules/tasks/voice_notes.py` and `frontend/src/components/VoiceNoteInput.tsx` (`description`, `special_note`, `general` audio notes).
   - Supports draft upload before task/project creation, authenticated streaming/deletion, optional text description when a voice note is attached, and safe cloning across multi-assignee tasks.
4. **Free Speech-to-Text Smart Dictation**
   - Added `backend/app/modules/ai/stt.py` (`faster-whisper` local CPU transcription + PyAV audio decoding + optional Gemini multimodal fallback), `POST /ai/transcribe` & `POST /ai/parse-transcript` in `backend/app/modules/ai/router.py`, and `SmartVoiceDictationBar` in `frontend/src/components/SpeechToText.tsx` (`react-speech-recognition` + MediaRecorder fallback) integrated into `NewTask.tsx` and `Projects.tsx`.
5. **Multi-Assignee Task Creation**
   - Added `assignee_ids` to `TaskIn` (`backend/app/modules/tasks/router.py`) and `create_tasks_for_assignees` (`backend/app/modules/tasks/service.py`) to create individual tracked tasks for multiple assignees at once, paired with a collapsible multi-person picker in `NewTask.tsx`.
6. **Optional Deadlines by Founder / CEO / COO (`0028`)**
   - Founder (`owner`), `ceo`, and COO (`manager`) can create tasks or projects without a deadline when an intermediate Head sits between them and the assignee (`mediator_ids_between` and `deadline_head_ids_for_*` in `backend/app/modules/tasks/loop.py`).
   - Tasks/projects remain in `deadline_pending` until the Head sets the initial deadline (`POST /tasks/{id}/set-deadline`, `POST /projects/{id}/set-deadline`), triggering `TASK_DEADLINE_NEEDED`, `TASK_DEADLINE_SET`, `PROJECT_DEADLINE_NEEDED`, and `PROJECT_DEADLINE_SET` alerts.
7. **Deadline Miss Tracking & Overdue Reassignment (`0023`)**
   - In-loop Heads, Sub-Heads, and COO can approve overdue delay explanations and assign a revised deadline (`revised_deadline_approved` in `backend/app/modules/tasks/delays.py`), notifying the employee, loop, CEO, and Founder (`TASK_DEADLINE_CHANGED` / `DELAY_RELEASED`).
   - Added `GET /me/deadline-misses`, `GET /deadline-misses/summary`, `GET /employees/{emp_id}/deadline-misses`, and `DeadlineMissModal.tsx` (`Missed ×N` badges in `Employees.tsx`, `DelayReviews.tsx`, `Dashboard.tsx`, `TaskAccountability.tsx`).
8. **Pre-Invite Organization Hierarchy Blueprint (`0027`)**
   - Added `backend/app/modules/org/positions.py` and `/hierarchy/positions` CRUD endpoints so Founder/CEO/COO can design hierarchy seats (`org_positions`) and reporting lines before sending invites, with auto-linking in `invites.py`, `Hierarchy.tsx`, and `RoleEmails.tsx`.
9. **Removal of Product Owner & SaaS Tenant Layer (`0029`)**
   - Removed the `product_owner` role, `CustomerTenant` model/table, `inspect_founder_id` inspection mode, and `/product-owner/*` UI routes.
   - Deleted Part 1 files: `backend/app/modules/org/product_owner_router.py`, `backend/tests/test_product_owner_saas.py`, `frontend/src/pages/ProductOwnerPanel.tsx`.
10. **Role, Permission, Visibility & Leadership Activity Upgrades**
    - **Task & Project Delete / Edit:** Added `DELETE /tasks/{task_id}` (Founder & CEO only, with full child FK cleanup); expanded project `PATCH` so creators (COO/Head/Sub-Head) can edit their own projects while Founder/CEO can edit/delete any.
    - **COO (`manager`) Org-Wide Visibility & Live Activity Feed:** `SEED_VERSION = 15` (`backend/app/modules/rbac/seed.py`) grants `manager` `organization` view scope across tasks, time, delays, blockers, reports, and dashboard; added `GET /reports/recent-activity` and `RecentLeadershipActivity` widget on `Dashboard.tsx`.
    - **Peer Leader Assignment & Company-Isolated Alerts:** Sub-Heads can assign peer Heads (`PEER_LEADER_ROLES`), `RULES_VERSION = 9` (`backend/app/modules/notifications/seed.py`) notifies CEO/COO/Founder on peer assignments and task transfers, and `resolver.py` isolates `owner`/`ceo` notifications to the task's company.
    - **Blocker Owner Visibility:** Blocker owners (`owner_user_id`) can view and manage blockers assigned to them even outside normal task scope (`backend/app/modules/collab/blockers.py`).
11. **Persistent Company Logos in MySQL (`0030`) & UTF-8mb4 Standardization (`0024`)**
    - Uploaded logos are persisted in MySQL `company_logos` with local disk cache, SVG `Content-Security-Policy: sandbox`, and `resolveApiAssetUrl` (`frontend/src/lib/api.ts`) for subdomain/cross-origin deployments.
    - All SQLAlchemy `CREATE TABLE` DDL and MySQL connections enforce `utf8mb4` / `utf8mb4_unicode_ci`.
12. **Notification Chime, Auth/Error Handling, Live `/healthz` & Mobile Polish**
    - Web Audio notification chime with mute toggle (`frontend/src/lib/notificationSound.ts`, `NotificationBell.tsx`, `Notifications.tsx`).
    - Specific auth codes (`USER_NOT_FOUND`, `INCORRECT_PASSWORD`, `ACCOUNT_LOCKED`, `OTP_EXPIRED`, etc.) with inline login CTAs (`Login.tsx`), human-readable validation/DB error messages (`backend/app/core/errors.py`, `ui.tsx`), and React `ErrorBoundary.tsx`.
    - Live uncached DB & Alembic revision check on `/healthz` (`live_health` in `backend/app/core/dbguard.py`).
    - Mobile layout improvements across tables, forms, pickers, and `vite.config.ts`.
    - Added 9 new Part 2 test suites in `backend/tests/`.

---

## cPanel Deployer Architecture & Package Requirements (Version 1 Part 2)

- **Hosting & Runtime:** cPanel **Setup Python App** (Phusion Passenger WSGI via `backend/passenger_wsgi.py`, **Python 3.12.16**, no Dockerfile needed).
- **Subdomain Support:**
  - Frontend subdomain (`https://aitms.seawindsolution.com`) serves `frontend/dist/` with `.htaccess` SPA fallback + `config.js` (`window.__TMS_CONFIG__ = { apiBase: "https://api.aitms.seawindsolution.com" }`) so subdomain URLs work without rebuilding.
  - Backend subdomain (`https://api.aitms.seawindsolution.com`) `.env` sets `TMS_CORS_ORIGINS` and `TMS_APP_BASE_URL` to `https://aitms.seawindsolution.com`.
- **Pinned Python Dependencies (`backend/requirements-cpanel.txt` & `backend/requirements.txt`):**
  - Core pinned runtime packages for cPanel (`requirements-cpanel.txt`): `a2wsgi==1.10.10`, `alembic==1.20.1`, `argon2-cffi==25.1.0`, `cryptography==50.0.2`, `email-validator==2.4.0`, `fastapi==0.163.1`, `httpx==0.28.1`, `openpyxl==3.1.5`, `pydantic==2.14.3`, `pydantic-settings==2.16.3`, `pyjwt==2.15.1`, `pymysql==1.2.4`, `python-dotenv==1.2.4`, `python-multipart==0.0.34`, `sqlalchemy==2.1.9`, `tzdata==2026.6`.
  - `backend/app/modules/ai/stt.py` lazy-imports optional local audio libraries (`av`, `numpy`, `faster-whisper`) only when local transcription is invoked, so cPanel Python 3.12.16 boots cleanly with `requirements-cpanel.txt` and uses browser Web Speech / Gemini STT.
- **Priority-Only Database Dump (`tms_db_dump.sql` at rev `0032`, 66 tables, 0 PKs, 0 FKs, Nullable):**
  - **Essential priority data only (must exist for the app to run):** `alembic_version` (`0032`), `roles` (7), `permissions` (29), `role_permissions` (138), `departments` (2 system rows only: `MGMT` & `UNASSIGNED`), `notification_rules` (194), `reminder_rules` (7), `work_calendar_rules` (9), `system_settings` (2), `task_categories` (10), `task_types` (5).
  - **Empty (0 rows) in clean dump:** All 55 transactional/runtime/user tables (`users`, `employees`, `user_roles`, `companies`, `tasks`, `projects`, `activity_logs`, `login_otps`, `refresh_tokens`, `email_logs`, `notifications`, `voice_notes`, `org_positions`, `company_logos`, etc.). Deployers start completely fresh via `/founder-signup` or `python -m app.cli bootstrap-admin`.
- **Deployer Deliverable Zip:**
  - `tms-v1-part2-only.zip` contains **only** the Part 2 backend & frontend source changes (no unchanged Part 1 files), plus `frontend-dist/` (built for `aitms.seawindsolution.com`), `tms_db_dump.sql` (`0032`), `PART1-FILES-TO-REMOVE.txt`, `PART2-DEPLOYER-GUIDE.md`, and `VERSION-1-PART-1-AND-PART-2-NOTES.md`.
