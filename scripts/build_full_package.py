"""Build the complete combined Version 1 (Part 1 + Part 2) developer + deployer zip `tms-v1-full-part1-and-part2.zip`."""

from __future__ import annotations

import os
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_ZIP = ROOT / "tms-v1-full-part1-and-part2.zip"

BACKEND_EXCLUDE_DIRS = {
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
BACKEND_EXCLUDE_FILES = {"tms_db_dump.sql"}
BACKEND_EXCLUDE_EXTS = {".pyc", ".pyo"}

FRONTEND_EXCLUDE_DIRS = {"node_modules", ".git"}
FRONTEND_EXCLUDE_FILES = {"tsconfig.tsbuildinfo"}


def _add_tree(zf: zipfile.ZipFile, src_dir: Path, arc_prefix: str, exclude_dirs: set[str], exclude_files: set[str], exclude_exts: set[str]) -> int:
    count = 0
    for dp, dns, fns in os.walk(src_dir):
        dns[:] = sorted(d for d in dns if d not in exclude_dirs)
        for fn in sorted(fns):
            if fn in exclude_files or any(fn.endswith(ext) for ext in exclude_exts):
                continue
            full = Path(dp) / fn
            arc = f"{arc_prefix}/{full.relative_to(src_dir)}".replace("\\", "/")
            zf.write(full, arc)
            count += 1
    return count


def main() -> None:
    frontend_dist_index = ROOT / "frontend" / "dist" / "index.html"
    if not frontend_dist_index.is_file():
        raise RuntimeError("frontend/dist/index.html missing — run `npm run build` in frontend/ first.")

    standalone_fe_zip = ROOT / "tms-frontend-dist.zip"
    if not standalone_fe_zip.is_file():
        raise RuntimeError("tms-frontend-dist.zip missing — run scripts/create_deployment_packages.py first.")

    db_dump = ROOT / "tms_db_dump.sql"
    if not db_dump.is_file():
        raise RuntimeError("tms_db_dump.sql missing.")

    with zipfile.ZipFile(OUT_ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
        n_backend = _add_tree(
            zf,
            ROOT / "backend",
            "backend",
            BACKEND_EXCLUDE_DIRS,
            BACKEND_EXCLUDE_FILES,
            BACKEND_EXCLUDE_EXTS,
        )
        n_frontend = _add_tree(
            zf,
            ROOT / "frontend",
            "frontend",
            FRONTEND_EXCLUDE_DIRS,
            FRONTEND_EXCLUDE_FILES,
            set(),
        )
        n_docs = _add_tree(zf, ROOT / "docs", "docs", {".git"}, set(), set())

        zf.write(standalone_fe_zip, "tms-frontend-dist.zip")
        zf.write(db_dump, "tms_db_dump.sql")

        extra_root = [
            "DEPLOY-AND-RUN.md",
            "README.md",
            "SETUP.md",
            "docker-compose.dev.yml",
            ".gitignore",
        ]
        n_root = 2  # tms-frontend-dist.zip + tms_db_dump.sql
        for name in extra_root:
            p = ROOT / name
            if p.is_file():
                zf.write(p, name)
                n_root += 1

    print(f"Created {OUT_ZIP} ({OUT_ZIP.stat().st_size / 1024:.1f} KB)")
    print(f"  backend/: {n_backend} files")
    print(f"  frontend/: {n_frontend} files (includes src/, public/, dist/, package.json, package-lock.json, tsconfig.json, vite.config.ts)")
    print(f"  docs/: {n_docs} files")
    print(f"  root files: {n_root} (includes tms_db_dump.sql, tms-frontend-dist.zip, DEPLOY-AND-RUN.md)")


if __name__ == "__main__":
    main()
