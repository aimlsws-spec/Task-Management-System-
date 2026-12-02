# SeaWind TMS — Version 1 Part 2 Technical Deployment & Architecture Reference

This document is the complete technical handbook for deploying **Version 1 Part 2** (`tms-v1-part2-only.zip`) onto **cPanel Shared Hosting** and understanding every backend, frontend, database, security, and operational change introduced after **Version 1 Part 1** (`tms-complete-source-and-db.zip`).

---

## 1. Server, Runtime & Subdomain Architecture

| Layer | Specification |
| :--- | :--- |
| **Hosting Model** | cPanel Shared Hosting (**Setup Python App** / Phusion Passenger WSGI — **no Docker** required) |
| **Python Runtime** | **Python 3.12.16** (`requires-python = ">=3.12,<3.14"` in `backend/pyproject.toml`) |
| **WSGI/ASGI Bridge** | `backend/passenger_wsgi.py` (`a2wsgi.ASGIMiddleware(app, wait_time=5.0)`, entry point `application`) |
| **Database Engine** | MySQL 8.0+ / MariaDB (`mysql+pymysql://...`, `InnoDB`, `utf8mb4` / `utf8mb4_unicode_ci`) |
| **Frontend Subdomain** | `https://aitms.seawindsolution.com` (static compiled React 19 + Vite bundle + `.htaccess` + `config.js`) |
| **Backend API Subdomain** | `https://api.aitms.seawindsolution.com` (FastAPI `/api/v1/*` + `/healthz` served by Passenger) |
| **Background Jobs** | cPanel Cron calling `run_once.py` every minute (API spawns no background threads or WebSockets) |
| **Dependency Manager** | cPanel Python Package Manager (`pip install -r requirements-cpanel.txt` with exact pinned versions) |

### Cross-Subdomain Networking, CORS & Cookies
- **Frontend (`frontend-dist/config.js`):**
  ```js
  window.__TMS_CONFIG__ = { apiBase: "https://api.aitms.seawindsolution.com" };
  ```
  Editable directly on cPanel without rebuilding the frontend bundle (`frontend-dist/.htaccess` marks `index.html` and `config.js` as `no-cache, no-store, must-revalidate` and rewrites SPA routes to `/index.html`).
- **Backend CORS (`backend/app/main.py`):**
  `CORSMiddleware` allows `TMS_CORS_ORIGINS` **plus** `allow_origin_regex=r"^https://([a-zA-Z0-9-]+\.)*(seawind\.co\.in|seawindsolution\.com)(:\d+)?$|^http://localhost(:\d+)?$"` with `allow_credentials=True`.
- **Refresh Cookie (`backend/app/modules/auth/router.py`):**
  `_set_cookie()` sets `httponly=True`, `secure=s.cookie_secure` (`true` on HTTPS), `samesite="strict"`, `path="/api/v1/auth"`. Because `aitms.seawindsolution.com` and `api.aitms.seawindsolution.com` share the same registrable domain (`seawindsolution.com`), `SameSite=Strict` works across both subdomains over HTTPS.
- **Asset URLs (`frontend/src/lib/api.ts`):**
  `resolveApiAssetUrl()` prefixes relative `/api/...` URLs (such as company logos `/api/v1/companies/logos/<filename>`) with `window.__TMS_CONFIG__.apiBase` so cross-subdomain assets resolve to `https://api.aitms.seawindsolution.com`.

---

## 2. Exact Pinned Python Dependencies (Python 3.12.16)

### cPanel Production Manifest (`backend/requirements-cpanel.txt`)
Install via **cPanel → Setup Python App → Python Package Manager** (`Run Pip Install` on `requirements-cpanel.txt`):
```text
a2wsgi==1.10.10
alembic==1.20.1
argon2-cffi==25.1.0
cryptography==50.0.2
email-validator==2.4.0
fastapi==0.163.1
httpx==0.28.1
openpyxl==3.1.5
pydantic==2.14.3
pydantic-settings==2.16.3
pyjwt==2.15.1
pymysql==1.2.4
python-dotenv==1.2.4
python-multipart==0.0.34
sqlalchemy==2.1.9
tzdata==2026.6
```
- **Why `httpx==0.28.1` is required:** `app/modules/ai/provider.py` and `app/modules/ai/stt.py` import `httpx` at startup for Gemini/OpenRouter API requests.
- **Why `faster-whisper` / `av` / `numpy` are NOT required on cPanel:** `app/modules/ai/stt.py` lazy-imports `av`, `numpy`, and `faster_whisper` inside `_decode_audio_to_pcm16k()` / `_get_whisper_model()`. On cPanel, browser Web Speech API (`react-speech-recognition`) + Gemini multimodal audio fallback (`TMS_GEMINI_API_KEY`) work without installing heavy C++/FFmpeg wheels.
- **Full / VPS Manifest (`backend/requirements.txt`):** Includes the exact same pinned versions plus `uvicorn[standard]==0.54.0`, `faster-whisper==1.2.1`, `av==19.0.2`, `numpy==2.5.5`.

---

## 3. Environment Configuration (`backend/.env`)

Ensure `backend/.env` on `api.aitms.seawindsolution.com` sets:

| Variable | Recommended Production Value | Purpose |
| :--- | :--- | :--- |
| `TMS_ENV` | `prod` | Disables dev multi-session tab tokens & dev console reset tokens |
| `TMS_DATABASE_URL` | `mysql+pymysql://<db_user>:<db_pass>@localhost:3306/<db_name>?charset=utf8mb4` | Required MySQL 8 connection string (`core/db.py` rejects non-`mysql+pymysql://` URLs) |
| `TMS_SECRET_KEY` | `<48+ random URL-safe chars>` | JWT access/refresh signing & OTP hashing (`python -c "import secrets; print(secrets.token_urlsafe(48))"`) |
| `TMS_APP_BASE_URL` | `https://aitms.seawindsolution.com` | Base URL used inside all notification/OTP/reset emails (no trailing slash) |
| `TMS_CORS_ORIGINS` | `https://aitms.seawindsolution.com,http://localhost:5173` | Allowed CORS origins |
| `TMS_COOKIE_SECURE` | `true` | Requires HTTPS for refresh cookie |
| `TMS_TIME_TRACKING` | `true` | Enables active Start/Pause/End timers, project timers, and manual daily hours |
| `TMS_OVERDUE_GRACE_MINUTES` | `40` | Minutes after deadline before task is marked overdue |
| `TMS_COMPANY_TIMEZONE` | `Asia/Kolkata` | Business calendar & EOD timezone |
| `TMS_EOD_TIME` | `18:30` | End-of-day cutoff for date-only deadlines & 3h reminders |
| `TMS_AUTO_MIGRATE` | `true` | Safely auto-applies additive Alembic migrations under a MySQL named lock on first request (`false` if migrating manually) |
| `TMS_MAIL_AFTER_REQUEST` | `true` | Processes outbox notifications/emails immediately after mutating HTTP requests |
| `TMS_OTP_ENABLED` | `true` (or `false` if SMTP not ready yet) | Requires 6-digit email OTP on sign-in / sign-up |
| `TMS_EMAIL_BACKEND` | `smtp` (`log` only for testing without SMTP) | Outbound email transport (`TMS_SMTP_HOST`, `TMS_SMTP_PORT`, `TMS_SMTP_SECURITY`, `TMS_SMTP_USER`, `TMS_SMTP_PASSWORD`, `TMS_EMAIL_FROM`) |
| `TMS_UPLOAD_DIR` | `uploads` | Relative to `backend/` (ensure writable by Passenger user for voice notes & attachments; `max_upload_mb=25`) |
| `TMS_AI_PROVIDER` | `auto` | `auto \| gemini \| openrouter \| heuristic` (`TMS_GEMINI_API_KEY`, `TMS_OPENROUTER_API_KEY`) |
| `TMS_STT_PROVIDER` | `auto` (or `gemini` on cPanel) | `auto \| faster_whisper \| gemini` |

---

## 4. Database Architecture, Clean Dump & Migrations (`0023` → `0032`)

### Database Design Highlights (`0031` & `0032`)
1. **No `PRIMARY KEY` and No `FOREIGN KEY` Constraints (`0031_drop_pk_and_fk_constraints.py`):**
   - All `66` MySQL tables have **0 `FOREIGN KEY` constraints** and **0 `PRIMARY KEY` constraints**.
   - Auto-increment `id` columns keep a standard secondary index (`ix_<table>_id`) so MySQL `InnoDB` `AUTO_INCREMENT` and SQLAlchemy ORM identity mapping (`db.get()`, `db.add()`, `db.flush()`) continue operating without error.
   - Parent delete endpoints (`delete_task`, `delete_project`, `delete_company`, `delete_department`, `delete_position`) explicitly clean up child records in Python.
2. **All Application Columns Nullable (`0032_make_columns_nullable.py`):**
   - All non-`AUTO_INCREMENT`, non-generated columns across all `65` application tables are `NULL` (preserving scalar defaults where defined, `DEFAULT NULL` otherwise, and `utf8mb4_unicode_ci`).
   - API request validation (`Pydantic` `Strict` models) enforces required fields at the application layer.
3. **UTF-8mb4 Standardization (`0024_ensure_utf8mb4.py` & `core/db.py`):**
   - Every table, text column, SQLAlchemy `CreateTable` compilation, and MySQL connection session (`SET NAMES utf8mb4 COLLATE utf8mb4_unicode_ci`) uses full 4-byte UTF-8 (supporting emojis, priority icons, and multilingual text).
4. **Deployer Data Deletion Assurance:**
   - Because there are zero `PRIMARY KEY`s, zero `FOREIGN KEY`s, and nullable columns, the deployer can freely run `DELETE FROM <table>`, `TRUNCATE TABLE <table>`, `DROP TABLE <table>`, or edit/clear columns to `NULL` in cPanel **phpMyAdmin** in any order without `#1451` or `#1701` constraint errors.

### Clean `tms_db_dump.sql` Contents (`alembic_version = 0032`)
- **Total tables:** `66` (`55` tables contain **`0` rows** — zero users, zero employees, zero companies, zero tasks, zero projects, zero logs, zero tokens).
- **Only the `11` essential system tables are populated (`404` configuration rows total):**
  1. `alembic_version` (`1` row): `0032`
  2. `roles` (`7` rows): `owner`, `admin`, `ceo`, `manager`, `department_head`, `sub_head`, `employee`
  3. `permissions` (`29` rows): RBAC permission catalog
  4. `role_permissions` (`138` rows): Default role-to-permission matrix (`SEED_VERSION = 15`)
  5. `departments` (`2` rows): System holding departments only — `MGMT` (`is_system=1`) and `UNASSIGNED` (`is_system=1`, required by `/auth/founder-signup` and `bootstrap-admin`)
  6. `notification_rules` (`194` rows): Default event-to-recipient rules (`RULES_VERSION = 9`)
  7. `reminder_rules` (`7` rows): Deadline reminder schedule rules
  8. `work_calendar_rules` (`9` rows): Business hours (`09:30–13:30`, `14:00–18:30`, Sundays + 2nd/4th Saturdays off)
  9. `system_settings` (`2` rows): `overdue_grace_minutes`, `escalation_delay_hours`
  10. `task_categories` (`10` rows): `Development`, `Bug fix`, `Design`, `Documentation`, `Marketing`, `HR`, `Sales`, `Support`, `Accounts`, `General`
  11. `task_types` (`5` rows): `Task`, `Feature`, `Bug`, `Research`, `Review` (`requires_review=1`)

> Note: Even these priority tables can be deleted/reset anytime; running `python -m app.cli seed-core` idempotently recreates missing core seed rows.

### Alembic Migrations Included in Part 2 (`0023` → `0032`)
| Rev | File | Technical Summary |
| :--- | :--- | :--- |
| `0023` | `0023_deadline_miss_tracking.py` | `task_deadline_history.was_overdue`, `delay_reason_id`; `employees.missed_deadline_count` |
| `0024` | `0024_ensure_utf8mb4.py` | Converts DB, tables, and columns to `utf8mb4_unicode_ci` |
| `0025` | `0025_voice_notes.py` | Creates `voice_notes` table (`task_id`, `project_id`, `purpose`, `stored_key`, `duration_seconds`, `sha256`) |
| `0026` | `0026_daily_project_time_logs.py` | `task_time_logs.task_id` nullable; adds `project_id`, `work_date`, indexes |
| `0027` | `0027_org_hierarchy_positions.py` | Creates `org_positions` blueprint table; adds `role_invites.position_id`, `reports_to_employee_id` |
| `0028` | `0028_optional_deadline_pending_head.py` | `tasks.original_due_at`, `tasks.due_at` nullable; adds `deadline_pending` on `tasks` and `projects` |
| `0029` | `0029_remove_product_owner.py` | Drops `customer_tenants` table; removes `product_owner` role, `platform.manage`/`customer.manage`/`finance.manage`, `productowner@tms.com` |
| `0030` | `0030_company_logos.py` | Creates `company_logos` table (`LONGBLOB`, no PK/FK) + backfills disk logos |
| `0031` | `0031_drop_pk_and_fk_constraints.py` | Drops all `FOREIGN KEY` and `PRIMARY KEY` constraints while keeping `AUTO_INCREMENT` indexes |
| `0032` | `0032_make_columns_nullable.py` | Converts all non-auto_increment, non-generated app columns to `NULL` |

---

## 5. Step-by-Step cPanel Deployment Procedures

### Scenario A: Fresh Database / Clean Install (Recommended)
1. **Create MySQL DB & Import Dump:**
   - Create MySQL DB (`utf8mb4_unicode_ci`) and user in cPanel **MySQL Databases** with `ALL PRIVILEGES`.
   - Import `tms_db_dump.sql` via phpMyAdmin or CLI:
     ```bash
     mysql -u <db_user> -p <db_name> < tms_db_dump.sql
     ```
2. **Backend Setup (`api.aitms.seawindsolution.com`):**
   - Upload `tms-complete-source-and-db.zip` (Part 1 base) if fresh, **overlay `backend/` from `tms-v1-part2-only.zip`**, and delete the 3 obsolete files listed in `PART1-FILES-TO-REMOVE.txt`.
   - Configure `backend/.env` with production DB URL, `TMS_SECRET_KEY`, SMTP settings, `TMS_APP_BASE_URL=https://aitms.seawindsolution.com`, `TMS_CORS_ORIGINS=https://aitms.seawindsolution.com,http://localhost:5173`.
   - In **cPanel → Setup Python App**:
     - Python version: **`3.12.16`**
     - Application root: path to `backend/`
     - Application URL: `api.aitms.seawindsolution.com`
     - Startup file: `passenger_wsgi.py`
     - Entry point: `application`
   - Install dependencies using **cPanel Python Package Manager** (`requirements-cpanel.txt`).
   - Ensure `backend/uploads/` and `backend/logs/` exist and are writable.
   - Restart the Python App.
3. **Frontend Setup (`aitms.seawindsolution.com`):**
   - Extract `frontend-dist/` contents from `tms-v1-part2-only.zip` into the document root of `aitms.seawindsolution.com` (make sure `.htaccess` is included — hidden dotfiles must be enabled in cPanel File Manager).
   - Verify `config.js` contains `window.__TMS_CONFIG__ = { apiBase: "https://api.aitms.seawindsolution.com" };`.
4. **Cron Job Setup (cPanel → Cron Jobs, every 1 minute `* * * * *`):**
   ```bash
   /home/USERNAME/virtualenv/BACKEND_APP/3.12/bin/python /home/USERNAME/BACKEND_APP/app/jobs/run_once.py >> /home/USERNAME/BACKEND_APP/logs/cron.log 2>&1
   ```
5. **First Account Bootstrap:**
   - Open `https://aitms.seawindsolution.com/founder-signup` to register the first **Founder** (`owner`), OR run `python -m app.cli bootstrap-admin --email admin@yourdomain.com` via SSH/cPanel terminal to create the **System Admin**.

### Scenario B: Upgrading Existing Version 1 Part 1 Deployment
1. Back up your Part 1 database and `backend/.env`.
2. Overlay `backend/` from `tms-v1-part2-only.zip` onto your existing Part 1 `backend/` folder.
3. Delete the 3 removed Part 1 files listed in `PART1-FILES-TO-REMOVE.txt`.
4. Install `requirements-cpanel.txt` via cPanel Python Package Manager (adds `httpx==0.28.1`).
5. Run `python -m alembic upgrade head` (applies `0023` → `0032` non-destructively while keeping existing Part 1 data).
6. Replace the frontend static files on `aitms.seawindsolution.com` with `frontend-dist/` from `tms-v1-part2-only.zip`.
7. Restart the cPanel Python App.

---

## 6. Technical Specification of All Version 1 Part 2 Features

### 6.1 Founder Self-Registration & Account Settings
- **Backend:**
  - `POST /api/v1/auth/founder-signup` (`backend/app/modules/auth/router.py`, `admin_service.founder_signup()`): Rate-limited (`5/min` per IP), validates password policy (`10+` chars, upper, lower, digit), creates `User` + `Employee` in `UNASSIGNED` department (`status="active"`, `company_id=None`), assigns `owner` role (`rank=120`), logs `FOUNDER_SIGNUP`, and starts email OTP if `TMS_OTP_ENABLED=true`.
  - `PATCH /api/v1/auth/me/email` (`auth/router.py`, `auth/service.update_email()`): Restricted to `p.rank >= 120` (Founder), checks email uniqueness (`409 EMAIL_EXISTS`), updates `user.email`, revokes all refresh tokens (`revoke_all_sessions`), and logs `AUTH_EMAIL_CHANGED`.
  - `POST /api/v1/auth/change-password`: Verifies current password, enforces new password differs and meets policy, revokes all refresh tokens, logs `AUTH_PASSWORD_CHANGED`.
- **Frontend:**
  - `/founder-signup` (`frontend/src/pages/FounderSignup.tsx`), linked from `Login.tsx` (`"Register as Founder →"`).
  - `/account-settings` (`frontend/src/pages/FounderSettings.tsx`), protected by `minRank={120}` in `App.tsx` and shown in `AppShell.tsx` sidebar.

### 6.2 Active Time Tracking, Project Timers & Daily Manual Hours
- **Config & Schema:** `TMS_TIME_TRACKING=true`; `task_time_logs` supports nullable `task_id`, `project_id`, and `work_date` (`0026`).
- **Endpoints (`timetracking/router.py`, `tasks/projects_router.py`):**
  - Task timers: `POST /tasks/{id}/start`, `/pause`, `/stop` (single active timer per employee; `switch: true` closes previous timer).
  - Project timers: `POST /projects/{id}/start`, `/pause`, `/stop`.
  - Daily & average summaries: `GET /time/daily-summary` (per-employee today, `days_worked`, `avg_daily_seconds`, `avg_per_task_seconds`, project/task breakdown).
  - Manual daily entry: `POST /time/manual-daily` (`hours <= 16`, `work_date` within backdate window, `note >= 3` chars), `DELETE /time/logs/{log_id}` (manual logs).
- **Frontend:** `TimeTracking.tsx` (`/time`), `ManualTimeForm.tsx`, live running timer bar in `AppShell.tsx`, timer controls in `TaskDetail.tsx` and `ProjectDetail.tsx`.

### 6.3 Voice Notes on Tasks & Projects
- **Schema & Storage (`0025`, `tasks/voice_notes.py`):** `voice_notes` metadata stored in MySQL; audio files stored in `TMS_UPLOAD_DIR` (`uploads/`) using `sha256` + magic-byte signature validation (`.webm`, `.ogg`, `.opus`, `.wav`, `.mp3`, `.m4a`, `.mp4`, `.3gp`, `.aac`, `.flac`, up to `max_upload_mb=25`).
- **Endpoints (`tasks/router.py`):**
  - `POST /voice-notes` (draft upload or direct attachment to task/project; `purpose`: `description | special_note | general`).
  - `GET /voice-notes/{voice_id}/stream` (visibility-checked audio stream).
  - `DELETE /voice-notes/{voice_id}`.
- **Frontend:** `VoiceNoteInput.tsx` + `VoiceNotePlayer` in `NewTask.tsx`, `Projects.tsx`, `TaskDetail.tsx`, `ProjectDetail.tsx`. Text description is optional when at least one voice note is attached.

### 6.4 Speech-to-Text Smart Dictation
- **Backend (`ai/stt.py`, `ai/router.py`):**
  - `POST /api/v1/ai/transcribe`: Accepts audio upload (`mode`: `raw | smart`, `target_type`: `task | project`); runs local `faster-whisper` (if installed) with Gemini multimodal fallback (`_transcribe_gemini`), then extracts structured form fields (`title`, `description`, `special_note`, `expected_result`, `priority`, `due_date`).
  - `POST /api/v1/ai/parse-transcript`: Extracts structured fields from live browser-transcribed text using Gemini/OpenRouter + deterministic heuristic fallback (`heuristic_extract_fields`).
- **Frontend (`SpeechToText.tsx`):** `SmartVoiceDictationBar` using `react-speech-recognition` (Web Speech API) with `MediaRecorder` upload fallback for browsers without Web Speech API.

### 6.5 Multi-Assignee Task Creation
- **Backend (`tasks/router.py`, `tasks/service.py`):** `TaskIn.assignee_ids` (`max_length=50`) + `create_tasks_for_assignees()` creates one independently tracked task per assignee and clones any draft voice notes safely per task.
- **Frontend (`NewTask.tsx`):** Collapsible searchable multi-person picker with workload load badges.

### 6.6 Optional Deadlines by Founder / CEO / COO (Head Sets Before Release)
- **Schema & Logic (`0028`, `tasks/loop.py`, `tasks/service.py`, `tasks/projects.py`):**
  - `owner`, `ceo`, and `manager` (COO) may omit `due_date` / `ends_on` when an intermediate Head sits between them and the assignee (`mediator_ids_between`, `deadline_head_ids_for_task`, `deadline_head_ids_for_project`).
  - Tasks/projects enter `deadline_pending=True`; assignees cannot view or start pending-deadline tasks until the Head sets the initial deadline via `POST /tasks/{id}/set-deadline` or `POST /projects/{id}/set-deadline`.
  - Triggers `TASK_DEADLINE_NEEDED`, `TASK_DEADLINE_SET`, `PROJECT_DEADLINE_NEEDED`, `PROJECT_DEADLINE_SET` notifications & emails.

### 6.7 Deadline Miss Tracking & Overdue Reassignment
- **Schema & Logic (`0023`, `tasks/deadlines.py`, `tasks/delays.py`):**
  - `sync_employee_miss_count()` tracks unique missed `(task_id, deadline_version)` pairs on `employees.missed_deadline_count` and `task_deadline_history.was_overdue` / `delay_reason_id`.
  - In-loop Heads/Sub-Heads/COO can review overdue explanations with `decision: "revised_deadline_approved"` + `due_date`, notifying assignee, loop, CEO, and Founder (`TASK_DEADLINE_CHANGED`, `DELAY_RELEASED`).
  - Endpoints (`tasks/accountability_router.py`): `GET /me/deadline-misses`, `GET /deadline-misses/summary`, `GET /employees/{emp_id}/deadline-misses`.
- **Frontend:** `DeadlineMissModal.tsx` wired into `Employees.tsx`, `DelayReviews.tsx`, `Dashboard.tsx`, and `TaskAccountability.tsx`.

### 6.8 Pre-Invite Organization Hierarchy Blueprint
- **Schema & Service (`0027`, `org/positions.py`, `org/invites.py`, `org/router.py`):**
  - `org_positions` table stores planned seats (`title`, `role_code`, `department_id`, `parent_position_id`, `reports_to_employee_id`, `assigned_employee_id`, `sort_order`).
  - Endpoints: `GET/POST /hierarchy/positions`, `PATCH/DELETE /hierarchy/positions/{position_id}`.
  - Invites (`POST /role-invites`) accept `position_id` / `reports_to_employee_id` and automatically bind the user's reporting line and role on signup.
- **Frontend:** `Hierarchy.tsx` blueprint editor + `RoleEmails.tsx` open-position selector.

### 6.9 Persistent MySQL Company Logos
- **Schema & Endpoints (`0030`, `org/companies_router.py`):**
  - Uploaded logos (`POST /api/v1/companies/upload-logo`) are persisted in MySQL `company_logos` (`LONGBLOB`) with local disk cache and served via `GET /api/v1/companies/logos/{filename}` (`Cache-Control: public, max-age=86400`, SVG `Content-Security-Policy: sandbox`).

### 6.10 Role, Permission, Visibility & UX Improvements
- **Product Owner Removed (`0029`):** Dropped `customer_tenants`, `product_owner` role, `platform.manage`/`customer.manage`/`finance.manage`, and `/product-owner/*` routes.
- **Task/Project Delete & Edit Boundaries:** `DELETE /tasks/{task_id}` (Founder & CEO only, full child cleanup); `PATCH /projects/{id}` allows project creators (`can_edit_project`) while `DELETE /projects/{id}` stays Founder/CEO only.
- **COO (`manager`) Org-Wide Visibility & Live Activity:** `rbac/seed.py` (`SEED_VERSION = 15`) grants `manager` `organization` view scope across tasks, time, delays, blockers, reports, and dashboard; `GET /reports/recent-activity` powers `RecentLeadershipActivity` on `Dashboard.tsx`.
- **Peer Leader Assignment & Company-Isolated Alerts:** `PEER_LEADER_ROLES` (`ceo`, `department_head`, `sub_head`) can assign peer leaders; `notifications/seed.py` (`RULES_VERSION = 9`) and `resolver.py` isolate `owner`/`ceo` notifications per company.
- **Blocker Owner Visibility:** Blocker `owner_user_id` can view/resolve assigned blockers across tasks (`collab/blockers.py`).
- **Notification Sound, Error UX & Live Healthcheck:** Web Audio chime (`notificationSound.ts`, `NotificationBell.tsx`, `Notifications.tsx`), explicit auth error codes (`USER_NOT_FOUND`, `INCORRECT_PASSWORD`, `ACCOUNT_LOCKED`, `OTP_EXPIRED`, etc.), `ErrorBoundary.tsx`, human-readable Pydantic/SQLAlchemy error formatting (`core/errors.py`), and uncached live `/healthz` (`dbguard.live_health()`).

---

## 7. Post-Deployment Verification Checklist

1. **Health Endpoint (`https://api.aitms.seawindsolution.com/healthz`):**
   - Expect HTTP `200` with `"status": "ok"`, `"database": "ok"`, `"db_connected": true`, `"schema": { "current_revision": "0032", "expected_revision": "0032", "up_to_date": true }`.
2. **Frontend Subdomain (`https://aitms.seawindsolution.com`):**
   - Open `/founder-signup` directly (verifies `.htaccess` SPA routing + `config.js` API base).
   - Register a Founder account, sign in, open `/account-settings`, and verify email/password update works.
3. **Email & Cron Verification:**
   ```bash
   python -m app.cli send-test-email --to your-email@domain.com
   python app/jobs/run_once.py --check
   ```
4. **Permissions Check:**
   - Verify `backend/uploads/` and `backend/logs/` are writable by the cPanel Passenger process.
