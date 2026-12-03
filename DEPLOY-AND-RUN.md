# SeaWind TMS (Version 1 — Complete Part 1 + Part 2) — Developer & Deployer Guide

This package contains the **complete working codebase** (Version 1 Part 1 + Part 2 combined):
- `backend/` — Complete FastAPI + SQLAlchemy + Alembic (`0001`–`0032`) backend + `passenger_wsgi.py` + `requirements.txt` + `requirements-cpanel.txt`
- `frontend/` — Complete React 19 + TypeScript + Vite 6 source code **and** pre-built `frontend/dist/`
- `tms-frontend-dist.zip` — Standalone compiled frontend zip ready to extract directly into `https://aitms.seawindsolution.com` document root
- `tms_db_dump.sql` — Clean MySQL 8 `utf8mb4` (`utf8mb4_unicode_ci`) database dump at Alembic `0032` (0 `PRIMARY KEY`s, 0 `FOREIGN KEY`s, all non-auto_increment/non-generated columns `NULLABLE`, only 11 core configuration tables populated, 0 users/employees)
- `docs/` — Release notes (`VERSION-1-PART-1-AND-PART-2-NOTES.md`), deployer guide (`PART2-DEPLOYER-GUIDE.md`), and technical reference

---

## A. Local Developer Setup (`npm run dev` + `uvicorn`)

1. **Database (MySQL 8+ / MariaDB, `utf8mb4_unicode_ci`):**
   - Create an empty database (e.g. `tms`) with charset `utf8mb4` and collation `utf8mb4_unicode_ci`.
   - Import `tms_db_dump.sql` into it.
   - Update `backend/.env` (`TMS_DATABASE_URL`) with your MySQL username/password. For local HTTP testing, set `TMS_ENV=dev`, `TMS_COOKIE_SECURE=false`, `TMS_CORS_ORIGINS=http://localhost:5173`, `TMS_APP_BASE_URL=http://localhost:5173` (see `backend/.env.example`).

2. **Backend (Terminal 1 — port `8000`):**
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
   ```
   Verify: `http://localhost:8000/healthz` returns `{"ok": true, "db": "connected", ...}`.

3. **Frontend (Terminal 2 — port `5173`):**
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```
   Open `http://localhost:5173` (proxies `/api` automatically to `http://localhost:8000`).
   - To build production assets manually: `npm run build` (outputs to `frontend/dist/`).

4. **First Account:**
   - Visit `http://localhost:5173/founder-signup` (or click **Register as Founder** on the login page) to register the Founder (`owner`) account, or create an admin via `python -m app.cli bootstrap-admin --email you@company.com`.

---

## B. Production cPanel Subdomain Deployment (`aitms.seawindsolution.com` / `api.aitms.seawindsolution.com`)

1. **Database:** Import `tms_db_dump.sql` into your cPanel MySQL database (`utf8mb4_unicode_ci`).
2. **Backend (`api.aitms.seawindsolution.com`):**
   - Upload/extract `backend/` into your cPanel Python App folder.
   - Edit `backend/.env` with your cPanel MySQL credentials (`TMS_DATABASE_URL`), keeping `TMS_ENV=prod`, `TMS_APP_BASE_URL=https://aitms.seawindsolution.com`, `TMS_CORS_ORIGINS=https://aitms.seawindsolution.com,http://localhost:5173`, `TMS_COOKIE_SECURE=true`, `TMS_MAIL_AFTER_REQUEST=true`, and valid SMTP settings (`TMS_EMAIL_BACKEND=smtp`).
   - *(Optional for 24/7 scheduled overdue/reminder delivery when nobody is logged in: configure a 1-minute cPanel Cron Job to run `app/jobs/run_once.py`.)*
   - In **cPanel -> Setup Python App (Python 3.12.16)**:
     - Startup file: `passenger_wsgi.py`
     - Entry point: `application`
     - Install dependencies from **`requirements-cpanel.txt`** via **Run Pip Install**.
   - Restart the Python App and verify `https://api.aitms.seawindsolution.com/healthz`.
3. **Frontend (`aitms.seawindsolution.com`):**
   - Extract **`tms-frontend-dist.zip`** (or the files inside `frontend/dist/`) directly into the document root of `aitms.seawindsolution.com` (no Node.js / `npm` required on cPanel).
   - Verify `https://aitms.seawindsolution.com/login` and `https://aitms.seawindsolution.com/founder-signup` load cleanly.
