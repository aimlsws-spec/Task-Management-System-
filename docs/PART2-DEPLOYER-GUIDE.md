# Version 1 Part 2 — cPanel Deployer Guide

This **Version 1 Part 2** package contains **only** the new features, schema migrations (`0023`–`0032`), and updated files added after **Version 1 Part 1** (`tms-complete-source-and-db.zip`), plus the compiled frontend build for your subdomains and a clean priority-only database dump.

---

## Target Server & Subdomain Setup

- **Hosting:** cPanel Shared Hosting (**Setup Python App** / Phusion Passenger — **no Docker required**)
- **Python Version:** **3.12.16**
- **Frontend Subdomain:** `https://aitms.seawindsolution.com`
- **Backend Subdomain:** `https://api.aitms.seawindsolution.com`

---

## Option A — Fresh / Clean Database Setup (Recommended)

1. **Database (`tms_db_dump.sql`, Alembic `0032`):**
   - Import `tms_db_dump.sql` into your cPanel MySQL 8 database (`utf8mb4_unicode_ci`).
   - **No `PRIMARY KEY` and no `FOREIGN KEY` constraints:** All 66 tables use standard secondary indexes instead of `PRIMARY KEY` / `FOREIGN KEY` constraints, and all non-auto-increment, non-generated columns are `NULLABLE`. You can freely `DELETE`, `TRUNCATE`, or `DROP` any table data in phpMyAdmin without constraint errors.
   - **What priority data exists in `tms_db_dump.sql` (and why):**
     Only the 11 essential system configuration tables contain rows (55 user/company/task/project/log tables are completely empty = `0` rows):
     | Table | Rows | Purpose (Required for App to Boot) |
     | :--- | :---: | :--- |
     | `alembic_version` | `1` | Tracks current schema revision (`0032`) |
     | `roles` | `7` | System RBAC roles (`owner`, `admin`, `ceo`, `manager`, `department_head`, `sub_head`, `employee`) |
     | `permissions` | `29` | System permission catalog |
     | `role_permissions` | `138` | Default role-to-permission matrix |
     | `departments` | `2` | System holding departments only (`MGMT`, `UNASSIGNED` — required by Founder Self-Registration & Admin setup) |
     | `notification_rules` | `194` | Default in-app & email notification routing rules |
     | `reminder_rules` | `7` | Deadline reminder schedule rules (`24h`, `2h`, `3h EOD`, etc.) |
     | `work_calendar_rules` | `9` | Business working hours & weekend rules (`09:30–18:30`, Sundays + 2nd/4th Saturdays off) |
     | `system_settings` | `2` | Core runtime settings (`overdue_grace_minutes`, `escalation_delay_hours`) |
     | `task_categories` | `10` | Default task categories (`Development`, `Bug fix`, `Design`, etc.) |
     | `task_types` | `5` | Default task types (`Task`, `Feature`, `Bug`, `Research`, `Review`) |
   - **Assurance:** Because there are zero `PRIMARY KEY` and zero `FOREIGN KEY` constraints, you can safely delete or clear rows in any table (including these priority tables if you wish to re-seed or reset them via `python -m app.cli seed-core`).

2. **Backend (`api.aitms.seawindsolution.com`) — cPanel Setup Python App:**
   - Extract `backend/` from this zip over your existing **Version 1 Part 1** backend directory (and remove the 3 deleted Part 1 files listed in `PART1-FILES-TO-REMOVE.txt`).
   - Verify `.env` has:
     ```env
     TMS_ENV=prod
     TMS_APP_BASE_URL=https://aitms.seawindsolution.com
     TMS_CORS_ORIGINS=https://aitms.seawindsolution.com,http://localhost:5173
     TMS_COOKIE_SECURE=true
     TMS_MAIL_AFTER_REQUEST=true
     TMS_EMAIL_BACKEND=smtp
     TMS_SMTP_HOST=mail.seawind.co.in
     TMS_SMTP_PORT=465
     TMS_SMTP_SECURITY=ssl
     TMS_SMTP_USER=your-smtp-user
     TMS_SMTP_PASSWORD=your-smtp-password
     TMS_EMAIL_FROM="SeaWind Tasks <your-smtp-user>"
     ```
   - *(Recommended for 24/7 overdue & deadline reminders even when nobody is logged in: add a 1-minute cPanel Cron Job running `/home/USERNAME/virtualenv/DOMAIN/3.12/bin/python /home/USERNAME/DOMAIN/app/jobs/run_once.py >> /home/USERNAME/DOMAIN/logs/cron.log 2>&1`.)*
   - In **cPanel → Setup Python App (Python 3.12.16)**:
     - Startup file: `passenger_wsgi.py`
     - Entry point: `application`
     - Using **cPanel Python Package Manager** (`Run Pip Install`), install **`requirements-cpanel.txt`** (exact pinned library versions matching Python `3.12.16`).
   - Restart the Python App.

3. **Frontend (`aitms.seawindsolution.com`):**
   - Extract **`tms-frontend-dist.zip`** (or the files *inside* `frontend-dist/`) directly into the document root of `aitms.seawindsolution.com` so `index.html`, `.htaccess`, `config.js`, `seawind-logo.png`, and `assets/` sit at the subdomain root.
   - *(Note: `frontend-src/` only contains changed Part 2 source files for reference/overlay onto Part 1; cPanel does not need Node.js or `npm run build` — use `tms-frontend-dist.zip` directly.)*
   - `config.js` is already set to:
     ```js
     window.__TMS_CONFIG__ = { apiBase: "https://api.aitms.seawindsolution.com" };
     ```

4. **First Founder Registration & Account Settings:**
   - Open `https://aitms.seawindsolution.com/founder-signup` (or click **Register as Founder** on the login page) to create the Founder (`owner`) account.
   - Once signed in, the Founder can change their **email** (`PATCH /api/v1/auth/me/email`) and **password** (`POST /api/v1/auth/change-password`) anytime from **Account Settings** (`/account-settings`) in the sidebar.

---

## Option B — Upgrading an Existing Version 1 Part 1 Database

If you already have live data in your Version 1 Part 1 (`0022`) database and want to keep it:
1. Overlay `backend/` onto your Part 1 backend folder and delete the 3 files listed in `PART1-FILES-TO-REMOVE.txt`.
2. Install updated pinned packages via cPanel Python Package Manager (`requirements-cpanel.txt`).
3. Run:
   ```bash
   python -m alembic upgrade head
   ```
   This applies migrations `0023` → `0032` in place (adds Version 1 Part 2 tables/columns, removes `product_owner`/`customer_tenants`, converts to `utf8mb4`, drops all PK/FK constraints, and makes non-auto_increment app columns nullable).
4. Extract `frontend-dist/` to `aitms.seawindsolution.com` and restart the cPanel Python App.
