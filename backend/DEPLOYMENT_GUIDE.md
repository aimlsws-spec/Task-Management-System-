# SeaWind Task Management System (TMS) - Backend Deployment Guide

This package contains the complete production-ready backend for the SeaWind Task Management System, including application source code, static assets, database schema & data dump, runtime configuration (`.env`), and dependency manifests.

---

## 1. System Requirements

* **Operating System:** cPanel Shared Hosting with **Setup Python App** (Phusion Passenger, no Docker required) or Linux (Ubuntu/Debian/AlmaLinux).
* **Python:** Python **3.12.16** (or any **3.12.x** / **3.13.x**).
* **Database:** **MySQL 8.0+** (or MariaDB 10.6+). MySQL 8 is the primary supported database engine.
* **Network Ports:** Port 8000 (or whichever custom port or reverse proxy port you assign, e.g. Nginx proxy to port 8000).

---

## 2. Directory Structure Overview

```text
backend/
├── app/                      # Application core, modules, API routes, jobs, models
│   ├── static/seawind-logo.png  # Embedded email logo
│   └── main.py               # FastAPI application entrypoint
├── alembic/                  # Database migration scripts
├── .env                      # Active environment configuration
├── .env.example              # Example environment configuration reference
├── alembic.ini               # Alembic configuration
├── passenger_wsgi.py         # cPanel Phusion Passenger WSGI entrypoint
├── pyproject.toml            # Project metadata and dependencies
├── requirements.txt          # Universal production pip requirements
├── requirements-cpanel.txt   # Lightweight cPanel requirements
├── tms_db_dump.sql           # MySQL 8 database schema + data dump
└── DEPLOYMENT_GUIDE.md       # This guide
```

---

## 3. Step-by-Step Deployment Instructions

### Step 1: Extract Files
Extract the archive on your target server:
```bash
# On Linux
unzip tms-backend-deploy.zip -d /var/www/tms-backend
cd /var/www/tms-backend
```

### Step 2: Database Setup (MySQL 8)
1. Log in to MySQL as root or administrator:
```sql
CREATE DATABASE tms CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'tms_user'@'localhost' IDENTIFIED BY 'YourStrongPasswordHere';
GRANT ALL PRIVILEGES ON tms.* TO 'tms_user'@'localhost';
FLUSH PRIVILEGES;
```

2. Import the included database dump:
```bash
mysql -u tms_user -p tms < tms_db_dump.sql
```

### Step 3: Python Virtual Environment & Dependencies
1. Create a Python 3.12 virtual environment:
```bash
python3.12 -m venv venv
```

2. Activate the virtual environment:
* On Linux/macOS:
  ```bash
  source venv/bin/activate
  ```
* On Windows (PowerShell):
  ```powershell
  .\venv\Scripts\Activate.ps1
  ```

3. Upgrade pip and install all dependencies:
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

---

## 4. Environment Configuration (`.env`)

Inspect and adjust the `.env` file for your deployment domain and credentials:

| Key | Description | Example / Default |
| :--- | :--- | :--- |
| `TMS_ENV` | Environment mode | `prod` (or `dev`) |
| `TMS_DATABASE_URL` | SQLAlchemy MySQL connection URL | `mysql+pymysql://tms_user:Password@localhost:3306/tms?charset=utf8mb4` |
| `TMS_SECRET_KEY` | JWT and crypto signing key (>= 32 chars) | Random 48+ char token |
| `TMS_APP_BASE_URL` | Public frontend URL (used in email links) | `https://your-domain.com` |
| `TMS_CORS_ORIGINS` | Allowed web origins | `https://your-domain.com,http://localhost:5173` |
| `TMS_COMPANY_TIMEZONE` | Business timezone | `Asia/Kolkata` |
| `TMS_EOD_TIME` | End of day time for deadline reminders | `18:30` |
| `TMS_EMAIL_BACKEND` | Email backend (`smtp` or `log`) | `smtp` |
| `TMS_SMTP_HOST` | Outbound SMTP host | `smtp.gmail.com` or corporate SMTP |
| `TMS_SMTP_PORT` | Outbound SMTP port | `587` (STARTTLS) or `465` (SSL) |
| `TMS_SMTP_SECURITY` | `starttls` or `ssl` | `starttls` |
| `TMS_SMTP_USER` | SMTP username | `your-email@domain.com` |
| `TMS_SMTP_PASSWORD` | SMTP password / App Password | `app-password-here` |
| `TMS_EMAIL_FROM` | Sender address | `"SeaWind TMS" <noreply@domain.com>` |
| `TMS_MAIL_AFTER_REQUEST`| Process emails/reminders immediately after mutations | `true` |
| `TMS_INLINE_JOBS` | Run scheduler inside app | `true` |
| `TMS_GEMINI_API_KEY` | Google Gemini API key for AI task recommendations | Optional / configured |
| `TMS_OPENROUTER_API_KEY`| OpenRouter fallback API key | Optional / configured |

---

## 5. Running the Application

### Option A: Linux VPS with Systemd (Recommended for Linux)
1. Test running directly with Uvicorn:
```bash
uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8000
```

2. Create a systemd service file `/etc/systemd/system/tms-backend.service`:
```ini
[Unit]
Description=SeaWind Task Management System Backend
After=network.target mysql.service

[Service]
User=www-data
Group=www-data
WorkingDirectory=/var/www/tms-backend
Environment="PATH=/var/www/tms-backend/venv/bin"
ExecStart=/var/www/tms-backend/venv/bin/uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --workers 4
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

3. Enable and start the service:
```bash
sudo systemctl daemon-reload
sudo systemctl enable tms-backend
sudo systemctl start tms-backend
sudo systemctl status tms-backend
```

4. Nginx Reverse Proxy snippet:
```nginx
server {
    listen 80;
    server_name api.yourdomain.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

---

### Option B: cPanel / Shared Hosting (Phusion Passenger — Recommended)
1. In cPanel, navigate to **Setup Python App**.
2. Click **Create Application** (or edit the existing Version 1 Part 1 app):
   * **Python version:** Select **3.12.16** (3.12)
   * **Application root:** `tms-backend` (path where backend folder is located)
   * **Application URL:** your backend subdomain (e.g. `api.yourdomain.com`)
   * **Application startup file:** `passenger_wsgi.py`
   * **Application Entry point:** `application`
3. Click **Create** (or **Save**).
4. Install exact pinned dependencies via **cPanel Python Package Manager** (`Run Pip Install` on `requirements-cpanel.txt`) or SSH:
   ```bash
   source /home/username/virtualenv/tms-backend/3.12/bin/activate
   pip install -r requirements-cpanel.txt
   ```
5. Database upgrade / clean import:
   * **Upgrading from Version 1 Part 1:** run `alembic upgrade head` (applies `0023` → `0031`).
   * **Fresh DB setup:** import `tms_db_dump.sql` (priority-only tables, no `PRIMARY KEY` / `FOREIGN KEY` constraints), then sign up the first Founder at `/founder-signup` on the frontend subdomain.
6. Frontend subdomain: extract `tms-frontend-dist.zip` into the frontend subdomain document root and set `window.__TMS_CONFIG__ = { apiBase: "https://your-backend-subdomain" };` in `config.js`.
7. Restart the Python application from the cPanel interface.

---

## 6. Background Cron Job Setup (Reminders & Email Dispatch)

The backend automatically delivers in-app notifications and queued emails immediately after mutations (`TMS_MAIL_AFTER_REQUEST=true`). To handle time-based reminders (24h/3h/2h before due, EOD overdue notices, escalation notices) without overloading shared cPanel Entry Processes or Disk I/O limits, schedule a single non-overlapping cron job every **5 minutes** (`*/5 * * * *`):

```bash
# Run every 5 minutes (low CloudLinux EP/IO footprint, built-in flock prevents overlaps)
*/5 * * * * cd /var/www/tms-backend && /var/www/tms-backend/venv/bin/python app/jobs/run_once.py >> logs/cron.log 2>&1
```

*(Never run `run_once.py` every minute with `--duration 50` on CloudLinux shared hosting, as spawning Python 1,440+ times/day can exhaust Entry Process and I/O limits.)*

---

## 7. Health Check Verification

Once running, verify the backend health status:
```bash
curl http://127.0.0.1:8000/healthz
```
Expected Response:
```json
{"status": "ok", "database": "ok"}
```

API Documentation (Swagger UI):
`http://your-domain.com/docs` or `http://127.0.0.1:8000/docs`
