# SeaWind Task Management System (TMS) — Multi-Tenant SaaS Edition

A full-stack, **SQL-only (MySQL 8+)** commercial B2B SaaS **Task Management, Accountability & Organizational Operations Platform**. Built with **FastAPI + SQLAlchemy 2 + Alembic + MySQL 8** on the backend and **React 19 + TypeScript + Vite 6 + Tailwind CSS v4** on the frontend.

> **Database Architecture Rule:** **MySQL 8.0+ (pure relational SQL database) is the ONLY supported database engine.** No SQLite, Postgres, Redis, MongoDB, or external NoSQL/message-broker store is used anywhere (`make_engine()` in `backend/app/core/db.py` explicitly rejects any URL not starting with `mysql+pymysql://`).

---

## Table of Contents

1. [Architecture & SaaS Multi-Tenancy Overview](#1-architecture--saas-multi-tenancy-overview)
2. [Tech Stack](#2-tech-stack)
3. [Repository Structure](#3-repository-structure)
4. [Quick Start & Local Setup (Windows / Linux)](#4-quick-start--local-setup-windows--linux)
5. [Default Seeded Accounts & Security Rules](#5-default-seeded-accounts--security-rules)
6. [Environment Variables (`.env`) Reference](#6-environment-variables-env-reference)
7. [SQL Database Schema & Migrations (MySQL 8 Only)](#7-sql-database-schema--migrations-mysql-8-only)
8. [RBAC Roles, Rank Hierarchy & Permissions Matrix](#8-rbac-roles-rank-hierarchy--permissions-matrix)
9. [Complete REST API Reference (`/api/v1`)](#9-complete-rest-api-reference-apiv1)
10. [Frontend Architecture, Routes & Workspace Inspector Mode](#10-frontend-architecture-routes--workspace-inspector-mode)
11. [Background Jobs, Email Outbox & Cron](#11-background-jobs-email-outbox--cron)
12. [Testing, Linting & Production Build](#12-testing-linting--production-build)

---

## 1. Architecture & SaaS Multi-Tenancy Overview

SeaWind TMS supports a hierarchical multi-tenant enterprise model:

```
Product Owner (Rank 150 · Supreme SaaS Vendor)
  └── Customer Tenants (Founders · Rank 120, Role Code: `owner`)
        └── Companies (1..N independent enterprises per Founder)
              └── CEO / Executive Leadership (Rank 90)
                    └── Manager / COO (Rank 70)
                          └── Department Head (Rank 50) & SubHead (Rank 40)
                                └── Employees (Rank 10)
```

### Core SaaS Capabilities
- **Supreme Product Owner Panel (`/product-owner`):**
  - Manage all customer Founders (`CustomerTenant` provisioning, editing, suspension, deactivation).
  - Manage subscriptions & finance (tier: `trial` / `starter` / `professional` / `enterprise`, billing cycle: `monthly` / `yearly` / `lifetime`, billing status, fee amount, limits, renewal dates, finance notes).
  - **1-Click Workspace Inspector Mode:** Sets `po_inspect_founder` in `sessionStorage` and automatically sends `X-Inspect-Founder-Id` on every API request so the Product Owner can inspect and operate inside any Founder's workspace (`Founder` dashboard, companies, employees, hierarchy, tasks, projects, reports).
- **Strict Invisibility & Protection Guarantees:**
  - `product_owner` has **no `Employee` row**, is excluded from `/employees`, `/hierarchy/tree`, `/workload`, `/roles`, `/permissions`, `/role-invites`, and `/admin/audit-logs` for all tenant users.
  - `owner` (Founder) and `admin` accounts cannot be edited or deactivated from `/employees` (`403 Forbidden`); only the Product Owner manages Founder accounts from `/product-owner`.
- **Multi-Tenant Isolation:**
  - `Principal.company_ids()` scopes Founders with `CustomerTenant` records strictly to companies where `companies.founder_id == user.id` (and scopes Product Owner requests when `X-Inspect-Founder-Id` is active).
- **Accountability & Review Loop:**
  - Tasks support multi-head & multi-QA assignment, deadlines with `overdue_grace_minutes` (default `40`), mandatory delay explanations, deadline extension requests, blockers with escalation, project milestones (`ProjectPoint`), department recurring reminders (`account`, `hr`, `sales`, `digital_marketing`), audit logging, and transactional outbox email delivery.

---

## 2. Tech Stack

### Backend (`backend/`)
| Layer | Technology | Version / Notes |
|---|---|---|
| Language | Python | `>=3.12, <3.14` |
| Web Framework | FastAPI | `>=0.115` |
| ASGI / WSGI Servers | Uvicorn (local dev) / `a2wsgi` + `passenger_wsgi.py` (cPanel) | `uvicorn>=0.30`, `a2wsgi>=1.10` |
| ORM & Migrations | SQLAlchemy + Alembic | `sqlalchemy>=2.0.30`, `alembic>=1.13` |
| SQL Driver & Engine | PyMySQL + **MySQL 8.0+** | `pymysql>=1.1`, `cryptography>=42` (SQL only) |
| Validation & Config | Pydantic + `pydantic-settings` + `email-validator` | `pydantic>=2.7` |
| Auth & Crypto | Argon2 (`argon2-cffi`) + JWT (`PyJWT`) | HS256 access tokens (15m) + DB-backed refresh tokens (14d) + 6-digit email OTP |
| Reporting & Export | `openpyxl` + CSV streaming | Excel `.xlsx` and `.csv` exports |
| AI Assistant (Optional) | Gemini Free / OpenRouter / Heuristic fallback | Configured via `TMS_GEMINI_API_KEY`, `TMS_OPENROUTER_API_KEY` |
| Dev / Testing | `pytest`, `httpx`, `hypothesis`, `ruff`, `aiosmtpd` | Runs against dedicated `*_test` MySQL schema |

### Frontend (`frontend/`)
| Layer | Technology | Version / Notes |
|---|---|---|
| UI Library | React + React DOM | `^19.0.0` |
| Language | TypeScript | `~5.6.3` |
| Build Tool & Dev Server | Vite (`vite.config.ts`) | `^6.0.0` (Port `5173`, proxies `/api` to `http://localhost:8000`) |
| Styling | Tailwind CSS v4 (`@tailwindcss/vite`) | `^4.0.0` |
| Data Fetching & Cache | TanStack React Query | `^5.62.0` |
| Routing | React Router DOM | `^7.1.0` |
| Icons & Utilities | `lucide-react`, `clsx`, `tailwind-merge`, `class-variance-authority` | — |

---

## 3. Repository Structure

```text
c:\TMS\
├── README.md                        # Complete developer & deployment reference (this file)
├── tms_db_dump.sql                  # Fresh MySQL 8 schema + data dump (Alembic head 0022, RBAC v13)
├── SETUP.md                         # Windows quick setup notes
├── docker-compose.dev.yml           # Optional local MySQL container helper
├── docs/                            # BRD, SRS, Architecture, DB, API, UI/UX, ADRs, cPanel guides
│
├── backend/
│   ├── .env                         # Active environment variables (included in archive)
│   ├── .env.example                 # Safe template of all TMS_* variables
│   ├── alembic.ini                  # Alembic configuration
│   ├── alembic/versions/            # Sequential MySQL migrations (0001 -> 0022)
│   ├── passenger_wsgi.py            # cPanel Phusion Passenger WSGI entrypoint
│   ├── pyproject.toml               # Python package metadata, ruff, pytest config
│   ├── requirements.txt             # Full pip requirements
│   ├── requirements-cpanel.txt      # cPanel-compatible requirements
│   ├── scripts/mysql_setup.sql      # Reference MySQL database & user creation SQL
│   ├── uploads/logos/               # Uploaded company brand logos
│   ├── tests/                       # Pytest integration & unit suites (MySQL *_test DB)
│   └── app/
│       ├── main.py                  # FastAPI app factory, middleware, SPA static fallback, /healthz
│       ├── cli.py                   # CLI (`seed-core`, `bootstrap-admin`, `send-test-email`)
│       ├── seed.py                  # Core RBAC + Product Owner seeding + user creation helpers
│       ├── models_registry.py       # Central SQLAlchemy model import registry for Alembic/Base
│       ├── core/                    # config.py, db.py, deps.py, dbguard.py, security.py, errors.py, clock.py, ratelimit.py
│       ├── jobs/                    # run_once.py (cron entrypoint), scheduler.py, kick.py
│       └── modules/
│           ├── ai/                  # Task recommendation & company knowledge base memory
│           ├── audit/               # ActivityLog & SystemSetting
│           ├── auth/                # Login, OTP, JWT refresh, password reset, /me
│           ├── collab/              # Blockers, BlockerEvents, TaskComments, @mentions
│           ├── notifications/       # Transactional Outbox, NotificationRules, Mailer, Direct emails
│           ├── org/                 # Companies, CustomerTenants, ProductOwnerPanel APIs, Employees, Depts, Hierarchy, Invites
│           ├── rbac/                # Roles, Permissions, Policy (`Principal.company_ids`, scope), RBAC v13 seed
│           ├── reminders/           # Department Recurring Reminders (Account, HR, Sales, Digital Marketing)
│           ├── reports/             # Dashboard & 8 downloadable reports (CSV/XLSX)
│           ├── tasks/               # Tasks, Projects, ProjectPoints, Deadlines, Delays, Extensions, Verifications
│           ├── timetracking/        # Optional timer engine (disabled by default via TMS_TIME_TRACKING=false)
│           └── workcal/             # Working days, holidays, employee leaves, company settings
│
└── frontend/
    ├── .env.production              # Production API base URL (`VITE_API_BASE_URL`)
    ├── index.html                   # SPA root HTML
    ├── package.json                 # NPM scripts & dependencies
    ├── tsconfig.json                # TypeScript config
    ├── vite.config.ts               # Vite dev proxy (`/api` -> `http://localhost:8000`)
    ├── public/                      # Static assets (`seawind-logo.png`, `config.js`)
    └── src/
        ├── app/                     # App.tsx (routing & guards), AppShell.tsx (sidebar & PO Inspector banner)
        ├── components/              # UI primitives, OrgHierarchyTree, Overview, AdminDashboard, PendingApprovalsCard
        ├── lib/                     # api.ts (JWT refresh + X-Inspect-Founder-Id), auth.tsx (AuthProvider)
        └── pages/                   # 28 page components (Dashboard, ProductOwnerPanel, Tasks, Projects, Companies, etc.)
```

---

## 4. Quick Start & Local Setup (Windows / Linux)

### Prerequisites
- **MySQL Server 8.0+** running locally (port `3306`).
- **Python 3.12** (or 3.13).
- **Node.js 20+** and **npm**.

### Step 1: Create MySQL Databases & Import `tms_db_dump.sql`

```sql
CREATE DATABASE IF NOT EXISTS tms CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE IF NOT EXISTS tms_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'tms_user'@'localhost' IDENTIFIED BY '1KfmtzcPmZaJNiTbTDDan5Px';
GRANT ALL PRIVILEGES ON tms.* TO 'tms_user'@'localhost';
GRANT ALL PRIVILEGES ON tms_test.* TO 'tms_user'@'localhost';
FLUSH PRIVILEGES;
```

Import the included SQL dump into `tms`:

```powershell
# Windows PowerShell
& "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -u tms_user -p tms < tms_db_dump.sql
```

```bash
# Linux / macOS
mysql -u tms_user -p tms < tms_db_dump.sql
```

*(Alternatively, for a clean empty database without demo/existing rows, skip importing the dump and run `alembic upgrade head` followed by `python -m app.cli bootstrap-admin --email admin@example.com`.)*

### Step 2: Configure `.env`

`backend/.env` is already included in the archive. Review/adjust:
- `TMS_DATABASE_URL` and `TMS_TEST_DATABASE_URL` if your MySQL user/password/host differs.
- `TMS_EMAIL_BACKEND=log` for local testing without sending real SMTP emails (keep `smtp` for live delivery).
- `TMS_APP_BASE_URL=http://localhost:5173` for local invite/reset email links (update to your production domain before deploying).
- `TMS_CORS_ORIGINS=http://localhost:5173` (include production frontend origin in prod).

### Step 3: Install & Start Backend (`http://localhost:8000`)

```powershell
cd backend
python -m venv .venv

# Windows
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\uvicorn app.main:app --reload --port 8000
```

```bash
# Linux / macOS
source .venv/bin/activate
pip install --upgrade pip
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

- **Swagger UI:** `http://localhost:8000/docs`
- **Healthcheck:** `http://localhost:8000/healthz`

### Step 4: Install & Start Frontend (`http://localhost:5173`)

```bash
cd frontend
npm install
npm run dev
```

Open **`http://localhost:5173`** in your browser.

---

## 5. Default Seeded Accounts & Security Rules

When using the included `tms_db_dump.sql` (or running `seed_core`):

| Account Type | Email | Password | Panel / Notes |
|---|---|---|---|
| **Product Owner** (Rank 150) | `productowner@tms.com` | `ProductOwner@123` | Logs straight into `/product-owner` (**OTP skipped** automatically for `product_owner` / `productowner@tms.com`). Never shown in any tenant UI. |
| **Founder** (Rank 120) | `krishadave485@gmail.com` | *(existing hashed password in DB dump; can be reset via Product Owner Panel)* | Tenant Founder for `Seawind Solution Pvt. Ltd`. Displays as **Founder** only (`owner` role). |

> **Tip:** To reset a Founder's password or add new Founders/Customers with custom passwords, log in as `productowner@tms.com`, open **All Customers (Founders)**, and click **Edit Customer** or **Add New Founder (Customer)**.

### Password Policy (`backend/app/core/security.py`)
- Minimum **10 characters**, maximum **128 characters** (must include at least 1 uppercase, 1 lowercase, and 1 digit).

---

## 6. Environment Variables (`.env`) Reference

All backend settings use prefix `TMS_` in [`backend/app/core/config.py`](file:///c:/TMS/backend/app/core/config.py):

| Variable | Default / Current | Description |
|---|---|---|
| `TMS_ENV` | `dev` (dump `.env`: `prod`) | Runtime environment (`dev`, `prod`, `test`). |
| `TMS_DATABASE_URL` | *Required* (`mysql+pymysql://...`) | **MySQL 8 only.** Primary relational SQL database URL. |
| `TMS_TEST_DATABASE_URL` | `mysql+pymysql://.../tms_test?...` | MySQL test DB used by `pytest` (must end with `_test`; truncated between tests). |
| `TMS_SECRET_KEY` | Random >=32 chars | Signing key for JWT access tokens and verification tokens. |
| `TMS_ACCESS_TOKEN_MINUTES` | `15` | JWT access token expiry (minutes). |
| `TMS_REFRESH_TOKEN_DAYS` | `14` | Refresh token lifetime (days). |
| `TMS_COOKIE_SECURE` | `False` (`true` in prod `.env`) | Set `true` behind HTTPS; set `false` when testing cookies on plain `http://localhost`. |
| `TMS_DEV_MULTI_SESSION` | `False` | When `TMS_ENV=dev`, stores refresh token per browser tab in `sessionStorage`/`localStorage`. |
| `TMS_COMPANY_TIMEZONE` | `Asia/Kolkata` | Default business timezone (`TZ`). |
| `TMS_EOD_TIME` | `18:30` | End-of-day cutoff for deadline scheduling. |
| `TMS_CORS_ORIGINS` | `http://localhost:5173` | Comma-separated allowed browser origins. |
| `TMS_APP_BASE_URL` | `http://localhost:5173` | Base frontend URL embedded in invitation & notification emails. |
| `TMS_FRONTEND_DIR` | `""` | Path to built Vite `dist/` if served directly from FastAPI. |
| `TMS_EMAIL_BACKEND` | `log` (`smtp` in prod `.env`) | `log` prints emails to stdout/logs; `smtp` sends real emails. |
| `TMS_SMTP_HOST` / `PORT` / `SECURITY` / `USER` / `PASSWORD` | — | SMTP transport settings (`ssl` on 465 or `starttls` on 587). |
| `TMS_EMAIL_FROM` | `SeaWind Tasks <...>` | Sender email header. |
| `TMS_MAIL_AFTER_REQUEST` | `False` (`true` in `.env`) | Process notification outbox immediately after HTTP responses (`ADR 007`). |
| `TMS_OTP_ENABLED` | `True` | 6-digit email OTP verification on login/signup (automatically bypassed for `product_owner` / `productowner@tms.com`). |
| `TMS_OTP_MINUTES` / `MAX_ATTEMPTS` / `RESEND_SECONDS` / `MAX_SENDS` | `10` / `5` / `30` / `5` | OTP expiry and throttling limits. |
| `TMS_AUTO_MIGRATE` | `True` | Run `alembic upgrade head` automatically under a MySQL named lock at startup. |
| `TMS_TIME_TRACKING` | `False` | Enable live timer & check-in tracking endpoints. |
| `TMS_OVERDUE_GRACE_MINUTES` | `40` | Grace window past `due_at` before requiring a delay explanation. |
| `TMS_UPLOAD_DIR` / `MAX_UPLOAD_MB` | `uploads` / `25` | Storage folder (company logos, task attachments) and max file size. |
| `TMS_GEMINI_API_KEY` / `TMS_AI_GEMINI_MODEL` | — | Optional Google Gemini API key & model for task recommendation assistant. |
| `TMS_OPENROUTER_API_KEY` / `TMS_AI_OPENROUTER_MODELS` | — | Optional OpenRouter fallback models. |
| `TMS_AI_PROVIDER` | `auto` | `auto`, `gemini`, `openrouter`, or `heuristic`. |

**Frontend Environment:**
- `frontend/.env.production`: `VITE_API_BASE_URL` (e.g. `https://tksb.seawind.co.in`; empty on `npm run dev` so Vite proxies `/api` to `localhost:8000`).
- `frontend/public/config.js`: Optional post-build runtime override `window.__TMS_CONFIG__ = { apiBase: "..." }`.

---

## 7. SQL Database Schema & Migrations (MySQL 8 Only)

- **Primary Keys & Foreign Keys:** All entity IDs use `BIGINT` (`PK = BigInteger`) so FK constraints in MySQL 8 match strictly.
- **Timestamps:** Naive UTC `DATETIME(6)` (`UTCDateTime`).
- **Migrations (`backend/alembic/versions/`):** `0001_initial_schema` through `0022_customer_tenants_and_founder_id`.

### All 61 Relational SQL Tables (Grouped by Domain)
- **Auth & Sessions:** `users`, `refresh_tokens`, `login_otps`, `password_reset_tokens`
- **RBAC:** `roles`, `permissions`, `role_permissions`, `user_roles`
- **Multi-Tenant SaaS & Org:** `customer_tenants`, `companies`, `company_ceos`, `company_knowledge`, `departments`, `department_companies`, `department_heads`, `employees`, `employee_companies`, `manager_departments`, `reporting_relationships`, `role_invites`
- **Projects & Tasks:** `projects`, `project_heads`, `project_members`, `project_qa_members`, `project_points`, `tasks`, `task_types`, `task_categories`, `task_heads`, `task_qa_members`, `task_head_ownership`, `task_assignments`, `task_attachments`, `task_status_history`, `task_updates`, `task_completion_assurances`, `task_verifications`, `task_reverts`
- **Accountability & Collaboration:** `task_deadline_history`, `deadline_extension_requests`, `task_delay_reasons`, `task_delay_reviews`, `task_blockers`, `task_blocker_events`, `task_comments`, `comment_mentions`
- **Time & Calendar:** `task_time_logs`, `task_time_corrections`, `timer_checkins`, `work_calendar_rules`, `holidays`, `employee_leaves`
- **Reminders, Notifications & Audit:** `department_reminders`, `notifications`, `notification_rules`, `notification_preferences`, `reminder_rules`, `reminder_log`, `outbox_events`, `email_logs`, `job_failures`, `activity_logs`, `system_settings`

---

## 8. RBAC Roles, Rank Hierarchy & Permissions Matrix

Seeded via [`backend/app/modules/rbac/seed.py`](file:///c:/TMS/backend/app/modules/rbac/seed.py) (**`SEED_VERSION = 13`**):

| Role Code | Display Name | Rank | Access & Scope |
|---|---|---|---|
| `product_owner` | Product Owner | **150** | Supreme SaaS vendor. Holds all 32 permissions including `platform.manage`, `customer.manage`, `finance.manage`. Invisible to all tenant roles. |
| `owner` | Founder | **120** | Tenant enterprise owner. Holds all 29 tenant permissions (`organization` scope). Cannot see or touch `product_owner` or platform permissions. Cannot be deactivated/edited via `/employees`. |
| `admin` | Admin | **110** | Tenant system setup (`role.manage`, `settings.manage`, `notification.rules.manage`, `employee.*`, `department.manage`, `hierarchy.manage`, `audit.view`). No task assignment/review authority. |
| `ceo` | CEO | **90** | Company-wide work & leadership visibility strictly across companies granted in `company_ceos`. Sees all department reminders. |
| `manager` | Manager / COO | **70** | Team-scoped tasks/reviews + organization-scoped employee/dept invitations & hierarchy management below own rank. |
| `department_head` | Department Head | **50** | Department-scoped task & accountability access + department reminders strictly for their own department (Account/HR/Sales/DM only). |
| `sub_head` | Department SubHead | **40** | Assists Department Head (`department` scope). |
| `employee` | Employee | **10** | `self`-scoped task execution, blockers, comments, delay explanations, personal reports. No access to department reminders (`403`). |

### Permission Codes (32)
- **Tasks:** `task.view`, `task.create`, `task.assign`, `task.edit`, `task.reassign`, `task.priority.change`, `task.deadline.edit`, `task.verify`, `task.cancel`
- **Time:** `time.view`, `time.correct.approve`
- **Accountability & Collab:** `delay.view`, `delay.review`, `blocker.view`, `blocker.raise`, `blocker.manage`, `comment.create`
- **Projects & Reports:** `project.manage`, `report.view`, `report.export`, `dashboard.view`
- **Organization & Admin:** `employee.view`, `employee.manage`, `department.manage`, `hierarchy.manage`, `role.manage`, `settings.manage`, `audit.view`, `notification.rules.manage`
- **Platform Only (strictly `product_owner`):** `platform.manage`, `customer.manage`, `finance.manage`

---

## 9. Complete REST API Reference (`/api/v1`)

All protected endpoints expect `Authorization: Bearer <access_token>`. When inspecting a customer tenant as Product Owner, include header `X-Inspect-Founder-Id: <founder_user_id>`. Interactive OpenAPI docs are available at **`http://localhost:8000/docs`**.

### Health & Auth (`/api/v1/auth/*`)
| Method | Path | Description |
|---|---|---|
| `GET` | `/healthz` | Service & Alembic DB schema status |
| `POST` | `/api/v1/auth/login` | Step 1 password login (returns tokens directly if OTP off or `product_owner`, else `{otp_required, challenge}`) |
| `POST` | `/api/v1/auth/verify-otp` | Step 2 6-digit email OTP verification |
| `POST` | `/api/v1/auth/resend-otp` | Resend email OTP |
| `POST` | `/api/v1/auth/signup` | Invited executive/staff activation or self-signup request |
| `GET` | `/api/v1/auth/invite-info` | Resolve pending invitation metadata by email |
| `POST` | `/api/v1/auth/refresh` | Refresh access token via httpOnly cookie or `refresh_token` |
| `POST` | `/api/v1/auth/logout` | Revoke current refresh token |
| `POST` | `/api/v1/auth/logout-all` | Revoke all active user sessions |
| `POST` | `/api/v1/auth/forgot-password` | Request password reset email |
| `POST` | `/api/v1/auth/reset-password` | Complete password reset using token |
| `POST` | `/api/v1/auth/change-password` | Authenticated password change |
| `GET` | `/api/v1/auth/me` | Current user, employee profile, roles, rank, permissions, `reminder_types` |

### SaaS Product Owner Panel (`/api/v1/product-owner/*`, Rank 150 only)
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/product-owner/stats` | Total customers, active subscriptions, MRR, companies, users, tasks |
| `GET` | `/api/v1/product-owner/customers` | List all Founder tenants (`search`, `status`, `tier` filters) |
| `POST` | `/api/v1/product-owner/customers` | Provision a new Founder + `CustomerTenant` + optional initial company |
| `GET` | `/api/v1/product-owner/customers/{founder_id}` | Detailed Founder profile, companies, limits, subscription |
| `PUT` | `/api/v1/product-owner/customers/{founder_id}` | Update Founder info, limits, subscription, or reset password |
| `POST` | `/api/v1/product-owner/customers/{founder_id}/toggle-suspend` | Suspend or reactivate a Founder account |
| `DELETE` | `/api/v1/product-owner/customers/{founder_id}` | Soft-deactivate Founder and mark subscription `cancelled` |
| `GET` | `/api/v1/product-owner/finance` | Billing & subscription revenue summary + ledger |
| `PUT` | `/api/v1/product-owner/finance/{founder_id}` | Update billing status, fee, cycle, tier, renewal date, finance notes |
| `GET` | `/api/v1/product-owner/all-companies` | List all companies across every customer tenant |

### Companies & Executive Leadership (`/api/v1/companies/*`)
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/companies/public` | Public active companies & self-service departments for `/signup` |
| `GET` | `/api/v1/companies` | Tenant-scoped list of companies (supports `?founder_id=` for PO) |
| `POST` | `/api/v1/companies` | Create company + auto-generate code + optionally authorize/invite CEO |
| `POST` | `/api/v1/companies/upload-logo` | Upload company logo image (`png`, `jpg`, `webp`, `svg`, max 5 MB) |
| `GET` | `/api/v1/companies/logos/{filename}` | Serve uploaded logo asset |
| `GET` | `/api/v1/companies/{company_id}` | Get single company details |
| `PATCH` | `/api/v1/companies/{company_id}` | Update company name, code, logo, active status |
| `DELETE` | `/api/v1/companies/{company_id}` | Delete unused company |
| `GET` | `/api/v1/companies/{company_id}/ceos` | List authorized leaders + pending executive invites |
| `POST` | `/api/v1/companies/{company_id}/ceos` | Authorize existing user or send email invite for company CEO/leader |
| `DELETE` | `/api/v1/companies/{company_id}/ceos/{user_id}` | Revoke company leadership authorization |

### Organization, Employees, Departments, Hierarchy & Invites
| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/me/onboarding` | Complete onboarding for `pending_setup` employees |
| `GET` | `/api/v1/departments` | List departments visible to caller |
| `POST` | `/api/v1/departments` | Create department |
| `PATCH` | `/api/v1/departments/{dept_id}` | Update department name/status/self_service |
| `DELETE` | `/api/v1/departments/{dept_id}` | Delete department |
| `PUT` | `/api/v1/departments/{dept_id}/head` | Set primary department head (optional member regrouping) |
| `PUT` | `/api/v1/departments/{dept_id}/subhead` | Set primary department subhead |
| `PUT` | `/api/v1/departments/{dept_id}/leaders` | Set multiple department heads & subheads |
| `PUT` | `/api/v1/departments/{dept_id}/qa` | Set department default QA reviewer |
| `PUT` | `/api/v1/departments/{dept_id}/companies` | Share department across multiple companies |
| `GET` | `/api/v1/employees` | Scoped staff directory (always excludes `product_owner`) |
| `POST` | `/api/v1/employees` | Direct employee creation |
| `GET` | `/api/v1/employees/pending-approvals` | Pending self-signup requests awaiting CEO/Founder approval |
| `GET` | `/api/v1/employees/{emp_id}` | Employee profile detail |
| `PATCH` | `/api/v1/employees/{emp_id}` | Update employee (blocked for `owner`/`admin` unless Product Owner) |
| `PUT` | `/api/v1/employees/{emp_id}/companies` | Assign employee across multiple companies |
| `POST` | `/api/v1/employees/{emp_id}/approve` | Approve join request |
| `POST` | `/api/v1/employees/{emp_id}/reject` | Reject join request |
| `POST` | `/api/v1/employees/{emp_id}/deactivate` | Deactivate employee (blocked for `owner`/`admin` unless Product Owner) |
| `POST` | `/api/v1/employees/{emp_id}/reactivate` | Reactivate employee (blocked for `owner`/`admin` unless Product Owner) |
| `GET` | `/api/v1/role-invites` | List role email invitations |
| `POST` | `/api/v1/role-invites` | Send role invitation with email + company + department + designation |
| `POST` | `/api/v1/role-invites/{invite_id}/resend` | Resend role invitation email |
| `DELETE` | `/api/v1/role-invites/{invite_id}` | Revoke pending role invitation |
| `GET` | `/api/v1/hierarchy/tree` | Scoped reporting hierarchy tree (excludes `product_owner`) |
| `GET` | `/api/v1/hierarchy/relationships` | Reporting history for an employee |
| `POST` | `/api/v1/hierarchy/relationships` | Reassign reporting manager (enforces rank & cycle prevention) |

### Roles & Permissions (`/api/v1/roles`, `/api/v1/permissions`)
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/permissions` | List permissions (platform permissions hidden from sub-roles) |
| `GET` | `/api/v1/roles` | List roles (`product_owner` hidden from sub-roles) |
| `PUT` | `/api/v1/roles/{role_id}/permissions` | Update role permission scopes |
| `PUT` | `/api/v1/users/{user_id}/roles` | Update user's assigned roles |

### Tasks & Projects (`/api/v1/tasks/*`, `/api/v1/projects/*`)
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/task-meta` | Task types & categories |
| `GET` | `/api/v1/workload` | Eligible assignees & open workload metrics (excludes `admin`, `owner`, `product_owner`) |
| `GET` | `/api/v1/tasks` | Filtered/paginated task listing |
| `POST` | `/api/v1/tasks` | Create & assign a task |
| `GET` | `/api/v1/tasks/{task_id}` | Task detail + delay state + review actions |
| `PATCH` | `/api/v1/tasks/{task_id}` | Edit task metadata |
| `POST` | `/api/v1/tasks/{task_id}/acknowledge` | Assignee acknowledges task |
| `POST` | `/api/v1/tasks/{task_id}/start` / `pause` / `stop` | Work state & timer controls |
| `POST` | `/api/v1/tasks/{task_id}/progress` | Update progress percentage & note |
| `POST` | `/api/v1/tasks/{task_id}/hold` / `unhold` | Place task on hold or resume |
| `POST` | `/api/v1/tasks/{task_id}/submit-for-review` | Submit task into QA/Head review chain |
| `POST` | `/api/v1/tasks/{task_id}/review` | Approve or request rework |
| `POST` | `/api/v1/tasks/{task_id}/complete` | Complete task |
| `POST` | `/api/v1/tasks/{task_id}/verify` / `revert` | Leadership verification or revert |
| `POST` | `/api/v1/tasks/{task_id}/cancel` / `priority` / `reassign` | Cancel, reprioritize, or reassign |
| `POST` | `/api/v1/tasks/{task_id}/submit-to-owner` / `take-ownership` | Escalate task to Founder or take head ownership |
| `POST` | `/api/v1/tasks/{task_id}/attachments` | Upload task attachment |
| `GET` | `/api/v1/attachments/{att_id}/download` | Download task attachment |
| `GET` | `/api/v1/tasks/{task_id}/timeline` / `time` | Task status/audit timeline & logged time |
| `GET` / `POST` | `/api/v1/projects` | List or create projects |
| `GET` / `PATCH` / `DELETE` | `/api/v1/projects/{project_id}` | Project detail, edit, delete |
| `POST` | `/api/v1/projects/{project_id}/complete` | Founder/CEO project sign-off |
| `POST` / `PATCH` / `DELETE` | `/api/v1/projects/{project_id}/points...` | Manage, toggle, or assign project points (`ProjectPoint`) |

### Blockers, Comments, Deadlines, Delays & Extensions
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/blockers` | Scoped blocker queue |
| `GET` | `/api/v1/blockers/{blocker_id}` | Blocker detail |
| `POST` | `/api/v1/tasks/{task_id}/blockers` | Raise blocker on a task |
| `POST` | `/api/v1/blockers/{blocker_id}/{acknowledge,start,assign,resolve,reply,escalate,reopen,close}` | Full blocker lifecycle |
| `GET` / `POST` | `/api/v1/tasks/{task_id}/comments` | List/add task comments with `@mentions` |
| `PATCH` | `/api/v1/comments/{comment_id}` | Edit comment |
| `GET` | `/api/v1/tasks/{task_id}/mentionable` | Users mentionable in task comments |
| `POST` / `GET` | `/api/v1/tasks/{task_id}/deadline`, `deadline-history` | Change deadline & view history |
| `POST` / `GET` | `/api/v1/tasks/{task_id}/delay-reasons` | Submit/list delay explanations |
| `POST` | `/api/v1/delay-reasons/{reason_id}/review` | Review delay explanation |
| `GET` | `/api/v1/delays/queue` | Delay explanation review queue |
| `POST` | `/api/v1/tasks/{task_id}/extension-requests` | Request deadline extension |
| `GET` | `/api/v1/extension-requests` | Extension request queue |
| `POST` | `/api/v1/extension-requests/{request_id}/decision` | Approve or decline extension |
| `GET` | `/api/v1/stats/deadlines` | Deadline adherence metrics |

### Department Reminders, Time Tracking, Reports, AI, Calendar & Admin
| Method | Path | Description |
|---|---|---|
| `GET` / `POST` | `/api/v1/department-reminders` | List (dept/leadership scoped; `403` for employees & non-reminder depts) or create recurring reminder |
| `PATCH` / `DELETE` / `POST` | `/api/v1/department-reminders/{reminder_id}[/toggle]` | Update, delete, or pause/resume reminder |
| `GET` / `PUT` | `/api/v1/department-reminders/hr/employees[/{employee_id}]` | HR employee birthday & work anniversary milestone sync |
| `GET` | `/api/v1/dashboard` | Scoped executive/team/self KPI dashboard |
| `GET` | `/api/v1/reports`, `/reports/{name}`, `/reports/{name}/export` | 8 reports (`completion`, `on_time`, `overdue`, `extensions`, `time`, `rework`, `blockers`, `workload`) + CSV/XLSX export |
| `GET` / `POST` | `/api/v1/time/*` & `/api/v1/me/workload` | Active timer, heartbeat, check-in, logs, time correction approvals |
| `GET` / `POST` / `DELETE` | `/api/v1/holidays`, `/work-calendar`, `/admin/settings` | Holidays, working-day calendar, system settings |
| `POST` / `GET` / `DELETE` | `/api/v1/ai/{recommend,learn-entity,entities}` | AI task recommender & per-company entity knowledge |
| `GET` / `PUT` / `POST` | `/api/v1/notifications*`, `/me/notification-preferences` | In-app notifications & preferences |
| `GET` / `PATCH` / `POST` | `/api/v1/admin/{audit-logs,notification-rules,reminder-rules,email-logs,jobs/*}` | Audit logs, notification rules, mail retry, manual background job trigger |

---

## 10. Frontend Architecture, Routes & Workspace Inspector Mode

- **HTTP Client ([`frontend/src/lib/api.ts`](file:///c:/TMS/frontend/src/lib/api.ts)):**
  - Keeps the short-lived JWT `access_token` in memory and auto-refreshes via `POST /api/v1/auth/refresh` on `401`.
  - Reads `sessionStorage.getItem("po_inspect_founder")` and sends `X-Inspect-Founder-Id: <id>` on every API/upload/download call when the Product Owner is inspecting a Founder's workspace.
- **Primary Pages ([`frontend/src/app/App.tsx`](file:///c:/TMS/frontend/src/app/App.tsx)):**
  - `/login`, `/signup`, `/forgot-password`, `/onboarding`, `/pending-approval`, `/change-password`
  - `/product-owner`, `/product-owner/customers`, `/product-owner/finance`, `/product-owner/companies` (`platform.manage` — Product Owner only)
  - `/` (`Dashboard` — redirects `product_owner` to `/product-owner` unless Inspecting; renders Founder / CEO / COO / Employee dashboard)
  - `/tasks`, `/tasks/new`, `/tasks/:id`, `/projects`, `/projects/:id`, `/blockers`, `/delays`, `/workload`, `/reports`
  - `/notifications`, `/reminders` (`minRank={20}` + non-empty `reminder_types`)
  - `/admin`, `/companies`, `/employees`, `/hierarchy`, `/role-emails` (`/invites`), `/departments`, `/roles`, `/admin/notifications`, `/audit`

---

## 11. Background Jobs, Email Outbox & Cron

- **Background Pass Runner ([`backend/app/jobs/run_once.py`](file:///c:/TMS/backend/app/jobs/run_once.py)):**
  - Acquires a MySQL named lock (`GET_LOCK`) so overlapping passes exit safely.
  - Relays `outbox_events` into `notifications` and `email_logs`, sends/retries SMTP emails with backoff, and scans `department_reminders`.
  - Runs automatically after requests when `TMS_MAIL_AFTER_REQUEST=true`, and can be executed via cron every minute:
    ```bash
    python /path/to/backend/app/jobs/run_once.py >> /path/to/logs/cron.log 2>&1
    ```
- **cPanel Passenger Entrypoint:** [`backend/passenger_wsgi.py`](file:///c:/TMS/backend/passenger_wsgi.py) wraps `app.main.app` using `a2wsgi.ASGIMiddleware`.

---

## 12. Testing, Linting & Production Build

### Backend Automated Tests (Requires MySQL `tms_test` DB)
```powershell
cd backend
.\.venv\Scripts\pytest -v
```
Key test suites in `backend/tests/`:
- `test_product_owner_saas.py` — Product Owner rank 150, customer CRUD, finance endpoints, OTP bypass, multi-tenant isolation, `X-Inspect-Founder-Id` scoping, PO invisibility, Admin/Founder protection
- `test_department_reminders.py` — Dept-scoped reminders (`Account`, `HR`, `Sales`, `DM`), CEO/Founder full access, Dev/Employee `403` isolation
- `test_ceo_hierarchy_and_invites.py` — CEO authorization & invitation scoping
- `test_feature1_founder_company_flow.py` — Multi-company creation, logo uploads, executive appointment
- `test_signup_onboarding.py` — Invitations, executive signup, approval workflows
- `test_otp.py`, `test_tasks.py`, `test_projects.py`, `test_delays.py`, `test_reports.py`, `test_notifications.py`

### Code Style & Frontend Production Build
```powershell
# Backend lint
cd backend
.\.venv\Scripts\ruff check app tests

# Frontend typecheck & Vite build
cd frontend
npm run typecheck
npm run build
```
