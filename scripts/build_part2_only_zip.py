"""Build `tms-v1-part2-only.zip` containing ONLY files added or modified after Version 1 Part 1 (`tms-complete-source-and-db.zip`),
plus the compiled frontend production build (`frontend-dist/`) for `aitms.seawindsolution.com` and clean `0032` `tms_db_dump.sql`."""

from __future__ import annotations

import os
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PART1_ZIP = ROOT / "tms-complete-source-and-db.zip"
OUT_ZIP = ROOT / "tms-v1-part2-only.zip"

EXCLUDE_DIRS = {
    ".venv",
    "__pycache__",
    ".pytest_cache",
    ".hypothesis",
    ".ruff_cache",
    "task_management_backend.egg-info",
    ".git",
    "node_modules",
    "dist",
    "logs",
    "uploads",
}
EXCLUDE_FILES = {"tsconfig.tsbuildinfo", "tms_db_dump.sql"}
EXCLUDE_EXTS = {".pyc", ".pyo"}


def _load_part1_hashes() -> dict[str, bytes]:
    if not PART1_ZIP.is_file():
        raise FileNotFoundError(f"Missing Version 1 Part 1 zip: {PART1_ZIP}")
    data: dict[str, bytes] = {}
    with zipfile.ZipFile(PART1_ZIP, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            data[info.filename.replace("\\", "/")] = zf.read(info.filename)
    return data


def _collect_delta(subroot: Path, rel_prefix: str, part1: dict[str, bytes]) -> list[tuple[Path, str]]:
    items: list[tuple[Path, str]] = []
    for dp, dns, fns in os.walk(subroot):
        dns[:] = [d for d in dns if d not in EXCLUDE_DIRS]
        for fn in fns:
            if fn in EXCLUDE_FILES or any(fn.endswith(ext) for ext in EXCLUDE_EXTS):
                continue
            full = Path(dp) / fn
            rel = f"{rel_prefix}/{full.relative_to(subroot)}".replace("\\", "/")
            raw = full.read_bytes()
            if rel not in part1 or part1[rel] != raw:
                items.append((full, rel))
    return sorted(items, key=lambda x: x[1])


def main() -> None:
    part1 = _load_part1_hashes()

    backend_delta = _collect_delta(ROOT / "backend", "backend", part1)
    frontend_src_delta = _collect_delta(ROOT / "frontend", "frontend", part1)

    removed_part1 = sorted(
        k
        for k in part1
        if (k.startswith("backend/app/") or k.startswith("backend/tests/") or k.startswith("frontend/src/"))
        and not (ROOT / k).exists()
    )

    frontend_dist = ROOT / "frontend" / "dist"
    if not (frontend_dist / "index.html").is_file():
        raise RuntimeError("frontend/dist/index.html missing — run `npm run build` in frontend/ first.")

    standalone_fe_zip = ROOT / "tms-frontend-dist.zip"
    if not standalone_fe_zip.is_file():
        raise RuntimeError("tms-frontend-dist.zip missing — run scripts/create_deployment_packages.py first.")

    with zipfile.ZipFile(OUT_ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
        for full, rel in backend_delta:
            zf.write(full, rel)

        for full, rel in frontend_src_delta:
            # Store under frontend-src/ so deployer keeps source delta separate from ready-to-upload frontend-dist/
            arc = "frontend-src/" + rel.removeprefix("frontend/")
            zf.write(full, arc)

        for dp, _dns, fns in os.walk(frontend_dist):
            for fn in fns:
                full = Path(dp) / fn
                arc = "frontend-dist/" + str(full.relative_to(frontend_dist)).replace("\\", "/")
                zf.write(full, arc)

        zf.write(standalone_fe_zip, "tms-frontend-dist.zip")
        zf.write(ROOT / "tms_db_dump.sql", "tms_db_dump.sql")
        zf.write(ROOT / "docs" / "DEPLOYMENT-TECHNICAL-REFERENCE-PART2.md", "DEPLOYMENT-TECHNICAL-REFERENCE-PART2.md")
        zf.write(ROOT / "docs" / "PART2-DEPLOYER-GUIDE.md", "PART2-DEPLOYER-GUIDE.md")
        zf.write(ROOT / "docs" / "VERSION-1-PART-1-AND-PART-2-NOTES.md", "VERSION-1-PART-1-AND-PART-2-NOTES.md")
        zf.writestr(
            "PART1-FILES-TO-REMOVE.txt",
            "# Files present in Version 1 Part 1 that were removed in Version 1 Part 2 (Product Owner removal):\n"
            + "\n".join(removed_part1)
            + "\n",
        )

    print(f"Created {OUT_ZIP} ({OUT_ZIP.stat().st_size / 1024:.1f} KB)")
    print(f"  Backend delta files (new/modified only, 0 unchanged Part 1 files): {len(backend_delta)}")
    print(f"  Frontend source delta files (new/modified only): {len(frontend_src_delta)}")
    print(f"  Removed Part 1 files listed: {removed_part1}")


if __name__ == "__main__":
    main()
