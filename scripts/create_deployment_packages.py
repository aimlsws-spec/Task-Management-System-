import os
import shutil
import zipfile
from pathlib import Path

root_dir = Path(__file__).resolve().parents[1]
backend_dir = root_dir / "backend"
frontend_dist = root_dir / "frontend" / "dist"

print("--- 1. Packaging Backend (Version 1 Part 2) ---")
backend_zip = root_dir / "tms-backend-deploy.zip"
backend_legacy_zip = root_dir / "backend.zip"

exclude_dirs = {
    ".venv",
    "__pycache__",
    ".pytest_cache",
    ".hypothesis",
    ".ruff_cache",
    "task_management_backend.egg-info",
    ".git",
    "logs",
    "uploads",
}
exclude_extensions = {".pyc", ".pyo"}

included_backend = []
with zipfile.ZipFile(backend_zip, "w", zipfile.ZIP_DEFLATED) as zf:
    for root, dirs, files in os.walk(backend_dir):
        dirs[:] = [d for d in dirs if d not in exclude_dirs]
        for f in files:
            if any(f.endswith(ext) for ext in exclude_extensions):
                continue
            full_path = Path(root) / f
            arc_name = full_path.relative_to(backend_dir)
            zf.write(full_path, arc_name)
            included_backend.append(str(arc_name).replace("\\", "/"))

shutil.copyfile(backend_zip, backend_legacy_zip)
print(f"Backend packaged: {len(included_backend)} files -> {backend_zip} ({backend_zip.stat().st_size / 1024:.1f} KB)")
print(f"Copied to {backend_legacy_zip}")

key_backend_checks = [
    ".env",
    "DEPLOYMENT_GUIDE.md",
    "requirements.txt",
    "requirements-cpanel.txt",
    "tms_db_dump.sql",
    "passenger_wsgi.py",
    "app/main.py",
    "app/static/seawind-logo.png",
    "app/modules/ai/stt.py",
    "app/modules/org/positions.py",
    "app/modules/tasks/voice_notes.py",
    "alembic/versions/0023_deadline_miss_tracking.py",
    "alembic/versions/0024_ensure_utf8mb4.py",
    "alembic/versions/0025_voice_notes.py",
    "alembic/versions/0026_daily_project_time_logs.py",
    "alembic/versions/0027_org_hierarchy_positions.py",
    "alembic/versions/0028_optional_deadline_pending_head.py",
    "alembic/versions/0029_remove_product_owner.py",
    "alembic/versions/0030_company_logos.py",
    "alembic/versions/0031_drop_pk_and_fk_constraints.py",
    "alembic/versions/0032_make_columns_nullable.py",
]
for check in key_backend_checks:
    status = "OK" if check in included_backend else "MISSING!"
    print(f"  [{status}] {check}")
    if status != "OK":
        raise SystemExit(f"Required backend file missing from package: {check}")

print("\n--- 2. Packaging Frontend (Version 1 Part 2) ---")
frontend_zip = root_dir / "tms-frontend-dist.zip"
frontend_legacy1 = root_dir / "tms-frontend-build.zip"
frontend_legacy2 = root_dir / "frontend-build.zip"

included_frontend = []
with zipfile.ZipFile(frontend_zip, "w", zipfile.ZIP_DEFLATED) as zf:
    for root, dirs, files in os.walk(frontend_dist):
        for f in files:
            full_path = Path(root) / f
            arc_name = full_path.relative_to(frontend_dist)
            zf.write(full_path, arc_name)
            included_frontend.append(str(arc_name).replace("\\", "/"))

shutil.copyfile(frontend_zip, frontend_legacy1)
shutil.copyfile(frontend_zip, frontend_legacy2)
print(f"Frontend packaged: {len(included_frontend)} files -> {frontend_zip} ({frontend_zip.stat().st_size / 1024:.1f} KB)")
print(f"Copied to {frontend_legacy1} and {frontend_legacy2}")

key_frontend_checks = [
    "index.html",
    ".htaccess",
    "config.js",
    "seawind-logo.png",
]
for check in key_frontend_checks:
    status = "OK" if check in included_frontend else "MISSING!"
    print(f"  [{status}] {check}")
    if status != "OK":
        raise SystemExit(f"Required frontend file missing from package: {check}")

print("\n--- 3. Creating Combined Version 1 Part 2 Deployer Bundle ---")
db_dump = root_dir / "tms_db_dump.sql"
notes_doc = root_dir / "docs" / "VERSION-1-PART-1-AND-PART-2-NOTES.md"
part2_bundle = root_dir / "tms-v1-part2-deploy.zip"

with zipfile.ZipFile(part2_bundle, "w", zipfile.ZIP_DEFLATED) as zf:
    zf.write(backend_zip, "tms-backend-deploy.zip")
    zf.write(frontend_zip, "tms-frontend-dist.zip")
    zf.write(db_dump, "tms_db_dump.sql")
    zf.write(notes_doc, "VERSION-1-PART-1-AND-PART-2-NOTES.md")

print(f"Database dump: {db_dump} ({db_dump.stat().st_size / 1024:.1f} KB)")
print(f"Version 1 Part 2 Deployer Zip: {part2_bundle} ({part2_bundle.stat().st_size / 1024:.1f} KB)")
